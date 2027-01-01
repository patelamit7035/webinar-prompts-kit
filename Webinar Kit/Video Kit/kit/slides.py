"""PowerPoint slide -> 1920x1080 picture, exact pixel box of every shape and every word, and versions with parts hidden."""
import glob, html, signal, time
from concurrent.futures import ThreadPoolExecutor
import cv2
from .common import *
CHROME = ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", "/Applications/Chromium.app/Contents/MacOS/Chromium", "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge", "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser"]
def chrome(): return next((p for p in CHROME + [shutil.which(x) or "" for x in ("google-chrome", "chromium", "chrome")] if p and os.path.exists(p)), None)
def office(): return shutil.which("soffice") or shutil.which("libreoffice") or next((p for p in ("/Applications/LibreOffice.app/Contents/MacOS/soffice", "C:/Program Files/LibreOffice/program/soffice.exe") if os.path.exists(p)), None)
def way():
    w = os.environ.get("VK_SLIDES")
    if w: return w
    if office(): return "libreoffice"
    if sys.platform == "darwin" and chrome(): return "quicklook"
    die("to turn slides into pictures, install LibreOffice (any system), or Google Chrome on a Mac.")
NT = lambda s: re.sub(r"[^\w]", "", s.lower().replace("₹", ""))

class Deck:
    def __init__(s, path, cache):
        from pptx import Presentation
        s.path = path; s.cache = cache; os.makedirs(cache, exist_ok=True); s.key = fsha(path); s.P = Presentation(path); s.n = len(s.P.slides); s.f = s.P.slide_width / W; s.how = way(); s._sh = {}; s._w = {}; s._ocr = None
        if abs(s.P.slide_width / s.P.slide_height - 16 / 9) > .01: die("the slides are not 16:9. Change the slide size in the PowerPoint first.")
    # ----- shapes
    def shapes(s, n):
        """List of shapes, back to front: id like s5 (slide), l2 (slide layout), m1 (slide master); box in pixels."""
        if n in s._sh: return s._sh[n]
        if not 1 <= n <= s.n: die(f"slide {n} does not exist, the deck has {s.n}")
        sl = s.P.slides[n - 1]; o = []
        for c, src in (("m", sl.slide_layout.slide_master), ("l", sl.slide_layout), ("s", sl)):
            for i, x in enumerate(src.shapes):
                if (c != "s" and x.is_placeholder) or x.width is None: continue
                T = []; s._texts(x, T); b = [round(v / s.f) for v in (x.left, x.top, x.left + x.width, x.top + x.height)]
                big = (b[2] - b[0]) * (b[3] - b[1]) > .6 * W * H; kind = "picture" if "PICTURE" in str(x.shape_type) else "text" if T and not s._filled(x) else "card" if s._filled(x) or not T else "text"
                o.append(dict(id=f"{c}{i}", name=x.name, kind="background" if big and not T else kind, box=b, text=" / ".join(T)))
        s._sh[n] = o; return o
    def _texts(s, x, T):
        if x.shape_type == 6: [s._texts(y, T) for y in x.shapes]
        elif getattr(x, "has_table", False) and x.has_table: T += [c.text_frame.text.strip() for r in x.table.rows for c in r.cells if c.text_frame.text.strip()]
        elif x.has_text_frame and x.text_frame.text.strip(): T.append(" ".join(x.text_frame.text.split()))
    def _filled(s, x):
        try: return x.fill.type is not None and x.fill.type != 5
        except Exception: return False
    def radius(s, n, i):
        """Corner radius of a rounded box in pixels."""
        sl = s.P.slides[n - 1]; x = list({"s": sl, "l": sl.slide_layout, "m": sl.slide_layout.slide_master}[i[0]].shapes)[int(i[1:])]
        try: return x.adjustments[0] * min(x.width, x.height) / s.f if "ROUND" in str(x.auto_shape_type) else 2
        except Exception: return 2
    def notes(s, n): x = s.P.slides[n - 1]; return x.notes_slide.notes_text_frame.text if x.has_notes_slide and x.notes_slide.notes_text_frame else ""
    def pick(s, n, what):
        """'THE COST' = that text; 'card: THE COST' = the card with everything in it; 'shape: s13' or 'shape: Locked box' = one shape. Returns ids."""
        S_ = s.shapes(n); k, _, v = what.partition(":"); k = k.strip().lower(); v = v.strip()
        if k == "shape":
            r = [x["id"] for x in S_ if x["id"] == v] or [x["id"] for x in S_ if x["name"].lower() == v.lower()] or [x["id"] for x in S_ if v.lower() in x["name"].lower()]
            if not r: die(f'slide {n}: no shape "{v}". See build/look/slide-{n:03d}.txt')
            return r
        t = NT(v if k in ("card", "text") else what); hit = [x for x in S_ if t and t in NT(x["text"])]
        if not hit: die(f'slide {n}: the text "{what}" is not on the slide. See build/look/slide-{n:03d}.txt')
        x = min(hit, key=lambda x: len(x["text"]))
        if k != "card": return [x["id"]]
        c = s.card_of(n, x); return s.inside(n, c)
    def card_of(s, n, x):
        a = lambda b: (b[2] - b[0]) * (b[3] - b[1]); cx, cy = (x["box"][0] + x["box"][2]) / 2, (x["box"][1] + x["box"][3]) / 2
        C = [y for y in s.shapes(n) if y["kind"] == "card" and not (y["text"] and y is not x) and y["box"][0] - 4 <= cx <= y["box"][2] + 4 and y["box"][1] - 4 <= cy <= y["box"][3] + 4 and a(y["box"]) >= .5 * a(x["box"])]
        return min(C, key=lambda y: a(y["box"])) if C else x
    def inside(s, n, c):
        o = []; X0, Y0, X1, Y1 = c["box"]; A = (X1 - X0) * (Y1 - Y0); before = True
        for y in s.shapes(n):
            if y is c: before = False; o.append(y["id"]); continue
            if y["kind"] == "background": continue
            x0, y0, x1, y1 = y["box"]; a = max(1, (x1 - x0) * (y1 - y0)); ov = max(0, min(x1, X1) - max(x0, X0)) * max(0, min(y1, Y1) - max(y0, Y0))
            if ov > .5 * a and a <= A * 1.05 and (not before or a < A) or (ov > 0 and a < .12 * A and not y["text"]): o.append(y["id"])
        return o
    def box(s, n, ids):
        B = [x["box"] for x in s.shapes(n) if x["id"] in ids]; return [max(0, min(b[0] for b in B)), max(0, min(b[1] for b in B)), min(W, max(b[2] for b in B)), min(H, max(b[3] for b in B))]
    # ----- pictures
    def png(s, n, gone=(), move=(), words=False): return os.path.join(s.cache, f"{n:03d}-{sha(s.key, s.how, "v3", sorted(gone), list(move))}." + ("json" if words else "png"))
    def _one(s, n, gone, move, out):
        from pptx import Presentation
        p = Presentation(s.path); L = p.slides._sldIdLst; sl = p.slides[n - 1]
        for i, e in enumerate(list(L), 1):
            if i != n: p.part.drop_rel(e.rId); L.remove(e)
        for x in p.part._element.xpath('.//*[local-name()="sectionLst"]'): x.getparent().remove(x)
        for r, v in list(sl.part.rels.items()):
            if v.reltype.endswith("/notesSlide"): sl.part.drop_rel(r)
        src = {"s": sl, "l": sl.slide_layout, "m": sl.slide_layout.slide_master}; by = {f"{c}{i}": x for c, q in src.items() for i, x in enumerate(q.shapes)}
        for ids, dx, dy, k in move:
            X = [by[i] for i in ids]; ox, oy = min(x.left for x in X), min(x.top for x in X)
            for x in X:
                x.left, x.top = int(ox + (x.left - ox) * k + dx * s.f), int(oy + (x.top - oy) * k + dy * s.f); x.width, x.height = int(x.width * k), int(x.height * k)
                if k != 1 and x.has_text_frame:
                    for q in x.text_frame.paragraphs:
                        for r in q.runs:
                            if r.font.size: r.font.size = int(r.font.size * k)
        for i in gone: e = by[i]._element; e.getparent().remove(e)
        p.save(out)
    def render(s, jobs, say=True):
        """jobs: list of (slide, hidden ids, moves, want words). Makes only what is not made yet."""
        J = [j for j in dict.fromkeys((n, tuple(sorted(g)), tuple(tuple((tuple(a), b, c, d)) for a, b, c, d in m), w) for n, g, m, w in jobs) if not os.path.exists(s.png(j[0], j[1], j[2])) or (j[3] and not os.path.exists(s.png(j[0], j[1], j[2], True)))]
        if not J: return
        t = time.time(); say and print(f"  making {len(J)} slide pictures with {s.how} ...", flush=True)
        with tempfile.TemporaryDirectory(prefix="vk-") as T:
            if s.how == "libreoffice": s._lo(J, T)
            else:
                with ThreadPoolExecutor(5) as E: list(E.map(lambda a: s._ql(a[1], os.path.join(T, str(a[0]))), enumerate(J)))
        say and print(f"  done in {time.time() - t:.0f} s", flush=True)
    def _lo(s, J, T):
        import pymupdf; F = []
        for i, (n, g, m, w) in enumerate(J): F.append(os.path.join(T, f"j{i}.pptx")); s._one(n, g, m, F[-1])
        for a in range(0, len(F), 20): run([office(), f"-env:UserInstallation=file://{'/' if os.name == 'nt' else ''}{T.replace(os.sep, '/')}/prof", "--headless", "--convert-to", "pdf", "--outdir", T] + F[a:a + 20], timeout=900)
        for i, (n, g, m, w) in enumerate(J):
            f = F[i][:-4] + "pdf"
            if not os.path.exists(f): die(f"LibreOffice could not convert slide {n}")
            pg = pymupdf.open(f)[0]; k = W / pg.rect.width; pg.get_pixmap(matrix=pymupdf.Matrix(k, H / pg.rect.height)).save(s.png(n, g, m))
            if w: save_json(s.png(n, g, m, True), [[x[4], *[round(v * k, 1) for v in x[:4]]] for x in pg.get_text("words")])
    JS = """<script>addEventListener('load',()=>{let R=document.querySelector('div.slide').getBoundingClientRect(),o=[],w=document.createTreeWalker(document.querySelector('div.slide'),4),n;while(n=w.nextNode()){let t=n.data,m,r=/[^\\s\\u00a0]+/g;if(n.parentNode.tagName=='SCRIPT'||n.parentNode.tagName=='STYLE')continue;while(m=r.exec(t)){let q=document.createRange();q.setStart(n,m.index);q.setEnd(n,m.index+m[0].length);for(let b of q.getClientRects())if(b.width>0)o.push([m[0],b.left-R.left,b.top-R.top,b.right-R.left,b.bottom-R.top])}}let p=document.createElement('pre');p.id='vkw';p.textContent=JSON.stringify(o);document.body.appendChild(p)})</script>"""
    def _round(s, path):
        """Quick Look stretches the corners of a rounded box that is taller than wide. Draws such a plain box again with even corners."""
        import pymupdf; A = pymupdf.open(path); pg = A[0]; g = pg.get_drawings(); q = g[0] if len(g) == 1 else None; c = [i for i in q["items"] if i[0] == "c"] if q else []; pg._keep = A
        if len(c) != 4 or not q.get("fill") or pg.get_images(): return pg
        rx, ry = abs(c[0][4].x - c[0][1].x), abs(c[0][4].y - c[0][1].y); r = q["rect"]
        if min(rx, ry) < .5 or max(rx, ry) < 1.2 * min(rx, ry) or max(rx, ry) > .48 * r.height: return pg
        z = pg.get_pixmap(matrix=pymupdf.Matrix(4, 4), alpha=True); a = np.frombuffer(z.samples, np.uint8).reshape(z.height, z.width, z.n)[int((r.y0 + r.y1) * 2), max(0, int(r.x0 * 4) - 3):int(r.x0 * 4) + 5].astype(int); a = a[a[:, 3] > 200]   # is the outline really visible?
        line = q.get("color") and len(a) and np.abs(a[:, :3] - np.array(q["color"]) * 255).max(-1).min() < 40; fo = q.get("fill_opacity"); P = pymupdf.open(); n = P.new_page(width=pg.rect.width, height=pg.rect.height); n._keep = P
        n.draw_rect(r, color=q["color"] if line else None, fill=q["fill"], width=q.get("width") or 1, radius=min(.5, (rx * ry) ** .5 / min(r.width, r.height)), fill_opacity=1 if fo is None else fo); return n
    def _edges(s, a):
        """The slide can end one or two pixels before the picture does: repeat its last column and row."""
        out = np.abs(a.astype(int) - (255, 0, 254)).max(-1) < 90; w = W - int((out[:, -12:].mean(0) > .5).sum()); h = H - int((out[-12:].mean(1) > .5).sum())
        if w < W: a[:, w - 1:] = a[:, w - 2:w - 1]
        if h < H: a[h - 1:] = a[h - 2:h - 1]
        for v in (a, a[::-1], a.transpose(1, 0, 2), a.transpose(1, 0, 2)[::-1]):   # a background picture that is a few pixels short: one plain strip at the edge
            for k in (4, 3, 2, 1):
                if v[:k].reshape(-1, 3).std(0).max() < 2 and (np.abs(v[k - 1].astype(int) - v[k + 1]).max(-1) > 25).mean() > .9: v[:k + 1] = v[k + 1:k + 2]; break
        return a
    def _ql(s, job, T):
        import pymupdf; n, g, m, w = job; os.makedirs(T); f = os.path.join(T, "p.pptx"); s._one(n, g, m, f); d = os.path.join(T, "p.pptx.qlpreview"); ok = False
        for attempt in range(3):   # Quick Look finishes its files but does not stop by itself, so wait until they stop changing
            q = subprocess.Popen(["qlmanage", "-p", "-o", T, f], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); last = None; same = 0
            for _ in range(80):
                time.sleep(.3); now = sorted((x, os.path.getsize(os.path.join(d, x))) for x in os.listdir(d)) if os.path.isdir(d) else None; same = same + 1 if now and now == last else 0; last = now
                if same >= 4 and os.path.exists(d + "/Preview.html"):
                    t = open(d + "/Preview.html", encoding="utf-8", errors="replace").read()
                    if all(os.path.exists(os.path.join(d, a)) for a in re.findall(r'src="(Attachment[^"]+)"', t)) and "</html>" in t[-200:].lower(): ok = True; break
                if q.poll() is not None and same >= 2 and not now: break
            q.kill(); q.wait()
            if ok: break
            shutil.rmtree(d, ignore_errors=True)
        if not ok: die(f"Quick Look could not open slide {n}. Save the deck again in PowerPoint or Keynote, or install LibreOffice.")
        pt = s.P.slide_width / 12700
        for a in glob.glob(d + "/*.pdf"): s._round(a).get_pixmap(matrix=pymupdf.Matrix(2.5, 2.5), alpha=True).save(a[:-4] + "_x.png")
        css = "<style>html,body{background:#ff00fe!important}body{margin:0!important}div.slide{margin:0!important;box-shadow:none!important;-webkit-box-shadow:none!important}#vkw{display:none}</style>"
        t = re.sub(r"(Attachment\d+)\.pdf", r"\1_x.png", t); i = t.lower().rfind("</body>"); t = t[:i] + css + (s.JS if w else "") + t[i:]; v = d + "/v.html"; open(v, "w", encoding="utf-8").write(t)
        C = [chrome(), "--headless=new", "--disable-gpu", "--no-first-run", "--hide-scrollbars", f"--user-data-dir={T}/prof", f"--window-size={int(pt) + 60},{int(pt * 9 / 16) + 160}", f"--force-device-scale-factor={W / pt}"]
        png = os.path.join(T, "s.png")
        for _ in range(2):
            try: subprocess.run(C + [f"--screenshot={png}", "file://" + v], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60)
            except subprocess.TimeoutExpired: pass
            if os.path.exists(png): break
        if not os.path.exists(png): die(f"Chrome could not draw slide {n}")
        if w:
            h = subprocess.run(C + ["--dump-dom", "file://" + v], capture_output=True, timeout=60).stdout.decode("utf-8", "replace"); q = re.search(r'id="vkw"[^>]*>(.*?)</pre>', h, re.S)
            save_json(s.png(n, g, m, True), [[a[0], *[round(x * W / pt, 1) for x in a[1:]]] for a in json.loads(html.unescape(q[1]))] if q else [])
        Image.fromarray(s._edges(np.asarray(Image.open(png).convert("RGB").crop((0, 0, W, H))).copy())).save(s.png(n, g, m)); shutil.rmtree(T, ignore_errors=True)

# ---------- words on a picture
def ocr_words(im, cache=None):
    """Words read from the picture itself (used for text inside images, or when there is no .pptx)."""
    if cache and os.path.exists(cache): return load_json(cache)
    global _O
    try: _O
    except NameError:
        import logging; logging.disable(logging.INFO); from rapidocr_onnxruntime import RapidOCR; _O = RapidOCR()
    r, _ = _O(im[..., ::-1], return_word_box=True); o = []
    for L in r or []:
        ch, bx = (L[4], L[3]) if len(L) > 4 and isinstance(L[3], (list, tuple)) else (None, None); box = np.array(L[0]); x0, y0 = box.min(0); x1, y1 = box.max(0); t = L[1]
        ws = [(m[0], m.start(), m.end()) for m in re.finditer(r"\S+", t)]
        for w, a, b in ws: o.append([w, float(x0 + (x1 - x0) * a / len(t)), float(y0), float(x0 + (x1 - x0) * b / len(t)), float(y1)])
    o = [[w, *ink_box(im, b)] for w, *b in o]
    if cache: save_json(cache, o)
    return o
def ink_mask(im, b):
    """True where there are letters inside box b: pixels clearly different from the plain colour around them."""
    x0, y0, x1, y1 = [int(round(v)) for v in b]; x0, y0, x1, y1 = max(0, x0), max(0, y0), min(W, x1), min(H, y1)
    if x1 - x0 < 2 or y1 - y0 < 2: return np.zeros((max(1, y1 - y0), max(1, x1 - x0)), bool), (x0, y0)
    r = im[y0:y1, x0:x1].astype(int); e = np.concatenate([r[0], r[-1], r[:, 0], r[:, -1]]); return np.abs(r - np.median(e, 0)).max(-1) > 48, (x0, y0)
def ink_box(im, b):
    m, (x, y) = ink_mask(im, b); r, c = np.where(m.sum(1) > 0)[0], np.where(m.sum(0) > 0)[0]
    return [float(v) for v in ((x + c[0], y + r[0], x + c[-1] + 1, y + r[-1] + 1) if len(r) and len(c) else b)]
def find_text(words, phrase):
    """Boxes of a phrase, one per line it is written on. 'Word#2' = the second place. None if absent."""
    m = re.match(r"(.*)#(\d+)$", phrase.strip()); nth = int(m[2]) if m else 1; p = NT(m[1] if m else phrase); s = ""; ix = []
    for i, w in enumerate(words): t = NT(w[0]); s += t; ix += [i] * len(t)
    if not p: return None
    st = {0} | {i for i in range(1, len(ix)) if ix[i] != ix[i - 1]}; en = {i for i in range(1, len(ix)) if ix[i] != ix[i - 1]} | {len(ix)}; at = [q.start() for q in re.finditer(f"(?={re.escape(p)})", s)]
    hit = [a for a in at if a in st and a + len(p) in en] or at
    R = []
    for a in hit:
        L = []; prev = None; ok = True
        for i in sorted(set(ix[a:a + len(p)])):
            b = list(words[i][1:]); h = b[3] - b[1]
            if prev and abs((b[1] + b[3]) / 2 - (prev[1] + prev[3]) / 2) < .5 * max(h, prev[3] - prev[1]) and b[0] >= prev[0]:
                if b[0] - prev[2] > 1.6 * max(h, prev[3] - prev[1]): ok = False; break   # far apart: not one phrase
                q = L[-1]; L[-1] = [min(q[0], b[0]), min(q[1], b[1]), max(q[2], b[2]), max(q[3], b[3])]
            else:
                if prev and b[1] - prev[3] > 2.2 * max(h, prev[3] - prev[1]): ok = False; break
                L.append(b)
            prev = b
        i = ix[a] - 1   # a rupee or dollar sign that is a separate word belongs to the number after it
        if ok and i >= 0 and words[i][0].strip() in ("₹", "$", "€", "£", "Rs", "Rs.") and abs(words[i][4] - L[0][3]) < L[0][3] - L[0][1] and -4 < L[0][0] - words[i][3] < .5 * (L[0][3] - L[0][1]): L[0] = [min(L[0][0], words[i][1]), min(L[0][1], words[i][2]), L[0][2], max(L[0][3], words[i][4])]
        if ok: R.append(L)
    if len(R) < nth: return None
    return R[nth - 1] if m else max(R, key=lambda L: L[0][3] - L[0][1])   # written twice: the bigger one, unless #1 or #2 is given
