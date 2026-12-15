#!/usr/bin/env python3
"""Make WebP copies of every img/room-*-n.jpg: full size (<name>.webp) and a 360px-wide card size (<name>-360.webp).
Safe to re-run: skips files that are already newer than their jpg. Run before tools/seo.py."""
import glob, os
from PIL import Image
n = 0
for jpg in sorted(glob.glob("img/room-*-n.jpg")):
    base = jpg[:-4]
    for out, w in ((base + ".webp", None), (base + "-360.webp", 360)):
        if os.path.exists(out) and os.path.getmtime(out) >= os.path.getmtime(jpg):
            continue
        im = Image.open(jpg).convert("RGB")
        if w:
            im = im.resize((w, round(im.height * w / im.width)), Image.LANCZOS)
        im.save(out, "WEBP", quality=78, method=6)
        n += 1
print(f"webp: wrote {n} files")
