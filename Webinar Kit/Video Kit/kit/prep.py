"""Plan + word times -> build/show.json: slide states, pencil paths, waits. Places everything by itself and refuses what would look wrong."""
from . import draw
from .common import *
from .draw import cv2
PHOTO, PHOTO_JOIN, PHOTO_QR, PD = (1790, 940), (1310, 940), (180, 958), 184
PANEL = [1440, 58, 1846, 1020]

class Report:
    def __init__(s): s.bad = []; s.warn = []; s.note = []
    def fail(s, m): s.bad.append(m)
def clamp(b): return [max(0, int(b[0])), max(0, int(b[1])), min(W, int(round(b[2]))), min(H, int(round(b[3])))]
def area(b): return max(0, b[2] - b[0]) * max(0, b[3] - b[1])
def grow(b, x, y=None): y = x if y is None else y; return [b[0] - x, b[1] - y, b[2] + x, b[3] + y]
def qr_image(path, crop="auto"):
    """The user's own QR: only the edges are cropped. Returns (picture, what it contains)."""
    import zxingcpp; im = Image.open(path).convert("RGB"); r = None
    for z in (1, 2, .5, .25):
        r = zxingcpp.read_barcodes(im.resize((int(im.width * z), int(im.height * z)), Image.LANCZOS) if z != 1 else im)
        r = [x for x in r if "QR" in str(x.format)]
        if r: break
    if not r: die(f"the QR in {os.path.basename(path)} cannot be read. Ask the user for a sharper photo or screenshot of it.")
    if isinstance(crop, list): im = im.crop(crop)
    elif crop == "auto":
        p = r[0].position; P = [(q.x / z, q.y / z) for q in (p.top_left, p.top_right, p.bottom_right, p.bottom_left)]; x0, y0, x1, y1 = min(q[0] for q in P), min(q[1] for q in P), max(q[0] for q in P), max(q[1] for q in P); m = .035 * (x1 - x0)
        im = im.crop((max(0, int(x0 - m)), max(0, int(y0 - m)), min(im.width, int(x1 + m)), min(im.height, int(y1 + m))))
    return im, r[0].text
def put_qr(C, im, b, white=True):
    """Puts the QR into box b (numpy picture), with a white border."""
    x0, y0, x1, y1 = b; n = min(x1 - x0, y1 - y0); C[y0:y1, x0:x1] = 255; q = int(n * .92); C[y0 + (y1 - y0 - q) // 2:, x0 + (x1 - x0 - q) // 2:][:q, :q] = np.asarray(im.resize((q, q), Image.LANCZOS if im.width > q else Image.NEAREST))

def make(p):
    from . import slides as S_; print("PREP"); R = Report(); tp = p.b("time.json")
    if not os.path.exists(tp): die("run the voice step first")
    T = load_json(tp); E = p.slides; D = S_.Deck(p.file(p.d["deck"]), p.b("cache", "x")[:-2]) if p.d.get("deck") else None; L = p.look
    if T["plan"] != sha([[e.get("say"), e.get("caption"), e.get("seconds")] for e in E]): die("the words in the plan changed after the voice step. Run: vk.py voice")
    qr = p.d.get("qr"); QIM = None
    if qr:
        QIM, text = qr_image(p.file(qr["image"]), qr.get("crop", "auto")); print("  the QR opens:", text); qr = dict(qr, text=text)
        if qr.get("sample"): R.warn.append("SAMPLE QR: this video is a test. Never publish it. Put the user's real QR and link in, and remove \"sample\".")
        elif re.search(r"example\.(com|org)|sample", text + qr.get("link", ""), re.I): R.fail("the QR or the link is a sample, but the plan does not say \"sample\": true")
        QIM.save(p.b("qr.png"))
    # 1. what is hidden when
    todo = []; X = []
    for i, e in enumerate(E):
        t = T["slides"][i]; x = dict(e=e, n=e.get("slide"), t=t, say=[w[0] for w in t["say"]], cap=[w[0] for w in t["words"]]); X.append(x); x["who"] = f'slide {x["n"]}' if x["n"] else f"title card {i + 1}"
        if e.get("title_card") or e.get("images"): continue
        if not D: die('the plan needs "deck" (the .pptx), or "images" for each slide')
        x["gone"] = tuple(sorted({q for w in e.get("remove", []) for q in D.pick(x["n"], w)})); x["move"] = [(tuple(D.pick(x["n"], m["what"])), m.get("dx", 0), m.get("dy", 0), m.get("scale", 1)) for m in e.get("move", [])]
        for ids, dx, dy, k in x["move"]:   # the shape list follows the move
            b0 = D.box(x["n"], ids)
            for s in D.shapes(x["n"]):
                if s["id"] in ids: b = s["box"]; s["box"] = [round(b0[0] + (b[0] - b0[0]) * k + dx), round(b0[1] + (b[1] - b0[1]) * k + dy), round(b0[0] + (b[2] - b0[0]) * k + dx), round(b0[1] + (b[3] - b0[1]) * k + dy)]
    def when(x, phrase, what, end=False):
        """Time (from the start of the slide) of a spoken phrase."""
        t0 = x["t"]["t0"]
        if phrase in ("start", None): return -1.
        for ws, tab in ((x["cap"], x["t"]["words"]), (x["say"], x["t"]["say"])):
            h = find_phrase(ws, phrase)
            if h:
                if tab is x["t"]["words"] and max(w[3] for w in tab[h[0]:h[1]]) < .3: R.warn.append(f'{x["who"]}: "{phrase}" was not heard clearly in the voice, its time is a guess ({tab[h[0]][1]:.1f} s). Look at it.')
                return (tab[h[1]][1] if end and h[1] < len(tab) else tab[h[0]][1]) - t0
        R.fail(f'{x["who"]}: trigger phrase "{phrase}" ({what}) is not in the spoken text. Copy it exactly from "caption" or "say".'); return None
    for x in X:
        e = x["e"]; x["steps"] = []
        for r in e.get("show", []):
            t = when(x, r.get("on"), "show"); W_ = r["what"] if isinstance(r["what"], list) and not (r["what"] and isinstance(r["what"][0], (int, float))) else [r["what"]]
            if t is None: continue
            x["steps"].append([t + r.get("delay", -.05 if t > 0 else 0), W_, r.get("image")])
        x["steps"].sort(key=lambda s: s[0])
        if "gone" in x:
            n = x["n"]; G = [set(q for w in s[1] for q in D.pick(n, w)) for s in x["steps"]]; hid = set().union(*G) if G else set(); by = {s["id"]: s for s in D.shapes(n)}; left = set(hid)
            x["states"] = [(-1., tuple(sorted(hid | set(x["gone"]))))]
            for s, g in zip(x["steps"], G):
                for q in list(g):   # a text never appears without its card
                    c = D.card_of(n, by[q]); c["id"] in left and g.add(c["id"])
                left -= g; x["states"].append((s[0], tuple(sorted(left | set(x["gone"])))))
            x["states"] = [s for k, s in enumerate(x["states"]) if k + 1 == len(x["states"]) or x["states"][k + 1][0] > -.5]
            for t, h in x["states"]:
                for c in D.shapes(n):
                    if c["kind"] == "card" and c["id"] not in h and area(c["box"]) > 20000:
                        ins = [q for q in D.inside(n, c) if by[q]["text"]]
                        if ins and all(q in h for q in ins) and not all(q in x["gone"] for q in ins): R.fail(f'{x["who"]}: the card "{by[ins[0]]["text"][:30]}" is on screen empty. Use "card: ..." in "show", so the card comes with its text.'); break
            todo += [(n, h, x["move"], False) for _, h in x["states"]] + [(n, x["gone"], x["move"], True)]
    if D: D.render(todo)
    # 2. pictures of every state, words, free space
    DARK[:] = [D.png(x["n"], x["gone"], x["move"]) for x in X if "gone" in x] if D else []
    show = []; join_on = False
    for i, x in enumerate(X):
        e, t, who = x["e"], x["t"], x["who"]; dur = t["t1"] - t["t0"]; o = dict(n=x["n"], t0=t["t0"], dur=dur, mood=e.get("mood", "normal"), words=[[w[0], round(w[1] - t["t0"], 3), round(w[2] - t["t0"], 3)] for w in t["words"]], marks=[], qmarks=[], waits=[[round(a - t["t0"], 3), round(b - t["t0"], 3), g] for a, b, g in t["waits"]]); show.append(o)
        if e.get("title_card"): o["states"] = [[-1., title_card(p, e)]]; o["photo"] = list(PHOTO_JOIN if join_on else PHOTO); o["title"] = True; continue
        if e.get("images"):
            F = np.asarray(Image.open(p.file(e["images"]["full"])).convert("RGB").resize((W, H))); C = np.asarray(Image.open(p.file(e["images"].get("blank") or e["images"]["full"])).convert("RGB").resize((W, H))).copy(); st = [[-1., C.copy()]]
            for s in x["steps"]:
                src = np.asarray(Image.open(p.file(s[2])).convert("RGB")) if s[2] else F
                for b in s[1]:
                    if isinstance(b, str): die(f'{who}: without a .pptx, "what" must be a box [x0,y0,x1,y1]')
                    a = clamp(b); C[a[1]:a[3], a[0]:a[2]] = src[a[1]:a[3], a[0]:a[2]]
                if s[0] < 0: st = []
                st.append([s[0], C.copy()])
            words = S_.ocr_words(F, p.b("cache", f"ocr-{fsha(p.file(e['images']['full']))}.json")); shp = []
        else:
            st = [[a, np.asarray(Image.open(D.png(x["n"], h, x["move"]))).copy()] for a, h in x["states"]]; F = np.asarray(Image.open(D.png(x["n"], x["gone"], x["move"]))).copy(); words = load_json(D.png(x["n"], x["gone"], x["move"], True)); shp = D.shapes(x["n"])
            if L["waiting_cards"]: waiting(D, x, st, e.get("chat"))
            for a in words:   # lines of a tight headline overlap: cut each word box half way to the next line
                for b in words:
                    if b is not a and min(a[3], b[3]) > max(a[1], b[1]) and a[2] < b[2] < a[4] < b[4]: m = (a[4] + b[2]) / 2; a[4] = m; b[2] = m
            words = [[w[0], *S_.ink_box(F, w[1:])] for w in words]
        gs = lambda q: [s["box"] for s in shp if s["id"] in q]
        # the user's QR in the slide's own Join panel
        j = e.get("join"); join_on = bool(j); o["qr_boxes"] = []; panel = None
        if j:
            if not qr: die(f'{who}: "join" needs "qr" in the plan')
            tj = when(x, j, "join") if isinstance(j, str) else -1.; tj = -1. if tj is None else tj
            if qr.get("place") and D:
                ids = D.pick(x["n"], qr["place"]); b = clamp(D.box(x["n"], ids)); ref = F.copy(); b = clamp(grow(b, 2)); put_qr(F, QIM, b)
                for s in st:
                    if np.abs(s[1][b[1]:b[3], b[0]:b[2]].astype(int) - ref[b[1]:b[3], b[0]:b[2]]).mean() < 4: put_qr(s[1], QIM, b); o["qr_boxes"].append([max(s[0], 0), *b]) if not o["qr_boxes"] else None
                pc = D.card_of(x["n"], next(s for s in shp if s["id"] == ids[0])); big = [s for s in shp if s["kind"] == "card" and s["box"][0] <= b[0] and s["box"][2] >= b[2] and s["box"][1] <= b[1] and s["box"][3] >= b[3]]; panel = max([pc] + big, key=lambda s: area(s["box"]))["box"]
                words = [w for w in words if not (w[1] >= b[0] and w[3] <= b[2] and w[2] >= b[1] and w[4] <= b[3])]
                if not o["qr_boxes"]: R.fail(f"{who}: the QR place is never visible on this slide. Check \"show\" and \"qr\": \"place\".")
            else:
                panel = PANEL; o["panel"] = max(tj, -1.); q = kit_panel(p, qr, QIM); o["qr_boxes"] = [[max(tj + .7, 0), *q]]
                inside = [w for w in words if w[3] > panel[0] - 10]
                if inside: R.fail(f'{who}: the Join panel would cover "{" ".join(w[0] for w in inside[:5])}". Move it left with "move", or use the slide\'s own panel ("qr": "place").')
        pen_qr = [q[1:] for q in o["qr_boxes"]]
        o["photo"] = None if e.get("hide_photo") or not p.d.get("presenter") else list(p.d.get("photo_spot_join" if j else "photo_spot", ((panel[0] - 120, 940) if panel else PHOTO)))
        pr = ("image", "blank") if e.get("images") else None
        # which words are on screen in which state
        vis = []
        for s in st: vis.append([np.abs(s[1][int(w[2]):int(w[4]) + 1, int(w[1]):int(w[3]) + 1].astype(int) - F[int(w[2]):int(w[4]) + 1, int(w[1]):int(w[3]) + 1]).mean() < 12 for w in words])
        ink = []
        for w in words: m, (a, b) = S_.ink_mask(F, grow(w[1:], 2)); ink.append((m, a, b))
        def span(a, b): k0 = max([k for k, s in enumerate(st) if s[0] <= a] or [0]); k1 = max([k for k, s in enumerate(st) if s[0] < b - .15] or [0]); return range(k0, max(k0, k1) + 1)
        def edges(a, b):
            m = np.zeros((H, W), np.uint8)
            for k in span(a, b): m |= cv2.Canny(cv2.GaussianBlur(cv2.cvtColor(st[k][1], cv2.COLOR_RGB2GRAY), (0, 0), 1.2), 20, 50)
            return m
        def hits(m, a, b, skip=()):
            """How many letter pixels a mark would cover, and of which word."""
            r, x0, y0 = draw.raster(m); tot = 0; worst = ""; top = 0
            for z, w in enumerate(words):
                if z in skip or not any(vis[k][z] for k in span(a, b)) or w[1] > x0 + r.shape[1] or w[3] < x0 or w[2] > y0 + r.shape[0] or w[4] < y0: continue
                q, qx, qy = ink[z]; X0, Y0, X1, Y1 = max(x0, qx), max(y0, qy), min(x0 + r.shape[1], qx + q.shape[1]), min(y0 + r.shape[0], qy + q.shape[0])
                if X1 > X0 and Y1 > Y0:
                    c = int((q[Y0 - qy:Y1 - qy, X0 - qx:X1 - qx] & (r[Y0 - y0:Y1 - y0, X0 - x0:X1 - x0] > .4)).sum()); tot += c
                    if c > top: top, worst = c, w[0]
            return tot, worst
        blocked = [grow([o["photo"][0] - PD / 2, o["photo"][1] - PD / 2, o["photo"][0] + PD / 2, o["photo"][1] + PD / 2], 14)] if o["photo"] else []
        blocked += [[0, 1012, W, H]] + ([grow(panel, 10)] if panel else []) + [grow(b, 30) for b in pen_qr] + [[b[0] + .04 * (b[2] - b[0]), b[1] + .04 * (b[3] - b[1]), b[2] - .04 * (b[2] - b[0]), b[3] - .04 * (b[3] - b[1])] for s in shp if s["kind"] == "picture" and s["id"] not in x.get("gone", ()) for b in [s["box"]]]
        taken = []
        def free(w, h, a, b, near, pad=24, extra=()):
            """Left-top corner of the nearest empty place for a w x h thing, or None."""
            m = cv2.dilate(edges(a, b), np.ones((pad * 2 + 1, pad * 2 + 1), np.uint8))
            if not shp: m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((31, 31), np.uint8))
            for q in blocked + taken + list(extra): q = clamp(q); m[q[1]:q[3], q[0]:q[2]] = 255
            I = cv2.integral((m > 0).astype(np.uint8)); ys, xs = np.arange(30, H - h - 30, 8), np.arange(40, W - w - 40, 8)
            if not len(ys) or not len(xs): return None
            Y, Z = np.meshgrid(ys, xs, indexing="ij"); s = I[Y + h, Z + w] - I[Y, Z + w] - I[Y + h, Z] + I[Y, Z]; d = np.hypot(np.maximum(0, np.maximum(near[0] - (Z + w), Z - near[2])), 1.4 * np.maximum(0, np.maximum(near[1] - (Y + h), Y - near[3]))) + .05 * np.abs(Y + h / 2 - (near[1] + near[3]) / 2) + 400 * (Y < 170); d = np.where((s == 0) & ((pad < 40) | (Y >= 170)), d, 1e9); k = int(d.argmin()); return (int(Z.flat[k]), int(Y.flat[k])) if d.flat[k] < 1e9 else None
        def colour(name, b, t):
            k = span(max(t, 0), max(t, 0) + .01)[-1]; q = clamp(b); g_ = clamp(grow(b, 9)); z_ = st[k][1]; bg = np.median(np.concatenate([v.reshape(-1, 3) for v in (z_[g_[1]:g_[1] + 5, g_[0]:g_[2]], z_[g_[3] - 5:g_[3], g_[0]:g_[2]], z_[g_[1]:g_[3], g_[0]:g_[0] + 5], z_[g_[1]:g_[3], g_[2] - 5:g_[2]])]), 0); auto = L["pencil"]["on_dark" if lum(bg) < 120 else "on_light"]; c = rgb(L["pencil"].get(name, name) if name and name != "auto" else auto)
            if np.abs(np.array(c) - bg).sum() < 150 or abs(lum(c) - lum(bg)) < 28: c = max((rgb(L["pencil"][z]) for z in ("on_dark", "on_light", "white")), key=lambda c: abs(lum(c) - lum(bg))); R.note.append(f"{who}: a pencil colour was hard to see here, the kit used a clearer one")
            return list(c)
        def target(at, what):
            """Boxes (one per line) of a phrase on the slide, or a given box."""
            if isinstance(at, (list, tuple)): return [list(at)] if len(at) == 4 else [[at[0], at[1], at[0], at[1]]]
            if at == "qr" and pen_qr: return [pen_qr[0]]
            k, _, v = at.partition(":")
            if k in ("card", "shape") and D: q = D.pick(x["n"], "text: " + v if k == "card" else at); return [D.card_of(x["n"], next(s for s in shp if s["id"] == q[0]))["box"] if k == "card" else D.box(x["n"], q)]
            b = S_.find_text(words, at)
            if not b: pw = S_.ocr_words(F, p.b("cache", f"ocr-{sha(x['who'], D.key if D else '', str(x.get('gone')), str(x.get('move')))}.json")); b = S_.find_text(pw, at)
            if not b: R.fail(f'{who}: pencil target "{at}" ({what}) is not on the slide. Use the exact words of the slide, or a box [x0,y0,x1,y1].')
            return b
        # 3. pencil
        last = -9; todo_m = []; order = []; later = []
        for m in e.get("pencil", []):   # handwriting also stays away from lines that are drawn later
            if m["do"] in ("underline", "circle", "box") and isinstance(m.get("at"), str) and m["at"] != "qr": later += [[b[0] - 24, b[1] - 10, b[2] + 24, b[3] + 52] for b in S_.find_text(words, m["at"]) or []]
        for m in e.get("pencil", []):
            q = when(x, m.get("on"), m["do"]); order.append((1e9 if q is None else max(q, .5) + m.get("delay", 0), m, q is not None))
        for a, m, ok in sorted(order, key=lambda z: z[0]):
            if not ok: continue
            k = m["do"]; at = m.get("at"); big = m.get("where") == "qr_screen"; end = when(x, m["until"], k) if m.get("until") else None; fin = end if end is not None else dur; wd = m.get("width", 8 if k != "tick" else 11)
            if k not in ("underline", "circle", "box", "tick", "cross", "strike", "write"): die(f'{who}: unknown pencil action "{k}"')
            if big and k != "write": die(f'{who}: on the big QR screen the pencil only writes')
            B = target(at, k) if at is not None else None
            if at is not None and not B: continue
            out = []
            if k == "underline":
                for b in B:
                    best = None
                    for amp in (5, 3, 1.5):
                        for dy in range(8, 26, 2):
                            c = dict(k="l", p=draw.underline(b[0], b[2], b[3] + dy, amp), w=wd); h = hits(c, a, fin)[0] + dy * .01 + (5 - amp) * .1
                            if best is None or h < best[0] - 1e-6: best = (h, c)
                        if best[0] < 1: break
                    out.append((best[1], .3 + (b[2] - b[0]) / 1100))
            elif k == "circle":
                b = [min(q[0] for q in B), min(q[1] for q in B), max(q[2] for q in B), max(q[3] for q in B)]; c = None
                for px, py in ((28, 18), (22, 14), (16, 10), (12, 8)):
                    c = dict(k="l", p=draw.ring(*b, px, py), w=wd)
                    if len(B) == 1 and hits(c, a, fin)[0] <= 25: break
                else:
                    R.note.append(f'{who}: no clear space to circle "{at}", so the kit underlines it'); k = "underline"; c = dict(k="l", p=draw.underline(B[-1][0], B[-1][2], B[-1][3] + 10, 3), w=wd)
                out.append((c, .75))
            elif k == "box": b = B[0]; g = m.get("pad", 14 if at == "qr" else 0 if isinstance(at, list) else 12); out.append((dict(k="l", p=draw.box(*grow(b, g)), w=wd), .9 if area(b) > 30000 else .5))
            elif k == "strike": out += [(dict(k="l", p=draw.strike(b[0] - 8, b[2] + 8, (b[1] + b[3]) / 2), w=wd, ok=1), .25 + (b[2] - b[0]) / 1400) for b in B]
            elif k in ("tick", "cross"):
                z = m.get("size", 1.); b = B[-1]; spot = None
                if isinstance(at, list) and len(at) == 2: spot = at
                else:
                    c = b
                    if D and isinstance(at, str) and not at.startswith("shape:"):
                        q = D.pick(x["n"], "text: " + at[5:]) if at.startswith("card:") else [s["id"] for s in shp if s["text"] and s["box"][0] - 5 <= b[0] and s["box"][1] - 9 <= b[1] and s["box"][2] + 5 >= b[2] and s["box"][3] + 9 >= b[3]]
                        if q: c = D.card_of(x["n"], next(s for s in shp if s["id"] == q[0]))["box"]
                    fm = cv2.integral((cv2.dilate(edges(a, fin), np.ones((7, 7), np.uint8)) > 0).astype(np.uint8)); cand = []
                    for z_ in (z, z * .8, z * .62):
                        rx, ry = 46 * z_ + 14, 42 * z_ + 10; w_, h_ = c[2] - c[0], c[3] - c[1]
                        cand += [(c[2] - rx - 8, y_, z_) for y_ in ((c[1] + c[3]) / 2, c[3] - ry - 8, c[1] + ry + 8) if w_ > 2 * rx and h_ > 2 * ry - 14] + [(b[2] + rx + 8, (b[1] + b[3]) / 2, z_), (c[2] + rx + 6, (b[1] + b[3]) / 2, z_), (b[0] - rx - 4, (b[1] + b[3]) / 2, z_)]
                    for cx, cy, z_ in cand:
                        q = clamp([cx - 38 * z_ - 6, cy - 42 * z_ - 4, cx + 50 * z_ + 4, cy + 34 * z_ + 4])
                        if q[0] < 20 or q[2] > W - 20 or any(min(q[2], r[2]) > max(q[0], r[0]) and min(q[3], r[3]) > max(q[1], r[1]) for r in taken + blocked[:1] + blocked[1:2] + [grow(r, 24) for r in pen_qr]): continue
                        if fm[q[3], q[2]] - fm[q[1], q[2]] - fm[q[3], q[0]] + fm[q[1], q[0]] == 0: spot = (cx, cy); z = z_; break
                    if k == "tick" and D and isinstance(at, str) and not at.startswith("shape:"):
                        f_ = [s for s in shp if s["kind"] != "background" and s["id"] not in x["gone"] and s["box"][0] >= c[0] - 6 and s["box"][1] >= c[1] - 6 and s["box"][2] <= c[2] + 6 and s["box"][3] <= c[3] + 6]
                        if any(re.fullmatch(r"[\u2713\u2714\u2705\u2611\u221a\s]+", s["text"]) or re.search(r"\b(tick|check ?mark|check)\b", s["name"], re.I) for s in f_): R.warn.append(f'{who}: the card of "{at}" already has its own tick, so a second tick looks wrong. Use "do": "underline" there instead.')
                        elif any(s["kind"] == "picture" and s["box"][2] - s["box"][0] < 130 and s["box"][3] - s["box"][1] < 130 for s in f_): R.warn.append(f'{who}: the card of "{at}" has a small picture of its own. If that picture is a tick, use "do": "underline" there instead of a second tick.')
                    if not spot: R.fail(f'{who}: no empty place for a {k} at "{at}". Underline it instead, or give a point "at": [x, y].'); continue
                P_ = [draw.tick(*spot, z)] if k == "tick" else draw.cross(*spot, z); out += [(dict(k="l", p=q, w=max(6, round(wd * min(1, z + .15)))), .3 if k == "tick" else .2) for q in P_]
            else:
                txt = m["text"]; spot = None
                sz = [m["size"]] if m.get("size") else [88, 76, 66, 58, 50, 44]
                for room, z in [(44, v) for v in sz if v >= 58] + [(24, v) for v in sz]:   # lots of air first, never less than 24 pixels
                    hm = draw.hand(txt, z)[0]; h_, w_ = hm.shape
                    if big: spot = qr_screen_spot(w_, h_, qr); 
                    elif isinstance(at, list) and len(at) == 2: spot = (int(at[0]), int(at[1] - h_ / 2))
                    else: spot = free(w_, h_, a, fin, B[0] if B else [W * .35, H * .5, W * .6, H * .6], pad=room, extra=later)
                    if spot: break
                if not spot: R.warn.append(f'{who}: the handwriting "{txt}" is LEFT OUT, no place has 24 empty pixels around it. Write fewer words, or underline something instead.'); continue
                out.append((dict(k="w", text=txt, size=z, x=spot[0], y=spot[1], bb=[spot[0], spot[1], spot[0] + w_, spot[1] + h_]), .3 + .065 * len(txt)))
            for c, d in out:
                if c["k"] == "w": c["m"], c["lo"], c["hi"] = draw.hand(c["text"], c["size"])
                r, x0, y0 = draw.raster(c); bb = [x0 + 16, y0 + 16, x0 + r.shape[1] - 16, y0 + r.shape[0] - 16] if c["k"] == "l" else c["bb"]; c["c"] = colour(m.get("color") or ("red" if k in ("strike", "cross") else "green" if k == "tick" and lum(st[-1][1][clamp(bb)[1]:clamp(bb)[3], clamp(bb)[0]:clamp(bb)[2]].reshape(-1, 3).mean(0)) > 150 else None), B[0] if B and k in ("underline", "circle", "strike") else bb, a) if not big else list(rgb(scan_colours(p)["accent"]))
                c["a"] = round(max(a, last + .12), 3); last = c["b"] = round(c["a"] + d, 3); c["end"] = round(end, 3) if end is not None else None; c["what"] = f'{k} {m.get("text") or at}'
                if c["a"] - a > 1.5: R.warn.append(f'{who}: "{c["what"]}" starts {c["a"] - a:.1f} s after its word, because the pencil is still busy. Use fewer actions here.')
                if c["b"] > (end if end is not None else dur) - .1: R.warn.append(f'{who}: "{c["what"]}" has no time to finish before it goes away.')
                if not big and k != "strike":
                    h, w = hits(c, c["a"], fin)
                    if h > (30 if k in ("underline", "circle") else 6): R.fail(f'{who}: "{c["what"]}" would cover the word "{w}". Choose another target, or use underline.')
                    for q in pen_qr:
                        if min(bb[2], q[2]) > max(bb[0], q[0]) and min(bb[3], q[3]) > max(bb[1], q[1]) and k != "box": R.fail(f'{who}: "{c["what"]}" touches the QR')
                    taken.append(grow(bb, 24)) if end is None else None
                (o["qmarks"] if big else o["marks"]).append({z: (v.round(1).tolist() if isinstance(v, np.ndarray) else v) for z, v in c.items() if z not in ("m", "lo", "hi", "bb")})
        # 4. big QR screen
        if e.get("big_qr"):
            g = e["big_qr"]; a = when(x, g["on"], "big_qr"); b = when(x, g["until"], "big_qr until") if g.get("until") else None
            if a is not None:
                w = next((w for w in o["waits"] if w[1] > a), None); b = b if b is not None else w[1] - .05 if w else a + 12; o["bigqr"] = [round(a - .1, 3), round(b, 3)]; o["qr_boxes"].append([a + .5, *big_screen(p, qr, QIM), b - .4])
                if not w or min(w[1], b + .1) - max(w[0], a) < 9.5: R.fail(f"{who}: the big QR screen needs a quiet wait of 10 seconds after \"scan\". Put [wait 10 seconds] in the text.")
        # 5. waits: bar in the chat box, or a small bubble
        c = e.get("chat"); G = []
        for a, b, g in o["waits"]:
            if o.get("bigqr") and o["bigqr"][0] - .5 < a < o["bigqr"][1]: continue
            if G and sum(1 for w in o["words"] if G[-1][1] - .05 < w[1] < a) <= 12 and a - G[-1][1] < 6 and g >= 4 and G[-1][2] >= 4: G[-1] = [G[-1][0], b, G[-1][2] + g]
            else: G.append([a, b, g])
        G = [q for q in G if q[2] >= 4]
        if G and not c: R.fail(f'{who}: a wait of {G[0][2]:.0f} seconds, but no "chat". Say where the chat box is: "chat": {{"at": "card: words in the chat box"}}, or "chat": {{"text": "YES"}} for a small bubble.')
        elif G:
            a, b, g = max(G, key=lambda q: q[2]) if not isinstance(c, dict) or not c.get("nth") else G[c["nth"] - 1]
            if c.get("at"):
                B = target(c["at"], "chat")
                if B:
                    b_ = B[0]
                    if D and isinstance(c["at"], str) and not c["at"].startswith(("card:", "shape:")): q = [s for s in shp if s["text"] and s["box"][0] - 5 <= b_[0] and s["box"][1] - 9 <= b_[1] and s["box"][2] + 5 >= b_[2] and s["box"][3] + 9 >= b_[3]]; b_ = D.card_of(x["n"], q[0])["box"] if q else b_
                    y = None
                    ln = [(min(v[0] for v in m["p"]), min(v[1] for v in m["p"]) - m["w"] / 2, max(v[0] for v in m["p"]), max(v[1] for v in m["p"]) + m["w"] / 2) for m in o["marks"] if m["k"] == "l" and m["a"] < b and (m["end"] is None or m["end"] > a)]
                    for dy, gap in ((16, 12), (14, 9), (12, 6), (10, 5), (9, 3)):   # low in the box, clearly away from the text and from pencil lines
                        bar = [b_[0] + 34, b_[3] - dy, b_[2] - 34, b_[3] - dy + 8]
                        if not any(w[1] < bar[2] and w[3] > bar[0] and w[2] < bar[3] + gap and w[4] > bar[1] - gap for w in words) and not any(v[0] < bar[2] and v[2] > bar[0] and v[1] < bar[3] and v[3] > bar[1] - min(gap, 5) for v in ln): y = bar; break
                    if b_[2] - b_[0] < 260 or b_[3] - b_[1] < 60: R.fail(f"{who}: the chat box found for \"{c['at']}\" is only {b_[2] - b_[0]:.0f} x {b_[3] - b_[1]:.0f} pixels, too small for the wait bar. Name the box with its words: \"card: words in the chat box\".")
                    if not y: R.fail(f"{who}: no room for the wait bar at the bottom of the chat box. Take away the pencil line under the words in the chat box, or make the box a little taller."); y = bar
                    k = span(a, b)[-1]; q = clamp(y); o["bar"] = [*q, round(a, 3), round(b, 3), list(rgb(L["wait_bar"])) if lum(st[k][1][q[1]:q[3], q[0]:q[2]]) > 110 else [255, 255, 255]]
                    taken.append(b_)
            else:
                txt = "Type in chat: " + c["text"]; w_ = int(text_width(txt, "label", 40)) + 90; s = free(w_, 104, a - 2, b + 1, [W * .3, 760, W * .6, 940])
                if s: o["bubble"] = [s[0], s[1], w_, 104, round(a - 2, 3), round(b + 1, 3), txt]; o["bar"] = [s[0] + 42, s[1] + 82, s[0] + w_ - 42, s[1] + 89, round(a, 3), round(b, 3), list(rgb(L["wait_bar"]))]
                else: R.fail(f"{who}: no empty place for the chat bubble. Add a chat box on the slide.")
        # 6. clip
        if e.get("clip"):
            g = e["clip"]; a = when(x, g["on"], "clip"); sec = g.get("seconds", 4)
            if a is not None:
                o["clip"] = dict(file=p.file(g["file"]), a=round(a, 3), b=round(a + sec, 3), start=g.get("from", 0), x1=panel[0] - 14 if panel else W)
                if not 2.5 <= sec <= 7.5: R.warn.append(f"{who}: a clip should be 3 to 7 seconds, this is {sec}")
                if a + sec > dur - .3: R.fail(f"{who}: the clip runs over the end of the slide")
                if any(a < w[1] and a + sec > w[0] and w[2] >= 4 for w in o["waits"]): R.fail(f"{who}: the clip covers a chat wait")
        # 7. photo and caption space, movement
        em = edges(-1, dur); wordink = lambda b: [w[0] for w in words if w[1] < b[2] and w[3] > b[0] and w[2] < b[3] and w[4] > b[1]]
        if o["photo"]:
            m = np.zeros((H, W), np.uint8); cv2.circle(m, tuple(int(v) for v in o["photo"]), PD // 2 + 2, 255, -1); s = (cv2.dilate(em, np.ones((3, 3), np.uint8))[m > 0] > 0).mean(); cx, cy = o["photo"]; near = [w[0] for w in words if np.hypot(max(w[1] - cx, 0, cx - w[3]), max(w[2] - cy, 0, cy - w[4])) < PD / 2 + 2]; near += [s_["text"][:30] or s_["name"] for s_ in shp if s_["kind"] == "card" and s_["id"] not in x["gone"] and area(s_["box"]) < .5 * W * H and np.hypot(max(s_["box"][0] - cx, 0, cx - s_["box"][2]), max(s_["box"][1] - cy, 0, cy - s_["box"][3])) < PD / 2]
            if near or s > .05: R.fail(f'{who}: the round photo at {o["photo"]} covers {repr(near[0]) if near else "part of the slide"}. Move that part with "move", set "hide_photo": true if the big photo is there, or give a "photo_spot".')
        ow = [[w[0], w[1], w[2]] for w in o["words"]]; cw = 0
        for c_ in draw.chunks(ow): cw = max(cw, draw.caption(tuple(w[0] for w in c_["w"]), 0, tuple(L["caption"].items())).shape[1])
        if cw:
            q = [960 - cw / 2, draw.CAP_Y, 960 + cw / 2, draw.CAP_Y + draw.CAP_H]; h = wordink(q)
            if h: R.fail(f'{who}: captions cover "{" ".join(h[:4])}". Keep the lowest 50 pixels of the slide free (use "move").')
            elif (em[int(q[1]):int(q[3]), int(q[0]):int(q[2])] > 0).mean() > .012: R.warn.append(f"{who}: the caption line touches a shape at the bottom of the slide. Look at it.")
        ev = sorted([0.] + [s[0] for s in st if s[0] > 0] + [v for m in o["marks"] for v in (m["a"], m["b"])] + [v for w in o["waits"] for v in w[:2] if w[2] >= 2] + ([o["clip"]["a"], o["clip"]["b"]] if o.get("clip") else []) + o.get("bigqr", []) + [dur]); gp = max(zip(np.diff(ev), ev)) if len(ev) > 1 else (0, 0)
        if gp[0] > 12 and not any(w[0] - .1 <= gp[1] <= w[1] for w in o["waits"]): R.warn.append(f"{who}: nothing moves for {gp[0]:.0f} seconds after second {gp[1]:.0f} of the slide. Add a pencil action or a reveal.")
        nm = len(e.get("pencil", []))
        if not 1 <= nm <= (9 if e.get("images") else 5): R.warn.append(f"{who}: {nm} pencil actions. Plan 1 to 4.")
        if re.search(r"\bsample\b", " ".join(w[0] for w in words), re.I) and qr and not qr.get("sample"): R.fail(f"{who}: the slide still says SAMPLE. Remove it with \"remove\".")
        if i == 0:
            a0 = cv2.Canny(cv2.cvtColor(st[0][1], cv2.COLOR_RGB2GRAY), 30, 90).sum() / max(1, cv2.Canny(cv2.cvtColor(F, cv2.COLOR_RGB2GRAY), 30, 90).sum())
            if a0 < .3: R.fail(f"{who}: the first frame is nearly empty ({a0:.0%} of the slide). Keep the headline, the main picture and the bottom line visible from the start.")
        o["states"] = []
        for k, s in enumerate(st): f = p.b("states", f"{i:03d}-{k}-{hashlib.sha1(s[1].tobytes()).hexdigest()[:10]}.png"); (os.path.exists(f) or Image.fromarray(s[1]).save(f, compress_level=1)); o["states"].append([round(s[0], 3), os.path.relpath(f, p.build)])
    onx = [bool(x["e"].get("join")) for x in X if not x["e"].get("title_card")]
    if True in onx and not all(onx[onx.index(True):]): R.fail('after the first "join" slide, every later slide needs "join": true, until the end')
    save_json(p.b("show.json"), dict(total=T["total"], slides=show, look=L, qr={k: v for k, v in (qr or {}).items() if k != "image"}, presenter=p.d.get("presenter") and p.file(p.d["presenter"]), face_zoom=p.d.get("photo_zoom")))
    open(p.b("prep-report.txt"), "w", encoding="utf-8").write("\n".join(["FAIL " + m for m in R.bad] + ["LOOK " + m for m in R.warn] + ["note " + m for m in R.note]) + "\n")
    for m in R.bad: print("  FAIL", m)
    for m in R.warn: print("  LOOK", m)
    for m in R.note: print("  note", m)
    print(f"  {len(show)} slides, {sum(len(o['marks']) for o in show)} pencil marks.", "FIX the FAIL lines in the plan, then run prep again." if R.bad else "PREP OK"); return not R.bad

# ---------- drawn screens
def canvas(w, h, c): im = Image.new("RGB", (w * 2, h * 2), rgb(c)); return im, ImageDraw.Draw(im)
def title_card(p, e):
    im, d = canvas(W, H, p.look["panel"]["background"]); z = fit_size(e["title_card"], "caption", 152, 3400); draw_text(d, W, H - 40, e["title_card"], "caption", z, rgb(p.look["panel"]["accent"]), "m")
    if e.get("sub"): draw_text(d, W, H + 110, e["sub"], "label", fit_size(e["sub"], "label", 68, 3400), rgb(p.look["panel"]["text"]), "m")
    f = p.b("states", "title-" + sha(e["title_card"], e.get("sub", ""), p.look) + ".png"); im.resize((W, H), Image.LANCZOS).save(f); return os.path.relpath(f, p.build)
def mix(a, b, t): return tuple(int(x * (1 - t) + y * t) for x, y in zip(rgb(a), rgb(b)))
def big_screen(p, qr, qim):
    """The scan screen: amount, link and a QR of more than 500 pixels. Returns the QR box."""
    L = scan_colours(p); im, d = scan_canvas(L); n = 720; x0, y0 = W - n - 150, (H - n) // 2 - 40; z = 2; soft = mix(L["text"], L["background"], .2); d.rounded_rectangle([(x0 - 18) * z, (y0 - 18) * z, (x0 + n + 18) * z, (y0 + n + 18) * z], 64, fill=(255, 255, 255)); wd = 2 * (x0 - 210)
    draw_text(d, 220, 410, qr.get("heading", "Scan now"), "caption", fit_size(qr.get("heading", "Scan now"), "caption", 196, wd), rgb(L["text"])); draw_text(d, 220, 810, qr["amount"], "caption", fit_size(qr["amount"], "caption", 360, wd), rgb(L["accent"]))
    y = 940
    for t, s, c in ((qr.get("after", ""), 78, rgb(L["text"])), (qr.get("note", ""), 66, soft)):
        for q in wrap(t, "label", s, wd)[:2] if t else []: draw_text(d, 220, y, q, "label", s, c); y += int(s * 1.3)
    if qr.get("link"):
        draw_text(d, 220, 1380, qr.get("link_label", "Or open this link on your phone:"), "label", 68, soft); s = fit_size(qr["link"], "caption", 136, wd - 100); w = text_width(qr["link"], "caption", s) + 100; d.rounded_rectangle([220, 1430, 220 + w, 1650], 44, fill=rgb(L["accent"])); draw_text(d, 270, 1540 + s * .35, qr["link"], "caption", s, (15, 31, 26) if lum(rgb(L["accent"])) > 110 else (255, 255, 255))
    if qr.get("sample"): draw_text(d, (x0 + n / 2) * 2, (y0 + n + 74) * 2, "SAMPLE QR. No payment will happen.", "label", 62, rgb(L["accent"]), "m")
    A = np.asarray(im.resize((W, H), Image.LANCZOS)).copy(); put_qr(A, qim, [x0, y0, x0 + n, y0 + n]); Image.fromarray(A).save(p.b("states", "bigqr.png")); return [x0, y0, x0 + n, y0 + n]
DARK = []
def scan_colours(p):
    """The scan screen is always dark: the plan's own colour, or the darkest slide background of this deck. Text is white, the accent is the pencil colour for dark slides."""
    c = p.look["qr_screen"]
    if c == "auto":
        edge = lambda a: np.concatenate([v.reshape(-1, 3) for v in (a[:4], a[-4:], a[:, :5], a[:, -5:])]); C = [tuple(int(v) for v in np.median(edge(np.asarray(Image.open(f).convert("RGB").resize((192, 108)))), 0)) for f in DARK]; C = [v for v in C if lum(v) < 60]; c = "#%02X%02X%02X" % min(C, key=lum) if C else p.look["caption"]["pill"]
    c = rgb(c); k = min(1., 62 / max(1, lum(c))); a = p.look["pencil"]["on_dark"]; return dict(background="#%02X%02X%02X" % tuple(int(v * k) for v in c), text="#FFFFFF", accent=a if lum(rgb(a)) > 110 else "#FFCD3C")
def scan_canvas(L):
    """Dark screen with a soft light behind the QR and a faint one in the lower left corner."""
    Y, X = np.mgrid[0:H, 0:W].astype(np.float32); b = np.array(rgb(L["background"]), np.float32); a = np.array(rgb(L["accent"]), np.float32); g = lambda cx, cy, r: np.exp(-(((X - cx) / r) ** 2 + ((Y - cy) / r) ** 2))[..., None]
    C = b + b * 1.1 * g(1410, 480, 640); C = C + (a - C) * .07 * g(1410, 480, 540) + (a - C) * .06 * g(0, H, 520); C += np.random.default_rng(1).normal(0, .8, C.shape[:2])[..., None]
    im = Image.fromarray(np.clip(C, 0, 255).astype(np.uint8)).resize((W * 2, H * 2), Image.BILINEAR); return im, ImageDraw.Draw(im)
def waiting(D, x, st, chat):
    """A card that waits for its word shows as a faint empty outline, so the slide does not look unfinished."""
    n = x["n"]; S_ = D.shapes(n); c = [s for s in S_ if s["kind"] == "card" and s["id"] not in x["gone"] and min(s["box"][2] - s["box"][0], s["box"][3] - s["box"][1]) > 80 and area(s["box"]) > 20000]
    at = chat.get("at") if isinstance(chat, dict) else None; skip = D.card_of(n, next(s for s in S_ if s["id"] == D.pick(n, "text: " + at[5:])[0]))["id"] if isinstance(at, str) and at.startswith("card:") else None
    for (t, hid), q in zip(x["states"], st):
        for s in c:
            b = s["box"]
            if s["id"] not in hid or s["id"] == skip or any(o is not s and o["id"] in hid and o["box"][0] <= b[0] and o["box"][1] <= b[1] and o["box"][2] >= b[2] and o["box"][3] >= b[3] for o in c): continue
            m = Image.new("L", ((b[2] - b[0]) * 2, (b[3] - b[1]) * 2), 0); ImageDraw.Draw(m).rounded_rectangle([1, 1, m.width - 2, m.height - 2], 2 * D.radius(n, s["id"]), outline=255, width=5); m = np.asarray(m.resize((m.width // 2, m.height // 2), Image.LANCZOS)).astype(np.float32) / 255
            z = clamp(b); light = lum(np.median(q[1][z[1]:z[3], z[0]:z[2]].reshape(-1, 3), 0)) > 120; draw.blit(q[1], (0, 0, 0) if light else (255, 255, 255), m * (.12 if light else .16), b[0], b[1])
def qr_screen_spot(w, h, qr): return (300, 950 - h // 2) if w <= 452 and h < 130 else None   # short enough that the pencil never reaches the QR
def kit_panel(p, qr, qim):
    """The Join panel for decks that do not have their own. Returns the QR box."""
    L = p.look["panel"]; x0, y0, x1, y1 = PANEL; w, h = x1 - x0, y1 - y0; im, d = canvas(w, h, L["background"]); soft = mix(L["text"], L["background"], .12); y = 96
    for q in wrap(qr.get("name", ""), "label", 52, 2 * w - 80)[:2]: draw_text(d, w, y, q, "label", 52, rgb(L["accent"]), "m"); y += 62
    y += 66; draw_text(d, w, y, qr["amount"], "caption", fit_size(qr["amount"], "caption", 132, 2 * w - 80), rgb(L["text"]), "m"); y += 62; draw_text(d, w, y, qr.get("amount_note", "pay now"), "label", fit_size(qr.get("amount_note", "pay now"), "label", 44, 2 * w - 80), soft, "m"); y += 40
    n = 330; qx, qy = (w - n) // 2, y // 2 + 6; d.rounded_rectangle([(qx - 8) * 2, (qy - 8) * 2, (qx + n + 8) * 2, (qy + n + 8) * 2], 28, fill=(255, 255, 255)); y = (qy + n + 8) * 2 + 54
    if qr.get("sample"): draw_text(d, w, y, "SAMPLE, test only", "label", 40, rgb(L["accent"]), "m"); y += 34
    if qr.get("link"): s = fit_size(qr["link"], "label", 60, 2 * w - 130); d.rounded_rectangle([36, y, 2 * w - 36, y + 112], 24, fill=rgb(L["accent"])); draw_text(d, w, y + 56 + s * .35, qr["link"], "label", s, (15, 31, 26) if lum(rgb(L["accent"])) > 110 else (255, 255, 255), "m"); y += 180
    for t, c in ((qr.get("after", ""), rgb(L["text"])), (qr.get("deadline", ""), rgb(L["accent"]))):
        for q in wrap(t, "label", 46, 2 * w - 80)[:3] if t else []: draw_text(d, w, y, q, "label", 46, c, "m"); y += 58
        y += 22
    A = np.asarray(im.resize((w, h), Image.LANCZOS)).copy(); put_qr(A, qim, [qx, qy, qx + n, qy + n]); m = Image.new("L", (w * 3, h * 3), 0); ImageDraw.Draw(m).rounded_rectangle([0, 0, w * 3 - 1, h * 3 - 1], 54, fill=255); o = Image.fromarray(A).convert("RGBA"); o.putalpha(m.resize((w, h), Image.LANCZOS)); o.save(p.b("states", "panel.png")); return [x0 + qx, y0 + qy, x0 + qx + n, y0 + qy + n]
