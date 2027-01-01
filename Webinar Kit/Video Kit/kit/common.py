"""Shared helpers: plan file, fonts, colours, text matching (Hindi, Hinglish and English sound alike here)."""
import hashlib, json, os, re, shutil, subprocess, sys, tempfile, unicodedata
from difflib import SequenceMatcher
from functools import lru_cache
import numpy as np
from PIL import Image, ImageDraw, ImageFont
W, H, FPS, SR = 1920, 1080, 30, 44100

def die(msg): sys.exit("STOP: " + msg)
def ffmpeg():
    p = shutil.which("ffmpeg")
    if p: return p
    import imageio_ffmpeg; return imageio_ffmpeg.get_ffmpeg_exe()
def run(cmd, **k): return subprocess.run(cmd, capture_output=True, **k)
def sha(*a): return hashlib.sha1("|".join(x if isinstance(x, str) else json.dumps(x, sort_keys=True, ensure_ascii=False) for x in a).encode()).hexdigest()[:14]
def fsha(p): return hashlib.sha1(open(p, "rb").read()).hexdigest()[:14]
def save_json(p, d):
    with open(p + ".tmp", "w", encoding="utf-8") as f: json.dump(d, f, ensure_ascii=False, indent=1)
    os.replace(p + ".tmp", p)
def load_json(p):
    with open(p, encoding="utf-8") as f: return json.load(f)

LOOK = {"caption": {"text": "#FFFFFF", "active": "#FFCD3C", "pill": "#0A1813"}, "pencil": {"on_dark": "#FFCD3C", "on_light": "#1C54D6", "red": "#DE1E3C", "green": "#176E4E", "white": "#FFFFFF"},
        "photo_background": "#1D5C46", "panel": {"background": "#12382D", "text": "#FFFFFF", "accent": "#F7B733"}, "wait_bar": "#0F1F1A", "qr_screen": "auto", "waiting_cards": True}
class Plan:
    def __init__(s, path):
        s.path = os.path.abspath(path); s.dir = os.path.dirname(s.path)
        try: s.d = load_json(s.path)
        except json.JSONDecodeError as e: die(f"{path} is not valid JSON: {e}")
        s.build = os.path.join(s.dir, s.d.get("build", "build")); os.makedirs(s.build, exist_ok=True)
        s.look = json.loads(json.dumps(LOOK))
        for k, v in s.d.get("look", {}).items():
            if k not in s.look: die(f'look: unknown name "{k}". Known: {", ".join(s.look)}')
            if isinstance(v, dict): s.look[k].update(v)
            else: s.look[k] = v
        s.slides = s.d["slides"]; known = {"slide", "say", "caption", "show", "pencil", "chat", "clip", "join", "hide_photo", "big_qr", "mood", "move", "remove", "title_card", "sub", "seconds", "images"}
        for i, x in enumerate(s.slides, 1):
            bad = set(x) - known
            if bad: die(f"slides entry {i}: unknown key {sorted(bad)}. Known: {sorted(known)}")
    def file(s, p):
        q = p if os.path.isabs(p) else os.path.join(s.dir, p)
        if not os.path.exists(q): die(f"file not found: {p} (looked in {s.dir})")
        return q
    def b(s, *p): q = os.path.join(s.build, *p); os.makedirs(os.path.dirname(q), exist_ok=True); return q

def rgb(c):
    if isinstance(c, str): c = c.lstrip("#"); return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))
    return tuple(c[:3])
def lum(c): return float(np.dot(np.asarray(c, float)[..., :3], [.299, .587, .114]).mean())

# ---------- fonts, with a second font for signs the first one does not have (for example the rupee sign)
S = "/System/Library/Fonts/"; SU = S + "Supplemental/"; WF = os.path.join(os.environ.get("WINDIR", "C:/Windows"), "Fonts", ""); LX = "/usr/share/fonts/truetype/"
FONTS = {"caption": [SU + "Trebuchet MS Bold.ttf", WF + "trebucbd.ttf", LX + "dejavu/DejaVuSans-Bold.ttf", LX + "liberation/LiberationSans-Bold.ttf"],
         "label": [SU + "Arial Bold.ttf", WF + "arialbd.ttf", LX + "liberation/LiberationSans-Bold.ttf", LX + "dejavu/DejaVuSans-Bold.ttf"],
         "hand": [SU + "Bradley Hand Bold.ttf", WF + "segoeprb.ttf", WF + "Inkfree.ttf", LX + "humor-sans/Humor-Sans.ttf", LX + "dejavu/DejaVuSans-Oblique.ttf"],
         "extra": [(S + "HelveticaNeue.ttc", 1), SU + "Arial Unicode.ttf", "/Library/Fonts/Arial Unicode.ttf", WF + "segoeuib.ttf", LX + "dejavu/DejaVuSans-Bold.ttf", LX + "noto/NotoSans-Bold.ttf"]}
@lru_cache(None)
def _cmap(p, i):
    from fontTools.ttLib import TTFont
    return set(TTFont(p, fontNumber=i, lazy=True).getBestCmap())
def _have(kind):
    for p in FONTS[kind]:
        p, i = p if isinstance(p, tuple) else (p, 0)
        if os.path.exists(p): yield p, i
@lru_cache(None)
def _font(p, i, size): return ImageFont.truetype(p, size, index=i)
def _runs(text, kind):
    L = list(_have(kind)) + list(_have("extra")) + list(_have("label"))
    if not L: die("no usable font found. Install DejaVu or Liberation fonts.")
    out = []
    for ch in text:
        f = next((x for x in L if ch == " " and out and x == out[-1][0]), None) or next((x for x in L if ord(ch) in _cmap(*x)), L[0])
        if out and out[-1][0] == f: out[-1][1] += ch
        else: out.append([f, ch])
    return out
def undrawable(text):
    """Signs the kit cannot draw properly: letters that are not Latin (they need joining), and signs no font here has."""
    L = list(_have("label")) + list(_have("extra")); return sorted({c for c in str(text) if not c.isspace() and ((c.isalpha() or unicodedata.category(c)[0] == "M") and "LATIN" not in unicodedata.name(c, "") or not any(ord(c) in _cmap(*f) for f in L))})
def text_width(text, kind, size): return sum(_font(*f, size).getlength(t) for f, t in _runs(text, kind))
def draw_text(d, x, y, text, kind, size, fill, anchor="l", **k):
    """Draws on the baseline y. anchor: l, m or r."""
    w = text_width(text, kind, size); x -= {"l": 0, "m": w / 2, "r": w}[anchor]
    for f, t in _runs(text, kind): q = _font(*f, size); d.text((x, y), t, font=q, fill=fill, anchor="ls", **k); x += q.getlength(t)
    return w
def fit_size(text, kind, size, width, least=12):
    while size > least and text_width(text, kind, size) > width: size -= 1
    return size
def wrap(text, kind, size, width):
    L = [""]
    for w in text.split():
        t = (L[-1] + " " + w).strip()
        if L[-1] and text_width(t, kind, size) > width: L.append(w)
        else: L[-1] = t
    return L

# ---------- text matching by sound
CON = dict(zip("कखगघङचछजझञटठडढणतथदधनपफबभमयरलवशषसहळ", "k k g g n c c j j n t t d d n t t d d n p f b b m y r l v s s s h l".split())); CON.update({a + "़": b for a, b in zip("कखगजडढफ", "kkgjddf")})
VOW = dict(zip("अआइईउऊएऐओऔऋऑऍ", "a a i i u u e e o o ri o e".split())); MAT = dict(zip("ािीुूेैोौृॉॅ", "a i i u u e e o o ri o e".split()))
ONES = "zero ek do teen char paanch chhe saat aath nau das gyarah barah terah chaudah pandrah solah satrah atharah unnis bees ikkis bais teis chaubis pachis chhabbis sattais atthais untis tees ikattis battis taintis chauntis paintis chhattis saintis adtis untalis chalis iktalis bayalis taintalis chavalis paintalis chhiyalis saintalis adtalis unchas pachas ikyavan bavan tirpan chauvan pachpan chhappan sattavan atthavan unsath saath iksath basath tirsath chausath painsath chhiyasath sadsath adsath unhattar sattar ikhattar bahattar tihattar chauhattar pachhattar chhihattar sathattar athhattar unyasi assi ikyasi bayasi tirasi chaurasi pachasi chhiyasi sattasi atthasi navasi nabbe ikyanve banve tiranve chauranve pachanve chhiyanve sattanve atthanve ninyanve".split()
EN1 = "zero van tu thri for faiv siks sevan et nain ten ilevan tvelv thartin fortin fiftin sikstin sevantin etin naintin".split(); EN10 = "x x twenty thirty forty fifty sixty seventy eighty ninety".split()
LET = dict(zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ", "e bi si di i ef ji ech ai je ke el em en o pi kyu ar es ti yu vi dablyu eks vai jed".split()))
def num_hi(n):
    o = []
    for v, w in ((10**7, "karod"), (10**5, "lakh"), (1000, "hajar"), (100, "sau")):
        if n >= v: o += num_hi(n // v) + [w]; n %= v
    return o + ([ONES[n]] if n or not o else [])
def num_en(n):
    o = []
    for v, w in ((10**7, "crore"), (10**5, "lakh"), (1000, "thousand"), (100, "hundred")):
        if n >= v: o += num_en(n // v) + [w]; n %= v
    if n >= 20: o.append(EN10[n // 10]); n %= 10
    return o + ([EN1[n]] if n or not o else [])
def _latin(s):
    """Letters by sound. All Indian scripts have the same order as Devanagari in Unicode, so they share one table. Accents are dropped."""
    o = ""; i = 0; s = "".join(str(unicodedata.digit(c)) if unicodedata.digit(c, None) is not None else chr(0x900 + (ord(c) - 0x900) % 0x80) if "\u0980" <= c <= "\u0d7f" else c for c in unicodedata.normalize("NFC", s)); s = s.replace("\u0964", "")
    if not any("\u0900" <= c <= "\u097f" for c in s): s = "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c) or ord(c) > 0x36f)
    s = s.translate(SOUTH)
    while i < len(s):
        c = s[i]; two = s[i:i + 2]
        if two in CON: o += CON[two]; i += 2; continue
        if c in CON: o += CON[c]
        elif c in VOW: o += VOW[c]
        elif c in MAT: o += MAT[c]
        elif c in "ंँ": o += "n"
        elif c not in "़्ः‍‌": o += c
        i += 1
    return o
SOUTH = str.maketrans({"\u0931": "र", "\u0929": "न", "\u0933": "ल", "\u0934": "ल", "\u090e": "ए", "\u0912": "ओ", "\u0946": "े", "\u094a": "ो", "\u0970": "ं"})
def _key(s):
    dev = any("\u0900" <= c <= "\u0d7f" for c in s); raw = "".join(c for c in s.lower() if c.isalnum()); s = re.sub(r"[^a-z0-9]", "", _latin(s).lower())
    if not s: return raw   # a script without a sound table: the same letters still match
    if dev: R = (("c", "C"), ("y", "i"))
    else: s = re.sub(r"c(?=[eiy])", "s", s.replace("tch", "C").replace("chh", "C").replace("ch", "C")); R = (("ck", "k"), ("c", "k"), ("sh", "s"), ("ph", "f"), ("th", "t"), ("dh", "d"), ("bh", "b"), ("gh", "g"), ("kh", "k"), ("jh", "j"), ("tion", "sn"), ("qu", "kv"), ("q", "k"), ("x", "ks"), ("z", "j"), ("w", "v"), ("ee", "i"), ("oo", "u"), ("ai", "e"), ("ay", "e"), ("au", "o"), ("ou", "u"), ("y", "i"))
    for x, y in R: s = s.replace(x, y)
    s = re.sub(r"(.)\1+", r"\1", s); return s[:1] + s[1:].replace("a", "") if len(s) > 1 else s
@lru_cache(200000)
def keys(w):
    """All ways a written word may sound: 2,000 is 'do hazaar' or 'two thousand'; QR is 'kyu aar'."""
    t = w.strip(" .,!?।…:;\"'“”‘’()-–—"); t = "".join(str(unicodedata.digit(c)) if c.isdigit() and not c.isascii() and unicodedata.digit(c, None) is not None else c for c in t); o = []
    if re.search(r"\d", t):
        cur = "₹" in t or "रु" in t or "Rs" in t
        for m in (num_hi, num_en):
            p = []
            for x in re.findall(r"\d[\d,]*|[^\W\d_]+|%", t): p += m(int(x.replace(",", "")[:9])) if x[0].isdigit() else ["percent"] if x == "%" else [x]
            o.append("".join(_key(q) for q in p)); cur and o.append(o[-1] + _key("rupaye"))
        o.append(re.sub(r"[^0-9]", "", t))
    elif re.fullmatch(r"[A-Z]{2,5}", t): o += ["".join(_key(LET[c]) for c in t), _key(t)]
    else:
        o.append(_key(t))
        if t.isascii() and len(t) <= 6 and "a" in t.lower(): o += [_key(re.sub("a", v, t.lower(), count=1)) for v in "eo"]   # ad is heard as "ed", call as "kol"
    return tuple(x for x in o if x) or ("",)
@lru_cache(400000)
def _sim(a, b): return 1. if a == b and a else SequenceMatcher(None, a, b, False).ratio() if a and b else 0.
def sim(A, B): return max(_sim(a, b) for a in A for b in B)
def joined(ws):
    K = [""]
    for w in ws: K = [a + b for a in K for b in keys(w)[:2]][:6]
    return tuple(K)
def match(A, B):
    """Lines up two word lists that say the same thing. Returns [(a0,a1,b0,b1,likeness)], in order."""
    n, m = len(A), len(B)
    if not n or not m: return []
    kA, kB = [keys(w) for w in A], [keys(w) for w in B]; odd = lambda w: bool(re.search(r"\d|[A-Z]{2}|[-–]", w)); oA, oB = [odd(w) for w in A], [odd(w) for w in B]; band = max(40, int(.12 * max(n, m)))
    S_ = np.full((n + 1, m + 1), -1e9); P = {}; S_[0, :] = 0; S_[:, 0] = 0
    for i in range(1, n + 1):
        c = i * m // n
        for j in range(max(1, c - band), min(m, c + band) + 1):
            best, step = (S_[i - 1, j], (1, 0, 0)) if S_[i - 1, j] >= S_[i, j - 1] else (S_[i, j - 1], (0, 1, 0))
            r = sim(kA[i - 1], kB[j - 1]); v = S_[i - 1, j - 1] + r - .4
            if r > .4 and v > best: best, step = v, (1, 1, r)
            for a, b in ([(1, q) for q in range(2, 7)] if oA[i - 1] or len(kA[i - 1][0]) > 6 else []) + ([(q, 1) for q in range(2, 7)] if oB[j - 1] or len(kB[j - 1][0]) > 6 else []):
                if i >= a and j >= b:
                    r = sim(joined(A[i - a:i]), joined(B[j - b:j])); v = S_[i - a, j - b] + (r - .4) * max(a, b) * .98
                    if r > .6 and v > best: best, step = v, (a, b, r)
            S_[i, j] = best; P[i, j] = step
    o = []; i, j = n, m
    while i and j:
        if (i, j) not in P: i, j = (i - 1, j) if i * m / n > j else (i, j - 1); continue
        a, b, r = P[i, j]
        if r: o.append((i - a, i, j - b, j, r))
        i -= a; j -= b
    return o[::-1]
def find_phrase(words, phrase):
    """Index (first, last+1) of a phrase in a word list; 'paisa#2' means the second time it is said. None if absent."""
    m = re.match(r"(.*)#(\d+)$", phrase.strip()); nth = int(m[2]) if m else 1; p = [w for w in (m[1] if m else phrase).split() if keys(w)[0]]
    if not p: return None
    for least in (.999, .86, .78):
        hit = []
        for i in range(len(words) - len(p) + 1):
            r = [sim(keys(a), keys(b)) for a, b in zip(words[i:i + len(p)], p)]
            if min(r) >= least - .15 * (len(p) > 2 and least < .9) and sum(r) / len(r) >= least: hit.append(i)
        if len(hit) >= nth: return hit[nth - 1], hit[nth - 1] + len(p)
    return None

MARKS = re.compile(r"\[([^\]]*)\]")
def parse_say(text):
    """Text with [pause] and [wait 6 seconds] marks -> [(words, gap after, is it a planned wait)]. Other [notes] are dropped."""
    o = [[[], 0, False]]; p = 0; text = text or ""
    for m in list(MARKS.finditer(text)) + [None]:
        o[-1][0] += re.sub(r"<[^>]+>", " ", text[p:m.start() if m else len(text)]).split()
        if not m: break
        p = m.end(); t = m[1].lower(); n = re.search(r"(\d+(?:\.\d+)?)", t); w = "wait" in t and n; s = ("silence" in t and n) or t.strip() == "pause"
        if (w or s) and o[-1][0]:
            o[-1][1] = float(n[1]) if n else .95; o[-1][2] = bool(w); o.append([[], 0, False])
    return [tuple(x) for x in o if x[0]]

def check_text(p):
    """Stops when a text that goes on screen has letters the kit cannot draw."""
    for i, e in enumerate(p.slides, 1):   # everything the kit writes on screen must be drawable
        T_ = [("caption", re.sub(r"\[[^\]]*\]", "", e.get("caption") or e.get("say") or "")), ("title_card", e.get("title_card") or ""), ("sub", e.get("sub") or ""), ("chat", (e.get("chat") or {}).get("text", ""))] + [("write", m.get("text", "")) for m in e.get("pencil", [])]
        for k, v in T_:
            u = undrawable(v)
            if u: die(f'plan entry {i} (slide {e.get("slide")}): the {k} text has letters the kit cannot draw: {" ".join(u[:12])}. ' + ('Write "caption" in English letters, the way people type on WhatsApp (for example "aap kaise hain", "tame kem chho"), with the same [pause] and [wait] marks. Keep the real script only in "say".' if k == "caption" else "Use English letters and no emoji."))
    for k, v in (p.d.get("qr") or {}).items():
        u = undrawable(v) if isinstance(v, str) and k not in ("image", "place", "text") else []
        if u: die(f'"qr": "{k}" has letters the kit cannot draw: {" ".join(u[:12])}. Use English letters and no emoji.')
