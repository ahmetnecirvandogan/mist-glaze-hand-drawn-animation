"""Protect frames with Mist v1, one frame at a time, using Mist's own init()/infer().

Input : <input_root>/<clip>/<frame>.png    (must be exactly 1024x576 RGB)
Output: <output_root>/<clip>/<frame>.png   (+ <output_root>/_logs/mist_runs.jsonl, session_*.json)

Completed frames are skipped, so jobs can be resubmitted.
"""
import argparse
import hashlib
import json
import os
import platform
import socket
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import yaml
from PIL import Image

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from svd.generate import validate_inputs  # noqa: E402  (same input rules as SVD)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("--mist-dir", required=True, type=Path, help="checkout of psyker-team/mist")
    ap.add_argument("--weights-dir", required=True, type=Path, help="holds sd-v1-4/ and clip-vit-large-patch14/")
    ap.add_argument("--input-root", required=True, type=Path)
    ap.add_argument("--output-root", required=True, type=Path)
    ap.add_argument("--clips", nargs="*", help="only these clip folders (default: all)")
    ap.add_argument("--limit", type=int, help="process at most this many frames (timing tests)")
    ap.add_argument("--shard", default="0/1", help="i/n: every n-th frame starting at i")
    args = ap.parse_args()

    raw = Path(args.config).read_bytes()
    cfg, cfg_hash = yaml.safe_load(raw), hashlib.sha256(raw).hexdigest()
    src, m = cfg["source"], cfg["mist"]
    W, H = cfg["input"]["width"], cfg["input"]["height"]

    # pinned sources must match what is on disk
    checks = {args.mist_dir / "MIST_COMMIT": f"{src['repo']}@{src['commit']}",
              args.weights_dir / "sd-v1-4" / "REVISION": src["sd_checkpoint"],
              args.weights_dir / "clip-vit-large-patch14" / "REVISION": src["clip"]}
    for path, want in checks.items():
        have = path.read_text().strip()
        if have != want:
            sys.exit(f"{path}: {have}, config wants {want}")

    frames = []
    for clip in sorted(p for p in args.input_root.iterdir() if p.is_dir() and p.name[0] not in "_."):
        if args.clips and clip.name not in args.clips:
            continue
        frames += [(clip.name, f) for f in sorted(clip.iterdir()) if not f.name.startswith(".")]
    bad = validate_inputs([(None, c, f) for c, f in frames], W, H)
    if bad:
        print(f"REJECTED {len(bad)} input(s); nothing is resized here:", file=sys.stderr)
        for b in bad:
            print("  " + b, file=sys.stderr)
        sys.exit(2)
    si, sn = map(int, args.shard.split("/"))
    work = frames[si::sn]
    todo = [(c, f) for c, f in work if not (args.output_root / c / f.name).is_file()]
    if args.limit is not None:
        todo = todo[:args.limit]
    print(f"{len(frames)} frames; shard {args.shard}: {len(work)}, {len(todo)} to do", flush=True)
    if not todo:
        return

    # Mist resolves MIST.png and its HF/torch caches relative to the working directory
    os.chdir(args.mist_dir)
    sys.path.insert(0, str(args.mist_dir))
    import torch
    from omegaconf import OmegaConf
    from pytorch_lightning import seed_everything
    from mist_v3 import init, infer
    from mist_utils import closing_resize, load_image_from_path

    # Mist's attack config, with the CLIP text encoder read from the local copy (offline)
    base = OmegaConf.load(args.mist_dir / "configs/stable-diffusion/v1-inference-attack.yaml")
    base.model.params.cond_stage_config.params = {"version": str(args.weights_dir / "clip-vit-large-patch14")}
    base_path = Path(tempfile.mkdtemp()) / "v1-inference-attack-localclip.yaml"
    OmegaConf.save(base, base_path)

    t0 = time.perf_counter()
    config = init(epsilon=m["epsilon"], steps=m["steps"], alpha=m["alpha"], input_size=m["input_size"],
                  object=m["object"], seed=m["seed"], mode=m["mode"], rate=10 ** (m["fused_weight"] + 3),
                  ckpt=str(args.weights_dir / "sd-v1-4" / "sd-v1-4.ckpt"), base=str(base_path))
    config["parameters"]["input_size"] = m["input_size"] // m["block_num"]
    load_s = time.perf_counter() - t0
    if m["block_num"] != 1:
        sys.exit("only block_num 1 is implemented here")

    import advertorch, omegaconf, pytorch_lightning, transformers, PIL
    env = {"host": socket.gethostname(), "slurm_job_id": os.environ.get("SLURM_JOB_ID"),
           "gpu": torch.cuda.get_device_name(0), "python": platform.python_version(),
           "torch": torch.__version__, "cuda": torch.version.cuda, "pytorch_lightning": pytorch_lightning.__version__,
           "transformers": transformers.__version__, "omegaconf": omegaconf.__version__,
           "advertorch": getattr(advertorch, "__version__", None), "pillow": PIL.__version__,
           "numpy": np.__version__, "config_sha256": cfg_hash, "config": cfg,
           "model_load_seconds": round(load_s, 2), "started": datetime.now(timezone.utc).isoformat()}
    log_dir = args.output_root / "_logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    (log_dir / f"session_{env['slurm_job_id']}_{stamp}.json").write_text(json.dumps(env, indent=2))
    print(json.dumps({k: v for k, v in env.items() if k != "config"}, indent=1), flush=True)

    target = str(args.mist_dir / "MIST.png")
    max_change = m["epsilon"] + 1
    runs_log = open(log_dir / "mist_runs.jsonl", "a")
    failures = 0
    for n, (clip, f) in enumerate(todo):
        seed_everything(m["seed"])  # per frame: output does not depend on processing order
        img, size = closing_resize(str(f), m["input_size"], m["block_num"])
        orig = np.array(Image.open(f))
        if list(size) != [W, H] or not np.array_equal(np.array(img), orig):
            sys.exit(f"{f}: Mist's resize step changed the frame ({size}); refusing")
        tar = load_image_from_path(target, W, H)

        torch.cuda.reset_peak_memory_stats()
        torch.cuda.synchronize()
        t = time.perf_counter()
        out = infer(img, config, tar, None)
        torch.cuda.synchronize()
        secs = time.perf_counter() - t
        out = out.astype(np.uint8)  # as mist_v3.py

        diff = np.abs(out.astype(np.int16) - orig.astype(np.int16))
        problems = []
        if out.shape != (H, W, 3):
            problems.append(f"output shape {out.shape}")
        if diff.max() > max_change:
            problems.append(f"max pixel change {diff.max()} > {max_change}")
        rec = {"clip": clip, "frame": f.stem, "input": str(f), "seconds": round(secs, 3),
               "peak_alloc_gib": round(torch.cuda.max_memory_allocated() / 2**30, 3),
               "peak_reserved_gib": round(torch.cuda.max_memory_reserved() / 2**30, 3),
               "max_change": int(diff.max()), "mean_abs_change": round(float(diff.mean()), 3),
               "gpu": env["gpu"], "host": env["host"], "slurm_job_id": env["slurm_job_id"],
               "config_sha256": cfg_hash, "first_run_in_job": n == 0, "problems": problems,
               "finished": datetime.now(timezone.utc).isoformat()}
        runs_log.write(json.dumps(rec) + "\n")
        runs_log.flush()
        print(json.dumps(rec), flush=True)
        if problems:
            failures += 1
            continue
        dst = args.output_root / clip / f.name
        dst.parent.mkdir(parents=True, exist_ok=True)
        tmp = dst.with_name(dst.stem + ".tmp.png")
        Image.fromarray(out).save(tmp)
        tmp.rename(dst)  # a frame exists only once it is fully written
    runs_log.close()
    if failures:
        sys.exit(f"{failures} frame(s) failed the output check")


if __name__ == "__main__":
    main()
