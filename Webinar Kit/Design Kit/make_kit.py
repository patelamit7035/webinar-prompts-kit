"""Make the whole kit in any brand palette: recolours the 3D objects and draws matching backgrounds.
Run:  uv run --python 3.12 --with pillow --with numpy python make_kit.py OUT_FOLDER MAIN ACCENT [PROBLEM]
      (or: pip install pillow numpy, then python make_kit.py ...)
MAIN replaces the green, ACCENT replaces the gold, PROBLEM replaces the red. Colours are hex, for example 1E3A8A F59E0B DC2626."""
import sys, os, glob, colorsys
import numpy as np
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__))
out, main, accent = sys.argv[1:4]; problem = sys.argv[4] if len(sys.argv) > 4 else None
hsv = lambda h: colorsys.rgb_to_hsv(*[int(h.lstrip("#")[i:i+2], 16) / 255 for i in (0, 2, 4)])
RULES = [((95, 200), hsv("22B07A"), hsv(main)), ((30, 62), hsv("F2B01E"), hsv(accent))]
if problem: RULES += [((-22, 24), hsv("D23A1E"), hsv(problem))]
_m = main.lstrip('#'); LUM = sum(w * (int(_m[i:i+2], 16) / 255) ** 2.2 for w, i in ((.2126, 0), (.7152, 2), (.0722, 4)))
LIFT = .62 if LUM < .05 else .8 if LUM < .12 else 1   # a dark main colour (navy, maroon) gets lighter objects, so they stay visible on dark slides
def recolour(path, dst):
    im = Image.open(path); alpha = im.getchannel("A") if im.mode == "RGBA" else None
    a = np.asarray(im.convert("RGB")).astype(np.float32) / 255
    mx, mn = a.max(-1), a.min(-1); d = mx - mn; s = np.where(mx > 0, d / np.maximum(mx, 1e-6), 0); r, g, b = a[..., 0], a[..., 1], a[..., 2]; dd = np.maximum(d, 1e-6)
    h = np.where(mx == r, (g - b) / dd % 6, np.where(mx == g, (b - r) / dd + 2, (r - g) / dd + 4)) * 60; res = a.copy()
    for (lo, hi), base, new in RULES:
        x = (h + 180) % 360 - 180 if lo < 0 else h
        w = np.clip((x - lo) / 8 + .5, 0, 1) * np.clip((hi - x) / 8 + .5, 0, 1) * np.clip(s * 8, 0, 1)
        ns = np.clip(s * (new[1] / max(base[1], .05)), 0, 1); k = new[2] / base[2]; nv = np.clip(mx * (k if k < 1 else 1 + (k - 1) * .6), 0, 1)
        if new is RULES[0][2] and 'glow' not in path: nv = nv ** LIFT
        q = new[0] * 6; i = int(q) % 6; f = q - int(q); p, qv, t = nv * (1 - ns), nv * (1 - ns * f), nv * (1 - ns * (1 - f))
        c = [(nv, t, p), (qv, nv, p), (p, nv, t), (p, qv, nv), (t, p, nv), (nv, p, qv)][i]
        res += (np.stack(c, -1) - a) * w[..., None]
    o = Image.fromarray((np.clip(res, 0, 1) * 255).astype(np.uint8))
    if alpha is not None: o.putalpha(alpha)
    os.makedirs(os.path.dirname(dst), exist_ok=True); o.save(dst, **({"quality": 92} if dst.endswith("jpg") else {}))
def rgb(h, s_, v): return np.array(colorsys.hsv_to_rgb(h, min(s_, 1), min(v, 1)), np.float32)
W, H = 1920, 1080; Y, X = np.mgrid[0:H, 0:W].astype(np.float32); rng = np.random.default_rng(7)
def blob(cx, cy, r): return np.exp(-(((X - cx) ** 2 + (Y - cy) ** 2) / (2 * r * r)))[..., None]
def background(name, corner, middle, glow, warm, gx, gy, ring):
    """smooth gradient, one glow behind the main object, one warm corner, thin rings, fine grain against banding"""
    t = ((X / W * .55 + Y / H * .45))[..., None]; a = corner * t + middle * (1 - t)
    a = a + (glow - a) * blob(gx, gy, 430) * .8; a = a + (warm - a) * blob(W * .97, H * 1.05, 330) * (.22 if ring < .2 else .3)
    d = np.sqrt((X - gx) ** 2 + (Y - gy) ** 2)[..., None]
    for r in range(240, 1300, 150): a = a + (1 - a) * np.clip(1.4 - np.abs(d - r), 0, 1) * ring
    a = a + rng.normal(0, .006, (H, W, 1)); os.makedirs(out + "/backgrounds", exist_ok=True)
    Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)).save(f"{out}/backgrounds/{name}.jpg", quality=94)
def backgrounds():
    m, ac, p = hsv(main), hsv(accent), hsv(problem or "D23A1E"); A = rgb(*ac); g = max(m[1], .35)
    deep, mid, lit = rgb(m[0], min(g * 1.1, .9), .07), rgb(m[0], min(g, .85), .19), rgb(m[0], min(g, .8), min(.25 + m[2] * .3, .5))
    for n, gx, gy in (("dark-hero", 1430, 420), ("dark-content", 1750, 90)): background(n, deep, mid, lit, A, gx, gy, .05)
    hi, lo, tint = rgb(m[0], .01, .995), rgb(m[0], min(g * .1, .09), .955), rgb(m[0], min(g * .28, .22), .93)
    for n, gx, gy in (("light-hero", 1430, 420), ("light-content", 1750, 90)): background(n, lo, hi, tint, rgb(ac[0], .25, 1), gx, gy, .45)
    background("white-content", rgb(m[0], .02, .985), hi, rgb(m[0], .08, .98), rgb(ac[0], .14, 1), 1750, 90, .3)
    background("problem-hero", rgb(p[0], p[1], p[2] * .36), rgb(p[0], p[1], p[2] * .82), rgb(p[0], p[1] * .9, min(p[2] * 1.08, 1)), A, 1430, 420, .07)
    background("accent-hero", rgb(ac[0], ac[1], ac[2] * .9), rgb(ac[0], ac[1] * .85, 1), rgb(ac[0], ac[1] * .4, 1), rgb(ac[0], ac[1], ac[2] * .8), 1430, 420, .3)
n = 0
for f in glob.glob(HERE + "/objects/*.png") + glob.glob(HERE + "/backgrounds/glow*.png"):
    recolour(f, os.path.join(out, os.path.relpath(f, HERE))); n += 1
backgrounds(); print(n, "objects recoloured and 7 backgrounds drawn in", out)
