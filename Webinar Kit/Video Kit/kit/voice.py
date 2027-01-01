"""Voice files -> one clean voice track: word times, dead gaps cut to half a second, planned waits added exactly."""
import wave
from .common import *
CAP, PAUSE, LEAD, TAIL = .5, .95, .35, .65   # longest gap inside speech, gap at [pause], before the first and after the last word of a slide

def hear(f, lang, cache):
    """Words with times from a sound file. Kept in the cache, so it runs once per file."""
    keep = os.path.join(cache, f"words4-{fsha(f)}-{lang}.json")
    if os.path.exists(keep): return load_json(keep)
    if not re.fullmatch(r"[a-z]{2,3}", lang): die(f'"language": "{lang}" is not a language code. Use the code of the SPOKEN language: hi (also for Hinglish), en, mr, gu, ta, te, bn, kn, ml, pa, ur ...')
    print("  listening to", os.path.basename(f), "...", flush=True); W_ = []; name = os.environ.get("VK_WHISPER")
    tmp = keep + ".wav"; r = run([ffmpeg(), "-y", "-loglevel", "error", "-i", f, "-ar", "16000", "-ac", "1", tmp])
    if r.returncode: die(f"cannot read the sound file {f}: {r.stderr.decode()[-200:]}")
    w = wave.open(tmp); x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768; w.close(); os.remove(tmp)
    try: import mlx_whisper
    except ImportError: mlx_whisper = None; from faster_whisper import WhisperModel; model = WhisperModel(name or "large-v3-turbo", compute_type="int8")
    try:
        if mlx_whisper: from mlx_whisper.tokenizer import LANGUAGES as known
        else: known = model.supported_languages
    except Exception: known = [lang]
    if lang not in known: die(f'speech to text does not know the language code "{lang}". Known: {", ".join(sorted(known))}')
    def once(a, b):
        y = np.pad(x[int(a * 16000):int(b * 16000)], (1600, 8000))
        if mlx_whisper: r = [w for s in mlx_whisper.transcribe(y, path_or_hf_repo=name or "mlx-community/whisper-large-v3-turbo", language=lang, condition_on_previous_text=False, temperature=0., word_timestamps=True, verbose=None)["segments"] for w in s.get("words", [])]
        else: r = [dict(word=w.word, start=w.start, end=w.end) for s in model.transcribe(y, language=lang, condition_on_previous_text=False, temperature=0., word_timestamps=True)[0] for w in s.words or []]
        for w in r:
            if w["end"] - w["start"] > 1.2: w["end"] = w["start"] + .7   # a stretched word hides a skipped sentence
        return [[w["word"].strip(), max(a, min(b, a + float(w["start"]) - .1)), max(a, min(b, a + float(w["end"]) - .1))] for w in r]
    # short pieces, cut in the silences: speech to text skips sentences in long files
    k = 320; e = np.sqrt((x[:len(x) // k * k].reshape(-1, k) ** 2).mean(1)); act = e > max(.004, .06 * np.percentile(e, 95)); D = len(x) / 16000; gaps = []; i = 0
    while i < len(act):
        if not act[i]:
            j = i
            while j < len(act) and not act[j]: j += 1
            if j - i >= 10: gaps.append(((i + j) / 2 * k / 16000, (j - i) * k / 16000))
            i = j
        else: i += 1
    def split(a, b, size):
        o = []
        while b - a > size:
            g = [g for g in gaps if a + size * .35 < g[0] < a + size]; c = max(g, key=lambda g: g[1] + .03 * g[0])[0] if g else a + size; o.append((a, c)); a = c
        return o + [(a, b)]
    talk = lambda a, b: act[int(a * 50):int(b * 50)].sum() / 50
    for a, b in split(0., D, 24.):
        if talk(a, b) < .15: continue
        r = once(a, b)
        if len(r) < .9 * talk(a, b):   # much was skipped: listen again in smaller pieces, keep the better result
            q = [w for c, d in split(a, b, 9.) if talk(c, d) > .15 for w in once(c, d)]; r = q if len(q) > len(r) else r
        for _ in range(2):   # single holes: listen to that place alone
            t = [a] + [v for w in r for v in w[1:]] + [b]; holes = [(t[i], t[i + 1]) for i in range(0, len(t), 2) if talk(t[i], t[i + 1]) > .9]
            for u, v in holes: r = sorted(r + [w for w in once(u, v) if w[2] > w[1]], key=lambda w: w[1])
            if not holes: break
        W_ += r
    o = []
    for w in W_:   # "-" and "%" pieces belong to the word before them
        if o and (w[0][:1] in "-%," or not re.sub(r"\W", "", w[0])): o[-1][0] += w[0]; o[-1][2] = w[2]
        elif w[0]: o.append(w)
    save_json(keep, o); return o
def load(f): return np.frombuffer(run([ffmpeg(), "-loglevel", "error", "-i", f, "-ar", str(SR), "-ac", "1", "-f", "f32le", "-"]).stdout, np.float32).copy()
def segs(e):
    """Spoken pieces of one plan entry: voice words, caption words, gap after, is it a wait."""
    a = parse_say(e.get("say")); c = parse_say(e["caption"]) if e.get("caption") else a
    if len(a) != len(c): die(f'slide {e.get("slide")}: "say" and "caption" need the same [pause] and [wait] marks in the same places ({len(a)} parts and {len(c)} parts).')
    return [(x[0], y[0], x[1], x[2]) for x, y in zip(a, c)]

class Out:
    def __init__(s, p): s.w = wave.open(p, "wb"); s.w.setnchannels(1); s.w.setsampwidth(2); s.w.setframerate(SR); s.n = 0
    def add(s, x): y = np.where(np.abs(x) > .8, np.sign(x) * (.8 + .17 * np.tanh((np.abs(x) - .8) / .17)), x); s.w.writeframes((y * 32767).astype(np.int16).tobytes()); s.n += len(x)
    def quiet(s, sec): s.add(np.zeros(max(0, int(round(sec * SR))), np.float32))
    def align(s): s.add(np.zeros(-s.n % (SR // FPS), np.float32))
    @property
    def t(s): return s.n / SR

def make(p):
    print("VOICE"); lang = p.d.get("language", "hi"); blocks = p.d.get("voice") or die('the plan has no "voice" list'); by = {}
    for b in blocks:
        for n in b["slides"]:
            if n in by: die(f"slide {n} is in two voice files. Keep each slide whole inside one file.")
            by[n] = b["file"]
    E = p.slides; spoken = [i for i, e in enumerate(E) if e.get("say")]; out = Out(p.b("voice.wav")); T = []; rep = []; done = {}
    for i in spoken:
        if E[i]["slide"] not in by: die(f'slide {E[i]["slide"]} has words but no voice file. Add it to "voice".')
    for i, e in enumerate(E):
        out.align(); t0 = out.t
        if not e.get("say"):
            sec = e.get("seconds") or die(f"plan entry {i + 1}: no \"say\" text, so it needs \"seconds\""); out.quiet(sec); out.align(); T.append(dict(t0=t0, t1=out.t, words=[], say=[], waits=[])); continue
        f = by[e["slide"]]
        if f not in done: done[f] = block(p.file(f), [(j, segs(E[j])) for j in spoken if by[E[j]["slide"]] == f], lang, p.b("cache", "x"), rep)
        y, parts = done[f]; row = parts[i]; words, say, waits = [], [], []; out.quiet(1.2 if i == 0 else LEAD)
        for q, s in enumerate(row):
            base = out.t; [out.add(x) for x in s["sound"]]; words += [[w, round(base + a, 3), round(base + b, 3), h] for w, a, b, h in s["words"]]; say += [[w, round(base + a, 3)] for w, a in s["say"]]; last = base + s["end"]; gap = s["gap"]
            if q == len(row) - 1 and not s["wait"]: gap = max(gap, TAIL)
            out.quiet(gap - (out.t - last) - s["lead"])
            if s["wait"]: waits.append([round(last, 3), round(last + gap, 3), gap])
        if i == len(E) - 1: out.quiet(1.2)
        out.align(); T.append(dict(t0=t0, t1=out.t, words=words, say=say, waits=waits))
    out.w.close(); save_json(p.b("time.json"), dict(total=out.t, slides=T, plan=sha([[e.get("say"), e.get("caption"), e.get("seconds")] for e in E]))); open(p.b("voice-report.txt"), "w", encoding="utf-8").write("\n".join(rep) + "\n")
    print("\n".join("  " + r for r in rep if not r.startswith("    "))); print(f"  voice track {out.t:.1f} s. Full comparison with the script: build/voice-report.txt")

def block(f, rows, lang, cache, rep):
    y = load(f); y *= .13 / np.sqrt(np.mean(y[np.abs(y) > .01] ** 2)); D = len(y) / SR; A = hear(f, lang, os.path.dirname(cache)); S_ = [s for _, r in rows for s in r]; V = [w for s in S_ for w in s[0]]; n = len(V)
    M = match(V, [a[0] for a in A]); st = [None] * n; en = [None] * n; heard = [0.] * n
    for a0, a1, b0, b1, r in M:
        t0, t1 = A[b0][1], A[b1 - 1][2]; L = np.cumsum([0] + [len(keys(w)[0]) + .5 for w in V[a0:a1]]); L = L / L[-1]
        for q in range(a0, a1): st[q], en[q], heard[q] = t0 + (t1 - t0) * L[q - a0], t0 + (t1 - t0) * L[q - a0 + 1], r
    used = {q for m in M for q in range(m[2], m[3])}; miss = [V[q] for q in range(n) if st[q] is None]; extra = [A[q][0] for q in range(len(A)) if q not in used]; ok = 1 - len(miss) / max(1, n)
    rep.append(f"{os.path.basename(f)}: {ok:.0%} of {n} script words heard, {D:.0f} s" + ("" if ok > .9 else "   <-- LOW: wrong file, wrong slides, or the voice says something else")); rep.append("    script words not heard: " + (", ".join(miss) or "none")); rep.append("    heard, but not in the script: " + (", ".join(extra) or "none")); rep.append("    low likeness (listen to these): " + (", ".join(f"{' '.join(V[a:b])} = {' '.join(x[0] for x in A[c:d])}" for a, b, c, d, r in M if r < .62) or "none"))
    if ok < .5: die(f"{os.path.basename(f)} does not match its slides: only {ok:.0%} of the words were heard. Check \"voice\" in the plan.")
    h = SR // 100; e = np.sqrt(np.add.reduceat(y * y, np.arange(0, len(y) // h * h, h)) / h); act = e > .01; on = [q / 100 for q in range(5, len(act)) if act[q] and not act[q - 5:q].any()]; off = [q / 100 for q in range(1, len(act) - 5) if act[q - 1] and not act[q:q + 5].any()]
    if act[:5].any(): on = [0.] + on
    if len(act) and act[-5:].any(): off.append(D)
    i = 0
    while i < n:   # words that were not heard: spread them between their neighbours
        if st[i] is None:
            j = i
            while j < n and st[j] is None: j += 1
            a = en[i - 1] if i else (on[0] if on else 0.); b = max(a + .01, st[j] if j < n else (off[-1] if off else D)); L = [max(1, len(V[q])) for q in range(i, j)]; z = np.cumsum(np.r_[0, act[int(a * 100):int(b * 100)] + .02]); z = z / z[-1]; at = lambda u: a + (b - a) * np.interp(u, z, np.linspace(0, 1, len(z))); c = 0
            for q, l in zip(range(i, j), L): st[q] = float(at(c)); c += l / sum(L); en[q] = float(at(c))
            i = j
        else: i += 1
    R = []; p = 0
    for s in S_: q = len(s[0]); R.append([s, st[p:p + q], en[p:p + q], heard[p:p + q]]); p += q
    for s, a, b, _ in R:
        c = [o for o in on if abs(o - a[0]) < .45 and (len(a) < 2 or o < a[1] - .03)]
        if c: a[0] = min(c, key=lambda o: abs(o - a[0]))
        for q in range(1, len(a)): a[q] = max(a[q], a[q - 1] + .04)
    O = []
    for i, (s, a, b, hd) in enumerate(R):
        nx = R[i + 1][1][0] if i + 1 < len(R) else D; c = [o for o in off if a[-1] + .08 < o <= nx + .02]; E = max(c) if c else min(nx, D); s0 = max(0, a[0] - .03); end = max(s0 + .05, min(E + .1, nx - .03 if i + 1 < len(R) else D)); cut = []
        for o in off:
            if s0 < o < end - .15:
                q = min([q for q in on if q > o], default=D)
                if q - o > CAP + .15 and q < end: cut.append((o + CAP / 2, q - CAP / 2))
        def piece(u, v):
            x = y[int(u * SR):int(v * SR)].copy(); g = min(int(.006 * SR), len(x) // 2)
            if g: x[:g] *= np.linspace(0, 1, g); x[-g:] *= np.linspace(1, 0, g)
            return x
        X = []; u = s0
        for c0, d0 in cut: X.append(piece(u, c0)); u = d0
        X.append(piece(u, end)); mp = lambda v: v - s0 - sum(min(max(v - c0, 0), d0 - c0) for c0, d0 in cut); tt = [mp(v) for v in a]; te = [mp(min(v, E)) for v in b]; words = []
        C = s[1]; g = match(C, s[0]) if C is not s[0] else [(q, q + 1, q, q + 1, 1) for q in range(len(C))]; at = [None] * len(C)
        for c0, c1, v0, v1, r in g:
            for q in range(c0, c1): k = v0 + (v1 - v0) * (q - c0) // (c1 - c0); at[q] = (tt[k], min(hd[v0:v1]) * r)
        q = 0
        while q < len(C):
            if at[q] is None:
                j = q
                while j < len(C) and at[j] is None: j += 1
                a_ = at[q - 1][0] if q else tt[0] - .02; b_ = at[j][0] if j < len(C) else mp(min(E, end))
                for z in range(q, j): at[z] = (a_ + (b_ - a_) * (z - q + (1 if q else 0)) / (j - q + (1 if q else 0)), 0)
                q = j
            else: q += 1
        for q, w in enumerate(C): words.append([w, at[q][0], at[q + 1][0] if q + 1 < len(C) else mp(min(E, end)), round(at[q][1], 2)])
        gap = s[2] or min(CAP, max(.12, nx - E))
        O.append(dict(sound=X, words=words, say=list(zip(s[0], tt)), end=mp(min(E, end)), gap=gap, wait=s[3], lead=.03))
    k = 0; P = {}
    for j, r in rows: P[j] = O[k:k + len(r)]; k += len(r)
    return y, P
