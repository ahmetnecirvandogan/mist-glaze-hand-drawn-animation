"""Run an image-to-video model (SVD, or Wan2.2 with `pipeline: wan` in the config) on every input frame x seed.

Input : <frames_root>/<condition>/<clip>/<frame>.png   (must be exactly 1024x576 RGB)
Output: <outputs_root>/<condition>/<clip>/<frame>/seed<N>/00.png .. last + meta.json
Log   : <outputs_root>/_logs/runs.jsonl (one line per run) and session_*.json (env per job)

Completed outputs (meta.json present + all frames) are skipped, so jobs can be resubmitted.
"""
import argparse
import hashlib
import json
import os
import platform
import shutil
import socket
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import yaml
from PIL import Image


def load_config(path):
    raw = Path(path).read_bytes()
    return yaml.safe_load(raw), hashlib.sha256(raw).hexdigest()


def find_inputs(frames_root, conditions):
    inputs = []
    for cond_dir in sorted(p for p in frames_root.iterdir() if p.is_dir() and p.name[0] not in "_."):
        if conditions and cond_dir.name not in conditions:
            continue
        # _logs, _manifest and .tmp folders written by the Mist / H.264 / prep scripts are not clips
        for clip_dir in sorted(p for p in cond_dir.iterdir() if p.is_dir() and p.name[0] not in "_."):
            for f in sorted(clip_dir.iterdir()):
                if f.name.startswith("."):
                    continue
                inputs.append((cond_dir.name, clip_dir.name, f))
    return inputs


def validate_inputs(inputs, width, height):
    """Reject anything that is not a 1024x576 RGB PNG. Never resize."""
    bad = []
    for _, _, f in inputs:
        if f.suffix.lower() != ".png":
            bad.append(f"{f}: not a .png")
            continue
        try:
            with Image.open(f) as im:
                if im.format != "PNG":
                    bad.append(f"{f}: format {im.format}, expected PNG")
                elif im.size != (width, height):
                    bad.append(f"{f}: size {im.size[0]}x{im.size[1]}, expected {width}x{height}")
                elif im.mode != "RGB":
                    bad.append(f"{f}: mode {im.mode}, expected RGB")
        except Exception as e:  # unreadable / truncated file
            bad.append(f"{f}: unreadable ({e})")
    return bad


def is_complete(seed_dir, num_frames):
    return (seed_dir / "meta.json").is_file() and all(
        (seed_dir / f"{i:02d}.png").is_file() for i in range(num_frames))


def frame_stats(frames, width, height, num_frames):
    """Basic corruption check on generated frames; returns (problems, per-frame stats)."""
    problems, stats = [], []
    if len(frames) != num_frames:
        problems.append(f"got {len(frames)} frames, expected {num_frames}")
    for i, im in enumerate(frames):
        a = np.asarray(im, dtype=np.float32)
        stats.append({"mean": round(float(a.mean()), 3), "std": round(float(a.std()), 3)})
        if im.size != (width, height):
            problems.append(f"frame {i}: size {im.size}")
        if a.std() < 1.0:
            problems.append(f"frame {i}: near-constant image (mean {a.mean():.1f})")
        if not np.isfinite(a).all():
            problems.append(f"frame {i}: non-finite values")
    return problems, stats


def env_info(torch):
    import accelerate, diffusers, huggingface_hub, PIL, transformers
    try:
        driver = subprocess.run(["nvidia-smi", "--query-gpu=driver_version", "--format=csv,noheader"],
                                capture_output=True, text=True).stdout.strip()
    except FileNotFoundError:
        driver = None
    return {
        "host": socket.gethostname(),
        "slurm_job_id": os.environ.get("SLURM_JOB_ID"),
        "gpu": torch.cuda.get_device_name(0),
        "gpu_total_mem_gib": round(torch.cuda.get_device_properties(0).total_memory / 2**30, 2),
        "driver": driver,
        "python": platform.python_version(),
        "torch": torch.__version__,
        "cuda": torch.version.cuda,
        "cudnn": torch.backends.cudnn.version(),
        "diffusers": diffusers.__version__,
        "transformers": transformers.__version__,
        "accelerate": accelerate.__version__,
        "huggingface_hub": huggingface_hub.__version__,
        "pillow": PIL.__version__,
        "numpy": np.__version__,
    }


def load_svd(cfg, model_dir):
    import torch
    from diffusers import StableVideoDiffusionPipeline

    g, W, H = cfg["generation"], cfg["input"]["width"], cfg["input"]["height"]
    pipe = StableVideoDiffusionPipeline.from_pretrained(
        model_dir, torch_dtype=getattr(torch, cfg["model"]["dtype"]), variant=cfg["model"]["variant"])
    if cfg["runtime"]["cpu_offload"]:
        pipe.enable_model_cpu_offload()
    else:
        pipe.to("cuda")
    pipe.set_progress_bar_config(disable=True)

    def run(image, generator):
        return pipe(
            image, height=H, width=W, num_frames=g["num_frames"],
            num_inference_steps=g["num_inference_steps"], fps=g["fps"],
            motion_bucket_id=g["motion_bucket_id"], noise_aug_strength=g["noise_aug_strength"],
            min_guidance_scale=g["min_guidance_scale"], max_guidance_scale=g["max_guidance_scale"],
            decode_chunk_size=g["decode_chunk_size"],
            generator=generator, output_type="pil",
        ).frames[0]
    return run


def load_wan(cfg, model_dir):
    """Every run uses the same prompt, so it is encoded once and the 11 GB text encoder is dropped."""
    import torch
    from diffusers import AutoencoderKLWan, WanImageToVideoPipeline

    g, W, H = cfg["generation"], cfg["input"]["width"], cfg["input"]["height"]
    dtype = getattr(torch, cfg["model"]["dtype"])
    vae = AutoencoderKLWan.from_pretrained(model_dir, subfolder="vae", torch_dtype=torch.float32)
    pipe = WanImageToVideoPipeline.from_pretrained(
        model_dir, vae=vae, image_encoder=None, image_processor=None, torch_dtype=dtype)
    assert pipe.config.expand_timesteps, "TI2V-5B conditions on the frame through expand_timesteps"
    pipe.text_encoder.to("cuda")
    with torch.no_grad():
        pos, neg = pipe.encode_prompt(g["prompt"], g["negative_prompt"], device=torch.device("cuda"))
    pipe.text_encoder = None
    torch.cuda.empty_cache()
    pipe.to("cuda")
    pipe.set_progress_bar_config(disable=True)

    def run(image, generator):
        return pipe(
            image, height=H, width=W, num_frames=g["num_frames"],
            num_inference_steps=g["num_inference_steps"], guidance_scale=g["guidance_scale"],
            prompt_embeds=pos, negative_prompt_embeds=neg,
            generator=generator, output_type="pil",
        ).frames[0]
    return run


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("--frames-root", required=True, type=Path)
    ap.add_argument("--outputs-root", required=True, type=Path)
    ap.add_argument("--model-dir", required=True, type=Path, help="local snapshot of the SVD repo")
    ap.add_argument("--conditions", nargs="*", help="only these condition folders (default: all)")
    ap.add_argument("--shard", default="0/1", help="i/n: process every n-th work item starting at i")
    args = ap.parse_args()

    cfg, cfg_hash = load_config(args.config)
    want_rev = f"{cfg['model']['repo_id']}@{cfg['model']['revision']}"
    have_rev = (args.model_dir / "REVISION").read_text().strip()
    if have_rev != want_rev:
        sys.exit(f"weights are {have_rev}, config wants {want_rev}")
    W, H = cfg["input"]["width"], cfg["input"]["height"]
    nf = cfg["generation"]["num_frames"]
    shard_i, shard_n = map(int, args.shard.split("/"))

    inputs = find_inputs(args.frames_root, args.conditions)
    if not inputs:
        sys.exit(f"no inputs under {args.frames_root}")
    bad = validate_inputs(inputs, W, H)
    if bad:
        print(f"REJECTED {len(bad)} input(s); fix them upstream, nothing is resized here:", file=sys.stderr)
        for b in bad:
            print("  " + b, file=sys.stderr)
        sys.exit(2)

    work = [(c, clip, f, s) for (c, clip, f) in inputs for s in cfg["seeds"]]
    work = work[shard_i::shard_n]
    todo = [w for w in work
            if not is_complete(args.outputs_root / w[0] / w[1] / w[2].stem / f"seed{w[3]}", nf)]
    print(f"{len(inputs)} inputs x {len(cfg['seeds'])} seeds; shard {args.shard}: "
          f"{len(work)} runs, {len(work) - len(todo)} already done, {len(todo)} to do", flush=True)
    if not todo:
        return

    import torch

    torch.backends.cuda.matmul.allow_tf32 = cfg["runtime"]["tf32"]
    torch.backends.cudnn.allow_tf32 = cfg["runtime"]["tf32"]
    torch.backends.cudnn.benchmark = False

    log_dir = args.outputs_root / "_logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    env = env_info(torch)
    env.update(config_sha256=cfg_hash, config=cfg, started=datetime.now(timezone.utc).isoformat())

    t0 = time.perf_counter()
    load = {"svd": load_svd, "wan": load_wan}[cfg["model"].get("pipeline", "svd")]
    generate = load(cfg, args.model_dir)
    env["model_load_seconds"] = round(time.perf_counter() - t0, 2)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    (log_dir / f"session_{env['slurm_job_id']}_{stamp}.json").write_text(json.dumps(env, indent=2))
    print(json.dumps({k: v for k, v in env.items() if k != "config"}, indent=1), flush=True)

    runs_log = open(log_dir / "runs.jsonl", "a")
    failures = 0
    for n, (cond, clip, f, seed) in enumerate(todo):
        out_dir = args.outputs_root / cond / clip / f.stem / f"seed{seed}"
        tmp_dir = out_dir.with_name(out_dir.name + ".tmp")
        if tmp_dir.exists():  # partial output from an interrupted run
            shutil.rmtree(tmp_dir)
        tmp_dir.mkdir(parents=True)

        image = Image.open(f)
        image.load()
        torch.cuda.reset_peak_memory_stats()
        torch.cuda.synchronize()
        t_gen = time.perf_counter()
        frames = generate(image, torch.Generator(device="cuda").manual_seed(seed))
        torch.cuda.synchronize()
        gen_s = time.perf_counter() - t_gen

        t_save = time.perf_counter()
        for i, im in enumerate(frames):
            im.save(tmp_dir / f"{i:02d}.png")  # lossless; never MP4
        save_s = time.perf_counter() - t_save

        problems, stats = frame_stats(frames, W, H, nf)
        rec = {
            "condition": cond, "clip": clip, "frame": f.stem, "seed": seed, "input": str(f),
            "gen_seconds": round(gen_s, 3), "save_seconds": round(save_s, 3),
            "peak_alloc_gib": round(torch.cuda.max_memory_allocated() / 2**30, 3),
            "peak_reserved_gib": round(torch.cuda.max_memory_reserved() / 2**30, 3),
            "gpu": env["gpu"], "host": env["host"], "slurm_job_id": env["slurm_job_id"],
            "config_sha256": cfg_hash, "first_run_in_job": n == 0,
            "problems": problems, "finished": datetime.now(timezone.utc).isoformat(),
        }
        runs_log.write(json.dumps(rec) + "\n")
        runs_log.flush()
        print(json.dumps(rec), flush=True)
        if problems:  # leave the .tmp dir for inspection; it will be redone on resubmit
            failures += 1
            continue
        (tmp_dir / "meta.json").write_text(json.dumps({**rec, "frame_stats": stats}, indent=1))
        if out_dir.exists():
            shutil.rmtree(out_dir)  # incomplete earlier output (no meta.json)
        tmp_dir.rename(out_dir)

    runs_log.close()
    if failures:
        sys.exit(f"{failures} run(s) failed the output check")


if __name__ == "__main__":
    main()
