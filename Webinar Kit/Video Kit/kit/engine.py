"""Every frame as a function of time. Reads build/show.json only."""
from . import draw
from .common import *
from .draw import cv2, blit, math
cl = lambda x: max(0., min(1., x)); eo = lambda x: 1 - (1 - cl(x)) ** 3; ss = lambda x: (lambda c: c * c * (3 - 2 * c))(cl(x)); PD = 184
def face(path, bg, zoom=None):
    """The presenter's own photo in a small circle: cut, plain colour behind, thin white ring. The person is not changed."""
    im = Image.open(path).convert("RGBA"); a = np.asarray(im)[..., 3]; k = 4; n = PD * k; q = n - 10 * k; w, h = im.size; cut = (a < 20).mean() > .05; cx, top, hh = w / 2, 0, None
    if cut:
        wd = (a > 128).sum(1); r = np.where(wd > .02 * w)[0]; top = int(r[0]); s = np.convolve(wd[top:], np.ones(9) / 9, "same"); best = 0
        for y in range(int(.05 * h), len(s) - 10):   # head = down to the narrow neck
            best = max(best, s[y])
            if s[y] < .8 * best and s[y] <= s[y:y + int(.06 * h)].min(): hh = y; break
        xs = np.where((a[top:top + (hh or int(.3 * h))] > 128).any(0))[0]; cx = (xs[0] + xs[-1]) / 2 if len(xs) else cx
    side = (hh / .66 if hh else min(w, h)) / (zoom or 1.); side = min(side, 1.6 * w); y0 = top - .11 * side if cut else 0; x0 = cx - side / 2; z = q / side; p = im.resize((max(1, int(w * z)), max(1, int(h * z))), Image.LANCZOS); g = Image.new("RGBA", (q, q), rgb(bg) + (255,)); t = Image.new("RGBA", (q, q), (0, 0, 0, 0)); t.paste(p, (int(-x0 * z), int(-y0 * z))); g.alpha_composite(t)
    o = Image.new("RGBA", (n, n), (0, 0, 0, 0)); ImageDraw.Draw(o).ellipse([0, 0, n - 1, n - 1], fill=(255, 255, 255, 255)); m = Image.new("L", (q, q), 0); ImageDraw.Draw(m).ellipse([0, 0, q - 1, q - 1], fill=255); o.paste(g, (5 * k, 5 * k), m); return np.asarray(o.resize((PD, PD), Image.LANCZOS)).astype(np.float32)

class Show:
    def __init__(s, build):
        s.b = build; J = load_json(os.path.join(build, "show.json")); s.J = J; s.S = J["slides"]; s.look = J["look"]; s.lk = tuple(s.look["caption"].items()); s.pc = draw.pencil(); s.psh = cv2.GaussianBlur(s.pc[..., 3] / 255, (0, 0), 7) * .28
        s.fc = face(J["presenter"], s.look["photo_background"], J.get("face_zoom")) if J.get("presenter") else None; m = np.zeros((PD + 40, PD + 40), np.float32); cv2.circle(m, (PD // 2 + 20, PD // 2 + 20), PD // 2 - 2, 1., -1); s.fs = cv2.GaussianBlur(m, (0, 0), 8) * .32; s.clip_ = {}; s.end_ = {}
        for o in s.S:
            for m in o["marks"] + o["qmarks"]: draw.finish(m); m["end"] = m["end"] if m["end"] is not None else 1e9
            o["ch"] = draw.chunks(o["words"])
        s.load = lru_cache(6)(lambda f: np.asarray(Image.open(os.path.join(build, f)).convert("RGB")))
        s.base = lru_cache(5)(s._base)
        if any(o.get("panel") is not None for o in s.S): a = np.asarray(Image.open(os.path.join(build, "states", "panel.png"))).astype(np.float32); s.pan = a[..., :3], a[..., 3] / 255
    def _base(s, i, k, done, panel):
        """Slide state k with the finished marks on it."""
        C = s.load(s.S[i]["states"][k][1]).copy()
        if panel: blit(C, *s.pan, 1440, 58)
        for z in done: m = s.S[i]["marks"][z]; r, x, y = draw.raster(m); blit(C, m["c"], r * .96, x, y)
        return C
    def slide(s, i, t):
        o = s.S[i]; st = o["states"]; k = max([z for z, q in enumerate(st) if t >= q[0]] or [0]); a = cl((t - st[k][0]) / .25); M = o["marks"]; done = tuple(z for z, m in enumerate(M) if m["b"] <= t < m["end"]); pt = o.get("panel"); pa = 0 if pt is None else 1 if pt < 0 else eo((t - pt) / .55); C = s.base(i, k, done, pa >= 1)
        C = cv2.addWeighted(s.base(i, k - 1, done, pa >= 1), 1 - a, C, a, 0) if k and a < 1 else C.copy()
        if 0 < pa < 1: blit(C, *s.pan, 1440 + int((1 - pa) * 480), 58)
        for z, m in enumerate(M):
            if z in done or t < m["a"] or t > m["end"] + .3: continue
            x = cl((t - m["a"]) / (m["b"] - m["a"])); r, X, Y = draw.raster(m, x if m["k"] == "w" else ss(x)); blit(C, m["c"], r * .96 * (1 - cl((t - m["end"]) / .3)), X, Y)
        b = o.get("bubble")
        if b and b[4] <= t <= b[5] + .3: s.bubble(C, b, min(ss((t - b[4]) / .3), 1 - cl((t - b[5]) / .3)))
        return C
    def bubble(s, C, b, al):
        if not hasattr(s, "bub"): s.bub = {}
        k = tuple(b)
        if k not in s.bub:
            w, h = b[2], b[3]; im = Image.new("RGBA", (w * 2, h * 2 + 50), (0, 0, 0, 0)); d = ImageDraw.Draw(im); d.rounded_rectangle([0, 0, w * 2 - 1, h * 2 - 1], 50, fill=(255, 255, 255, 255)); d.polygon([(90, h * 2 - 4), (190, h * 2 - 4), (100, h * 2 + 46)], fill=(255, 255, 255, 255)); draw_text(d, w, 104, b[6], "label", 80, (15, 31, 26, 255), "m"); s.bub[k] = np.asarray(im.resize((w, h + 25), Image.LANCZOS)).astype(np.float32)
        p = s.bub[k]; blit(C, p[..., :3], p[..., 3] / 255 * al, b[0], b[1] + int((1 - al) * 14))
    def pen(s, C, M, t, rs=(46, 38.)):
        cur = [m for m in M if m["a"] <= t < m["b"]]; prv = [m for m in M if m["b"] <= t]; nxt = [m for m in M if m["a"] > t]
        if cur: m = cur[-1]; x = (t - m["a"]) / (m["b"] - m["a"]); p = draw.tip(m, x if m["k"] == "w" else ss(x)); al = 1
        else:
            p0 = draw.tip(prv[-1], 1) if prv else None; p1 = draw.tip(nxt[0], 0) if nxt else None; g0 = t - prv[-1]["b"] if prv else 99; g1 = nxt[0]["a"] - t if nxt else 99; rest = lambda p: p + np.array(rs)
            if prv and nxt and g0 + g1 < 1.1: u = ss(g0 / (g0 + g1)); p = p0 * (1 - u) + p1 * u + np.array([0, -26 * math.sin(u * math.pi)]); al = 1
            elif g1 < .55: u = ss(1 - g1 / .55); p = rest(p1) * (1 - u) + p1 * u; al = u
            elif g0 < .9: u = ss(g0 / .6); p = p0 * (1 - u) + rest(p0) * u; al = 1 - cl((g0 - .45) / .45)
            else: return
        x, y = int(p[0]) - 8, int(p[1]) - 252; blit(C, (0, 0, 0), s.psh * al, x + 10, y + 12); blit(C, s.pc[..., :3], s.pc[..., 3] / 255 * al, x, y)
    def clip(s, C, c, t):
        al = min(ss((t - c["a"]) / .25), 1 - ss((t - c["b"] + .25) / .25)); w = c["x1"]; f = c["file"]; still = f.lower().endswith((".jpg", ".jpeg", ".png", ".webp"))
        if still:
            if f not in s.clip_: im = Image.open(f).convert("RGB"); z = max(w / im.width, H / im.height) * 1.08; s.clip_[f] = np.asarray(im.resize((int(im.width * z) + 1, int(im.height * z) + 1), Image.LANCZOS))
            q = s.clip_[f]; u = (t - c["a"]) / (c["b"] - c["a"]); z = 1.07 - .06 * u; ww, hh = min(q.shape[1], w * z), min(q.shape[0], H * z); F = cv2.warpAffine(q, np.float32([[w / ww, 0, -(q.shape[1] - ww) / 2 * w / ww], [0, H / hh, -(q.shape[0] - hh) / 2 * H / hh]]), (w, H), flags=cv2.INTER_LINEAR)
        else:
            if f not in s.clip_: v = cv2.VideoCapture(f); s.clip_[f] = [v, v.get(cv2.CAP_PROP_FPS) or 30, -1, None, int(v.get(cv2.CAP_PROP_FRAME_COUNT))]
            v = s.clip_[f]; n = min(max(0, v[4] - 2), int((t - c["a"] + c["start"]) * v[1]))
            if n < v[2] or n > v[2] + 60: v[0].set(cv2.CAP_PROP_POS_FRAMES, n); v[2] = n - 1
            while v[2] < n:
                ok, q = v[0].read(); v[2] += 1
                if not ok: break
                v[3] = q
            q = v[3]; z = max(w / q.shape[1], H / q.shape[0]); q = cv2.resize(q, (int(q.shape[1] * z + .99), int(q.shape[0] * z + .99)), interpolation=cv2.INTER_AREA if z < 1 else cv2.INTER_CUBIC); x, y = (q.shape[1] - w) // 2, (q.shape[0] - H) // 2; F = cv2.cvtColor(q[y:y + H, x:x + w], cv2.COLOR_BGR2RGB)
        C[:, :w] = F if al >= 1 else cv2.addWeighted(C[:, :w], 1 - al, F, al, 0)
    def frame(s, i, f):
        """Frame f (counted from the start of plan entry i), as 1080 x 1920 x 3."""
        o = s.S[i]; t = f / FPS; C = s.slide(i, t); tr = ss(t / .3) if i else 1.; c = o.get("clip"); ci = c and c["a"] <= t < c["b"]
        if tr < 1:
            if i - 1 not in s.end_: s.end_ = {i - 1: s.slide(i - 1, s.S[i - 1]["dur"])}
            C = cv2.addWeighted(s.end_[i - 1], 1 - tr, C, tr, 0)
        bq = o.get("bigqr"); a = min(ss((t - bq[0]) / .35), 1 - ss((t - bq[1]) / .35)) if bq else 0
        if a < .5 and not ci: s.pen(C, o["marks"], t)
        if ci: s.clip(C, c, t)
        if a > 0:
            B = s.load(os.path.join("states", "bigqr.png")).copy()
            for m in o["qmarks"]:
                if m["a"] <= t: r, X, Y = draw.raster(m, cl((t - m["a"]) / (m["b"] - m["a"]))); blit(B, m["c"], r * .96, X, Y)
            if a > .9: s.pen(B, o["qmarks"], t, (-40, 30.))
            C = cv2.addWeighted(C, 1 - a, B, a, 0) if a < 1 else B
        if "bar" in o:
            x0, y0, x1, y1, b0, b1, col = o["bar"]
            if b0 <= t <= b1 + .3 and a == 0:
                al = min(cl((t - b0) / .3), 1 - cl((t - b1) / .3)); w = int((x1 - x0) * cl((t - b0) / (b1 - b0))); blit(C, (0, 0, 0) if lum(col) < 128 else (255, 255, 255), np.full((y1 - y0, x1 - x0), .16 * al, np.float32), x0, y0); w > 1 and blit(C, col, np.full((y1 - y0, w), al, np.float32), x0, y0)
        s.photo(C, i, t, a); s.caption(C, o, t); return C
    def photo(s, C, i, t, a):
        if s.fc is None: return
        p = s.S[i]["photo"]; q = s.S[i - 1]["photo"] if i else p; u = ss(t / .3) if i else 1; al = 1.
        if p and q: x, y = [q[z] * (1 - u) + p[z] * u for z in (0, 1)]
        elif p or q: x, y = p or q; al = u if p else 1 - u
        elif a: x, y = 180, 958
        else: return
        if a: x, y = x * (1 - a) + 180 * a, y * (1 - a) + 958 * a; al = max(al, a)
        x, y = int(x - PD / 2), int(y - PD / 2)
        if al > 0: blit(C, (0, 0, 0), s.fs * al, x - 20, y - 14); blit(C, s.fc[..., :3], s.fc[..., 3] / 255 * al, x, y)
    def caption(s, C, o, t):
        for c in o["ch"]:
            if c["a"] <= t < c["e"]:
                j = max([k for k, w in enumerate(c["w"]) if w[1] - .04 <= t] or [0]); p = draw.caption(tuple(w[0] for w in c["w"]), j, s.lk); blit(C, p[..., :3], p[..., 3] / 255, int(960 - p.shape[1] / 2), draw.CAP_Y); return
