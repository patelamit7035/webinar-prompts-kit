"""Pencil marks: every mark is a path or a handwritten text in slide pixels, drawn over time."""
import math
import cv2
from .common import *
def smooth(p, n=70):
    p = np.array(p, float); s = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]; u = np.linspace(0, s[-1], n); q = np.stack([np.interp(u, s, p[:, 0]), np.interp(u, s, p[:, 1])], 1); k = np.hanning(9); k /= k.sum(); z = np.pad(q, ((4, 4), (0, 0)), "edge"); return np.stack([np.convolve(z[:, i], k, "valid") for i in (0, 1)], 1)
def underline(x0, x1, y, amp=5.): u = np.linspace(0, 1, 60); return np.stack([x0 + (x1 - x0) * u, y + amp * np.sin(u * 6.5 + x0) - 1.6 * amp * u], 1)
def ring(x0, y0, x1, y1, px, py):
    th = np.linspace(-2.4, -2.4 + 2 * math.pi * 1.08, 100); e = np.linspace(0, 1, 100); cx, cy, rx, ry = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2 + px, (y1 - y0) / 2 + py
    return np.stack([cx + rx * np.cos(th) * (1 + .02 * np.sin(3 * th)) + 10 * e, cy + ry * np.sin(th) * (1 + .03 * np.cos(2 * th)) - 9 * e], 1)
def box(x0, y0, x1, y1): mx, my = (x0 + x1) / 2, (y0 + y1) / 2; return smooth([(x0, y0 + 2), (mx, y0 - 2), (x1, y0), (x1 + 2, my), (x1, y1), (mx, y1 + 1), (x0, y1), (x0 - 2, my), (x0, y0 + 1)], 140)
def tick(x, y, s): return np.concatenate([np.linspace((x - 34 * s, y), (x - 8 * s, y + 28 * s), 14), np.linspace((x - 8 * s, y + 28 * s), (x + 46 * s, y - 40 * s), 26)])
def cross(x, y, s): r = 30 * s; return [np.linspace((x - r, y - r), (x + r, y + r), 20), np.linspace((x + r, y - r), (x - r, y + r), 20)]
def strike(x0, x1, y): u = np.linspace(0, 1, 50); return np.stack([x0 + (x1 - x0) * u, y + 5 * np.sin(u * 9) - 6 * u], 1)
@lru_cache(64)
def hand(text, size, rot=-2):
    z = size * 2; w = int(text_width(text, "hand", z)); im = Image.new("L", (w + 80, int(z * 1.7)), 0); draw_text(ImageDraw.Draw(im), 40, int(z * 1.1), text, "hand", z, 255, stroke_width=3, stroke_fill=255); im = im.rotate(-rot, expand=True, resample=Image.BICUBIC)
    b = im.getbbox(); im = im.crop((b[0] - 4, b[1] - 4, b[2] + 4, b[3] + 4)); m = np.asarray(im.resize((im.width // 2, im.height // 2), Image.LANCZOS)).astype(np.float32) / 255; h, w = m.shape; on = m > .4; c = on.any(0)
    return m, np.where(c, on.argmax(0), -1), np.where(c, h - 1 - on[::-1].argmax(0), -1)
def finish(m):
    """Adds the drawing data to a planned mark (after it was read from the file)."""
    if m["k"] == "w": m["m"], m["lo"], m["hi"] = hand(m["text"], m["size"])
    else: m["p"] = np.array(m["p"], float)
    m["c"] = np.array(m["c"], np.float32); return m
def raster(m, x=1.):
    """(soft mask, left, top) of a mark that is drawn to the share x."""
    if m["k"] == "w":
        a = m["m"]; w = a.shape[1]
        return (a if x >= 1 else a * np.clip(x * w - np.arange(w, dtype=np.float32) + 1, 0, 1)[None]), int(m["x"]), int(m["y"])
    q = m["p"][:max(2, int(len(m["p"]) * x)) if x < 1 else None]; a0 = np.maximum(q.min(0).astype(int) - 20, 0); a1 = np.minimum(q.max(0).astype(int) + 20, (W, H)); L = np.zeros((max(1, a1[1] - a0[1]), max(1, a1[0] - a0[0])), np.uint8)
    cv2.polylines(L, [np.round((q - a0) * 16).astype(np.int32)], False, 255, int(m["w"]), cv2.LINE_AA, 4); return L.astype(np.float32) / 255, int(a0[0]), int(a0[1])
def tip(m, x):
    if m["k"] != "w": q = m["p"]; return q[min(len(q) - 1, int(x * (len(q) - 1)))]
    w = m["m"].shape[1]; i = min(w - 1, int(x * w)); j = i
    while j > 0 and m["lo"][j] < 0: j -= 1
    lo, hi = m["lo"][j], m["hi"][j]; return np.array([m["x"] + i, m["y"] + lo + (hi - lo) * (.5 + .5 * math.sin(i * .55))], float)
def blit(C, col, a, x, y):
    """Puts a colour or a picture with a soft mask on a uint8 frame."""
    h, w = a.shape[:2]; X0, Y0, X1, Y1 = max(0, x), max(0, y), min(C.shape[1], x + w), min(C.shape[0], y + h)
    if X1 <= X0 or Y1 <= Y0: return
    A = a[Y0 - y:Y1 - y, X0 - x:X1 - x, None]; r = C[Y0:Y1, X0:X1]; c = col[Y0 - y:Y1 - y, X0 - x:X1 - x] if isinstance(col, np.ndarray) and col.ndim == 3 else np.asarray(col, np.float32); r[:] = (r * (1 - A) + c * A + .5).astype(np.uint8)
def pencil():
    k = 3; im = Image.new("RGBA", (260 * k, 260 * k), (0, 0, 0, 0)); d = ImageDraw.Draw(im); u = np.array([1, -1]) / 2**.5; v = np.array([1, 1]) / 2**.5; o = np.array([8, 252]); P = lambda a, b: tuple(((o + u * a + v * b) * k).tolist()); g = lambda c, *p: d.polygon([P(*q) for q in p], fill=c)
    g((247, 181, 32), (46, -15), (270, -15), (270, 15), (46, 15)); g((255, 208, 84), (46, -15), (270, -15), (270, -5), (46, -5)); g((214, 146, 16), (46, 5), (270, 5), (270, 15), (46, 15)); g((240, 208, 164), (0, 0), (46, -15), (46, 15)); g((48, 44, 52), (0, 0), (17, -5.5), (17, 5.5))
    g((190, 190, 198), (270, -15), (290, -15), (290, 15), (270, 15)); g((240, 120, 140), (290, -15), (316, -15), (316, 15), (290, 15)); return np.asarray(im.resize((260, 260), Image.LANCZOS)).astype(np.float32)

# ---------- captions: 3 to 5 words, one line
def chunks(words):
    """Splits [[word, start, end, ..]] into short caption lines at commas and full stops. A new sentence always starts a new line."""
    ph = [[]]
    for i, x in enumerate(words):
        ph[-1].append(x)
        if i < len(words) - 1 and (x[0][-1] in ",.!?।:;" or words[i + 1][1] - x[2] > .6): ph.append([])
    m = []
    for q in ph:
        if m and m[-1][-1][0][-1] not in ".!?।" and (len(q) == 1 or len(m[-1]) == 1) and len(m[-1]) + len(q) <= 6 and q[0][1] - m[-1][-1][2] < 1.2: m[-1] = m[-1] + q
        else: m.append(q)
    c = []
    for q in m:
        n = -(-len(q) // 5) if len(q) != 6 else 1; i = 0
        for z in [len(q) // n + (1 if i < len(q) % n else 0) for i in range(n)]: c.append(q[i:i + z]); i += z
    return [dict(w=q, a=q[0][1] - .04, e=min(c[i + 1][0][1] - .04 if i < len(c) - 1 else 1e9, q[-1][2] + .5)) for i, q in enumerate(c)]
CAP_Y, CAP_H = 1027, 48
@lru_cache(256)
def caption(ws, j, look):
    """One caption picture, word j highlighted."""
    look = dict(look); z = 72
    while z > 40 and sum(text_width(w, "caption", z) for w in ws) + 22 * len(ws) + 84 > 2 * 1500: z -= 2
    L = [text_width(w, "caption", z) for w in ws]; w = int(sum(L) + 22 * (len(ws) - 1)) + 84; w += w % 2; im = Image.new("RGBA", (w, 96), (0, 0, 0, 0)); d = ImageDraw.Draw(im); d.rounded_rectangle([0, 0, w - 1, 95], 48, fill=rgb(look["pill"]) + (214,)); x = 42
    for k, (t, b) in enumerate(zip(ws, L)): draw_text(d, x, 71, t, "caption", z, rgb(look["active"] if k == j else look["text"]) + (255,)); x += b + 22
    return np.asarray(im.resize((w // 2, CAP_H), Image.LANCZOS)).astype(np.float32)
