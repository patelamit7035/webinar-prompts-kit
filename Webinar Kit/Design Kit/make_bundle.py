"""Put all offer boxes together as one bundle. Transparent PNG, every name and value stays readable.
Run:  uv run --no-project --python 3.12 --with pillow --with numpy python make_bundle.py OUT.png WHOLE-OFFER.png PART1.png PART2.png ... [BONUS1.png ...]
The first picture is the box of the whole offer: it stands big in the middle. 2 to 13 boxes, in the order of the offer. The user's own box pictures can be used too (transparent PNG)."""
import sys
from PIL import Image
out, files = sys.argv[1], sys.argv[2:]
if not 2 <= len(files) <= 13: raise SystemExit("give 2 to 13 boxes: first the whole offer, then the parts and the bonuses")
def load(f, h):
    im = Image.open(f).convert("RGBA"); im = im.crop(im.getbbox()); return im.resize((round(im.width * h / im.height), h), Image.LANCZOS)
rest = files[1:]; n = len(rest); BIG, LAP = 1400, .1       # a box covers only the plain side of the next one, never its words
if n <= 5: h, top, low = (1000 if n <= 4 else 860), [], rest                # one row
else:                                                                       # two rows: boxes stacked on both sides of the big one
    h = 715; c = 4 if n <= 8 else 6; top, low = rest[:n - c], rest[n - c:]
L = (len(low) + 1) // 2; big = load(files[0], BIG); low, top = [load(f, h) for f in low], [load(f, h) for f in top]
step = round(max(i.width for i in low + top) * (1 - LAP))
W = step * len(low) + big.width + 400; H = BIG + 60; res = Image.new("RGBA", (W, H)); x0 = 100
col = [x0 + i * step for i in range(L)] + [x0 + L * step + round(big.width * (1 - LAP)) + i * step for i in range(len(low) - L)]
lt = (len(top) + 1) // 2; use = list(range(L - lt, L)) + list(range(L, L + len(top) - lt))      # upper boxes stand next to the big one
spots = [(i, x, H) for i, x in zip(low, col)] + [(i, col[u], H - h + 30) for i, u in zip(top, use)] + [(big, x0 + L * step, H)]
for im, x, base in sorted(spots, key=lambda q: (-q[1], -q[2])):
    layer = Image.new("RGBA", (W, H)); layer.paste(im, (x, base - im.height)); res.alpha_composite(layer)
res = res.crop(res.getbbox()); res.save(out); print("bundle ready:", out, res.size, "boxes:", len(files))
