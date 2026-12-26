"""Write a 1024x576 flat-colour cartoon-like test frame (placeholder until real Anita frames arrive)."""
import sys
from pathlib import Path

from PIL import Image, ImageDraw

out = Path(sys.argv[1])
if out.exists():
    sys.exit(0)
out.parent.mkdir(parents=True, exist_ok=True)

im = Image.new("RGB", (1024, 576), (196, 224, 240))
d = ImageDraw.Draw(im)
d.rectangle([0, 420, 1024, 576], fill=(120, 170, 90))
d.ellipse([820, 40, 940, 160], fill=(250, 215, 90))
d.ellipse([380, 220, 560, 400], fill=(220, 90, 60), outline=(30, 20, 20), width=6)
d.ellipse([430, 270, 460, 300], fill=(255, 255, 255), outline=(30, 20, 20), width=3)
d.ellipse([490, 270, 520, 300], fill=(255, 255, 255), outline=(30, 20, 20), width=3)
d.arc([440, 310, 510, 370], 20, 160, fill=(30, 20, 20), width=5)
d.polygon([(120, 420), (200, 260), (280, 420)], fill=(90, 120, 70), outline=(30, 20, 20))
im.save(out)
print(f"wrote {out}")
