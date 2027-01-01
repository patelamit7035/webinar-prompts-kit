"""Draw a 3D product box (course, offer, bonus) with the real name on it. Transparent PNG.
Run:  uv run --no-project --python 3.12 --with pillow --with numpy python make_box.py OUT.png MAIN ACCENT "TITLE" [--tag "BONUS 1"] [--line "one short line"] [--foot "12 live classes"] [--object picture.png] [--style main|accent|light]
MAIN and ACCENT are the same hex colours as in make_kit.py. --object is a picture from the recoloured kit, or the user's own."""
import argparse, os, colorsys
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
p = argparse.ArgumentParser()
for a in ("out", "main", "accent", "title"): p.add_argument(a)
for a in ("tag", "line", "foot", "object"): p.add_argument("--" + a, default="")
p.add_argument("--style", default="main", choices=["main", "accent", "light"]); A = p.parse_args()
rgb = lambda h: tuple(int(h.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4))
def shade(c, v, s=1):
    h, s0, v0 = colorsys.rgb_to_hsv(*[x / 255 for x in c]); return tuple(int(255 * x) for x in colorsys.hsv_to_rgb(h, min(s0 * s, 1), v))
lum = lambda c: sum(w * (x / 255) ** 2.2 for w, x in zip((.2126, .7152, .0722), c))
mix = lambda a, b, t: tuple(int(x + (y - x) * t) for x, y in zip(a, b))
MAIN, ACC = rgb(A.main), rgb(A.accent)
if A.style == "main": top, bot, ink, hi, band, bandink = shade(MAIN, .62, .95), shade(MAIN, .2), (255, 255, 255), ACC, ACC, shade(MAIN, .14)
elif A.style == "accent": top, bot, ink, hi, band, bandink = mix(ACC, (255, 255, 255), .22), mix(ACC, (0, 0, 0), .1), shade(MAIN, .16), shade(MAIN, .3), shade(MAIN, .24), (255, 255, 255)
else: top, bot, ink, hi, band, bandink = (255, 255, 255), mix(MAIN, (255, 255, 255), .84), shade(MAIN, .2), shade(MAIN, .5), shade(MAIN, .3), (255, 255, 255)
if lum(band) > .3: bandink = shade(MAIN, .14)
HEAVY = ["/System/Library/Fonts/Supplemental/Arial Black.ttf", "C:/Windows/Fonts/ariblk.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]
BOLD = [("/System/Library/Fonts/HelveticaNeue.ttc", 1), ("C:/Windows/Fonts/segoeuib.ttf", 0), ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 0)]
def font(size, text, heavy=False):
    if heavy and "₹" not in text:                       # Arial Black has no rupee sign
        for f in HEAVY:
            if os.path.exists(f): return ImageFont.truetype(f, size)
    for f, i in BOLD:
        if os.path.exists(f): return ImageFont.truetype(f, size, index=i)
    return ImageFont.load_default(size)
W, H, D = 1000, 1340, 300                                # front, height, spine
def grad(w, h, a, b):
    Y, X = np.mgrid[0:h, 0:w].astype(np.float32); t = np.clip(Y / h * .8 + X / w * .2, 0, 1)[..., None]
    return np.array(a, np.float32) * (1 - t) + np.array(b, np.float32) * t
def fit(text, width, big, small, lines, heavy=True):
    """the biggest size at which the whole text fits, without breaking a word"""
    d = ImageDraw.Draw(Image.new("L", (9, 9)))
    for s in range(big, small - 1, -4):
        f = font(s, text, heavy); rows, cur = [], ""
        for w in text.split():
            n = (cur + " " + w).strip()
            if d.textlength(n, f) <= width: cur = n
            else: rows.append(cur); cur = w
        rows = [r for r in rows + [cur] if r]
        if len(rows) <= lines and all(d.textlength(r, f) <= width for r in rows): return f, s, rows
    raise SystemExit(f"text is too long for the box: {text!r}. Use fewer words.")
# front
a = grad(W, H, top, bot); Y, X = np.mgrid[0:H, 0:W].astype(np.float32)
GY = 880
glow = np.exp(-(((X - W / 2) ** 2 + (Y - 880) ** 2) / (2 * 300 ** 2)))[..., None]
a += (np.array(mix(top, (255, 255, 255), .35), np.float32) - a) * glow * (.55 if A.style != "light" else .0)
for r in range(330, 1500, 120): a += (255 - a) * np.clip(1.6 - np.abs(np.hypot(X - W / 2, Y - 880) - r), 0, 1)[..., None] * .06
front = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)); d = ImageDraw.Draw(front); y = 84
if A.tag:
    f = font(42, A.tag); w = d.textlength(A.tag, f); d.rounded_rectangle((70, y, 70 + w + 64, y + 74), 37, fill=band); d.text((102, y + 37), A.tag, bandink, f, anchor="lm"); y += 112
f, s, rows = fit(A.title.upper(), W - 140, 190 if len(A.title) < 9 else 132, 56, 3 if len(A.title) < 30 else 4)
for i, r in enumerate(rows): d.text((70, y), r, hi if i == len(rows) - 1 and len(rows) > 1 else ink, f); y += int(s * 1.12)
y += 44
if A.line:
    f, s, rows = fit(A.line, W - 140, 48, 34, 2, False)
    for r in rows: d.text((70, y), r, mix(ink, top, .12), f); y += int(s * 1.25)
foot = H - 150 if A.foot else H - 50
if A.object:
    o = Image.open(A.object).convert("RGBA"); o = o.crop(o.getbbox()); room = foot - y - 70; k = min(room / o.height, 660 / o.width, 620 / o.height)
    if k * o.height < 200: raise SystemExit("no space left for the picture: shorten the title or the line")
    o = o.resize((int(o.width * k), int(o.height * k)), Image.LANCZOS); px, py = (W - o.width) // 2, y + 35 + (room - o.height) // 2
    sh = Image.new("L", (W, H)); sh.paste(o.getchannel("A").point(lambda v: v * .5), (px + 14, py + 26)); front.paste(shade(MAIN, .06), mask=sh.filter(ImageFilter.GaussianBlur(24))); front.paste(o, (px, py), o)
if A.foot:
    d.rectangle((0, foot, W, H), fill=band); f, s, rows = fit(A.foot, W - 120, 56, 34, 1, False); d.text((W / 2, foot + 75), rows[0], bandink, f, anchor="mm")
# spine
side = Image.fromarray((grad(D, H, top, bot) * (.58 if A.style != "light" else .8)).astype(np.uint8)); strip = Image.new("RGBA", (H, D)); ds = ImageDraw.Draw(strip)
f, s, rows = fit(A.title.upper(), H - 330, 84, 34, 1 if len(A.title) < 26 else 2)
for i, r in enumerate(rows): ds.text((H / 2 + 40, D / 2 + (i - (len(rows) - 1) / 2) * s * 1.15), r, ink + (255,), f, anchor="mm")
strip = strip.rotate(90, expand=True); side.paste(strip, (0, 0), strip)
if A.foot: ImageDraw.Draw(side).rectangle((0, foot, D, H), fill=tuple(int(c * .7) for c in band))
# light on the faces
def light(im, lo, hi_, sweep):
    b = np.asarray(im).astype(np.float32); h, w = b.shape[:2]; y_, x_ = np.mgrid[0:h, 0:w].astype(np.float32); b *= (hi_ + (lo - hi_) * x_ / w)[..., None]
    b += (255 - b) * (np.clip(1 - np.abs((x_ + y_ * .45) - w * .62) / (w * .3), 0, 1) ** 2 * sweep)[..., None]
    return Image.fromarray(np.clip(b, 0, 255).astype(np.uint8))
front, side = light(front, .9, 1.05, .1), light(side, 1.05, .78, .05)
# the 3D view: camera a little to the left and above
CW, CH, ang, dist = 1700, 1900, np.radians(30), 4600
def pt(x, y, z):
    x, y = x - W / 2, y - H / 2; xr, zr = x * np.cos(ang) - z * np.sin(ang), x * np.sin(ang) + z * np.cos(ang)
    e = np.radians(6); yr, zr = y * np.cos(e) - zr * np.sin(e), zr * np.cos(e) + y * np.sin(e)
    k = dist / (dist + zr + 400); return (CW / 2 + 40 + xr * k * 1.18, CH / 2 - 60 + yr * k * 1.18)
def place(im, quad):
    w, h = im.size; M, v = [], []
    for (X_, Y_), (u, t) in zip(quad, [(0, 0), (w, 0), (w, h), (0, h)]):
        M += [[X_, Y_, 1, 0, 0, 0, -u * X_, -u * Y_], [0, 0, 0, X_, Y_, 1, -t * X_, -t * Y_]]; v += [u, t]
    c = np.linalg.solve(np.array(M), np.array(v)); m = Image.new("L", (CW * 2, CH * 2)); ImageDraw.Draw(m).polygon([(a * 2, b * 2) for a, b in quad], fill=255)
    return im.transform((CW, CH), Image.PERSPECTIVE, c, Image.BICUBIC), m.resize((CW, CH), Image.LANCZOS)
F = [pt(0, 0, 0), pt(W, 0, 0), pt(W, H, 0), pt(0, H, 0)]; S = [pt(0, 0, D), pt(0, 0, 0), pt(0, H, 0), pt(0, H, D)]; T = [pt(0, 0, D), pt(W, 0, D), pt(W, 0, 0), pt(0, 0, 0)]
box = Image.new("RGBA", (CW, CH)); lid = Image.new("RGB", (200, 200), mix(top, (255, 255, 255), .3))
for im, q in ((lid, T), (side, S), (front, F)):
    im, m = place(im, q); box.paste(im, (0, 0), m)
edge = Image.new("RGBA", (CW, CH)); e = ImageDraw.Draw(edge); e.line([F[0], F[3]], fill=(255, 255, 255, 120), width=5); e.line([F[0], F[1]], fill=(255, 255, 255, 110), width=4); e.line([S[0], S[1]], fill=(255, 255, 255, 70), width=3)
box = Image.alpha_composite(box, Image.composite(edge.filter(ImageFilter.GaussianBlur(1.2)), Image.new("RGBA", (CW, CH)), box.getchannel("A")))
sh = Image.new("L", (CW, CH)); q = [S[3], F[3], F[2], pt(W, H, D)]; ds = ImageDraw.Draw(sh); ds.polygon([(x + 26, y + 20) for x, y in q], fill=170); soft = sh.filter(ImageFilter.GaussianBlur(34)); ds.polygon([(x + 4, y + 5) for x, y in q], fill=230)
sh = Image.fromarray(np.maximum(np.asarray(soft), (np.asarray(sh.filter(ImageFilter.GaussianBlur(9))) * .8).astype(np.uint8)))
res = Image.new("RGBA", (CW, CH), shade(MAIN, .05) + (0,)); res.putalpha(sh); res = Image.alpha_composite(res, box); res = res.crop(res.getbbox()); res.save(A.out); print("box ready:", A.out, res.size)
