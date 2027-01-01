"""Checks the finished file and fails loudly. Writes build/check-report.txt and contact sheets."""
import wave
from .common import *
def ts(t): t = int(t); return f"{t // 3600}:{t // 60 % 60:02d}:{t % 60:02d}"
def timing(p):
    J = load_json(p.b("show.json")); L = []
    for s in J["slides"]:
        T = s["t0"]; L.append((T, f"slide {s['n']} starts" if s["n"] else "title card")); L += [(T + w[0], f"   wait of {w[2]:.0f} s starts") for w in s["waits"]] + [(T + w[1], "   wait ends, reaction") for w in s["waits"] if w[2] >= 4]
        if s.get("bigqr"): L.append((T + s["bigqr"][0], "   big QR screen"))
        if s.get("qr_boxes", []) and not any("Join panel" in x[1] for x in L): L.append((T + s.get("qr_boxes", [])[0][0], "   Join panel appears (payment link)"))
        if s.get("clip"): L.append((T + s["clip"]["a"], "   clip"))
    L.append((J["total"], "end")); f = os.path.join(p.dir, "timing-sheet.txt"); open(f, "w", encoding="utf-8").write("\n".join(f"{ts(t)}  {n}" for t, n in sorted(L, key=lambda x: x[0])) + "\n"); print("  timing sheet:", f)
def make(p):
    import cv2, zxingcpp; from .render import events, sheet
    print("CHECK"); J = load_json(p.b("show.json")); S_ = J["slides"]; out = os.path.join(p.dir, p.d.get("output", "video.mp4")); R = []
    if not os.path.exists(out): die("no video yet, run render")
    ok = lambda name, good, more="": R.append(("PASS" if good else "FAIL", name, more))
    pr = open(p.b("prep-report.txt"), encoding="utf-8").read().splitlines(); bad = [x[5:] for x in pr if x.startswith("FAIL")]; ok("triggers found, nothing covered (prep step)", not bad, "; ".join(bad))
    ok("show is newer than the plan", os.path.getmtime(p.b("show.json")) >= os.path.getmtime(p.path), "" if os.path.getmtime(p.b("show.json")) >= os.path.getmtime(p.path) else "the plan changed: run prep and render again")
    c = cv2.VideoCapture(out); n = 0; want = {}; E = events(J); QR = []; black = []; pos = 0; last = None; still = 0; shots = {}; lines = []; fr0 = None; frozen = 0
    for k, (i, t, name) in enumerate(E): want.setdefault(round(S_[i]["t0"] * FPS) + int(t * FPS), []).append(k)
    q = []
    for s in S_:
        for b in s.get("qr_boxes", []): q.append((s["t0"] + b[0] + .2, s["t0"] + (b[5] if len(b) > 5 else s["dur"]), b[1:5], [(s["t0"] + m["a"] - .6, s["t0"] + m["b"] + 1) for m in s["marks"]], [s["t0"] + v for v in s.get("bigqr", [])], [s["t0"] + s["clip"][z] for z in "ab"] if s.get("clip") else []))
    def read(f): r = [x.text for x in zxingcpp.read_barcodes(f) if "QR" in str(x.format)]; return bool(r) and all(x == J["qr"]["text"] for x in r)
    while True:
        if not c.grab(): break
        need = n in want or n % (FPS // 2) == 0
        if need:
            f = c.retrieve()[1]
            if n == 0: fr0 = f
            for k in want.get(n, []): shots[k] = f[..., ::-1].copy()
            if n % (FPS // 2) == 0:
                e = [(z.reshape(-1, 3).max(1) < 14).mean() for z in (f[:3], f[-3:], f[:, :3], f[:, -3:])]
                if max(e) > .9: black.append(n / FPS)
                g = f.astype(int); e = [(np.abs(u - v).max(-1) > 28).mean() for u, v in ((g[0], g[6]), (g[-1], g[-7]), (g[:, 0], g[:, 6]), (g[:, -1], g[:, -7]))]
                if max(e) > .85: lines.append(n / FPS)
                t = n / FPS; A = [x for x in q if x[0] <= t < x[1] - .1]
                if A:
                    big = any(len(x[4]) and x[4][0] - .4 <= t <= x[4][1] + .4 for x in A); a = read(f); b = read(cv2.resize(f, (854, 480), interpolation=cv2.INTER_AREA)); busy = any(m[0] <= t <= m[1] for x in A for m in x[3]) or any(len(x[4]) and min(abs(t - v) for v in x[4]) < .6 for x in A); QR.append((t, a, b, busy))
        n += 1
    c.release(); ok("no black at the frame edges", not black, f"at {black[:5]} s" if black else f"{n // (FPS // 2)} frames looked at")
    ok("no thin line at the frame edges", not lines, f"at {lines[:5]} s" if lines else "")
    ok("frame size 1920x1080", fr0.shape[:2] == (H, W)); a = cv2.Canny(cv2.cvtColor(fr0, cv2.COLOR_BGR2GRAY), 30, 90); ok("first frame is not empty", (a > 0).mean() > .008 and fr0.std() > 12, f"detail {(a > 0).mean():.3f}")
    if J["qr"]:
        miss = [(round(t, 1), x, y) for t, x, y, b in QR if not (x and y) and not b]; bz = [t for t, x, y, b in QR if b and not (x and y)]; ok("QR reads at 1080p and at 854x480", QR and not miss, (f"{len(QR) - len(miss) - len(bz)} of {len(QR)} looks" + (f", {len(bz)} missed while the pencil was drawing" if bz else "") + (f"; cannot read at (second, 1080p, phone): {miss[:6]}" if miss else "") + f"; it opens {J['qr']['text']}") if QR else "QR never on screen"); J["qr"].get("sample") and R.append(("LOOK", "SAMPLE QR in this video", "test only, never publish"))
    v = wave.open(p.b("voice.wav")); wt = []
    for s in S_:
        for a_, b_, g in s["waits"]:
            t0 = s["t0"] + a_; v.setpos(int((t0 - .5) * SR)); x = np.abs(np.frombuffer(v.readframes(int((g + 1.5) * SR)), np.int16)) / 32768.; k = SR // 100; e = np.sqrt((x[:len(x) // k * k].reshape(-1, k) ** 2).mean(1)) > .01; idx = np.where(e)[0]; before = [z for z in idx if z <= 65]; after = [z for z in idx if z > 65]; real = ((after[0] if after else len(e)) - (before[-1] + 1 if before else 50)) / 100; wt.append((s["n"], g, real))
    sh = [w for w in wt if w[2] < w[1] - .15]; ok("every planned wait has its full time", not sh, ", ".join(f"slide {a}: {b:g} s planned, {c_:.1f} s real" for a, b, c_ in (sh or wt)) or "no waits in this plan")
    r = run([ffmpeg(), "-hide_banner", "-i", out, "-map", "0:a", "-af", "ebur128=peak=true", "-f", "null", "-"]).stderr.decode(); I = float(re.findall(r"I:\s+(-?[\d.]+) LUFS", r)[-1]); pk = float(re.findall(r"Peak:\s+(-?[\d.]+|-inf) dBFS", r)[-1]); ok("loudness between -17 and -14 LUFS", -17 <= I <= -14 and pk < 0, f"{I} LUFS, true peak {pk} dBFS")
    w = re.findall(r"time=(\d+):(\d+):([\d.]+)", r)[-1]; al = int(w[0]) * 3600 + int(w[1]) * 60 + float(w[2]); ok("picture and sound have the same length", abs(al - n / FPS) < .1 and abs(n / FPS - J["total"]) < .1, f"picture {n / FPS:.2f} s, sound {al:.2f} s, plan {J['total']:.2f} s")
    vr = open(p.b("voice-report.txt"), encoding="utf-8").read().splitlines(); lo = [x for x in vr if "%" in x and not x.startswith(" ") and int(re.search(r"(\d+)%", x)[1]) < 90]; ok("the voice says the script (90% of the words heard)", not lo, "; ".join(lo or [x for x in vr if not x.startswith(" ")]))
    clip = sum(s["clip"]["b"] - s["clip"]["a"] for s in S_ if s.get("clip")); ok("slides on screen at least 80% of the time", clip <= .2 * J["total"], f"clips {clip / J['total']:.0%}")
    R += [("LOOK", x[5:], "") for x in pr if x.startswith("LOOK") and "SAMPLE QR" not in x]; it = [(shots[k], f"{ts(S_[i]['t0'] + t)} {name}") for k, (i, t, name) in enumerate(E) if k in shots]; F = sheet(it, p.b("check-sheet")); timing(p)
    L = [f"{a}  {b}" + (f"  ({m})" if m else "") for a, b, m in R]; nf = sum(x[0] == "FAIL" for x in R); L.append(f"RESULT: {nf} FAILED, see README 'Fix'" if nf else "RESULT: ALL CHECKS PASSED. Now look at the contact sheets yourself: " + ", ".join(F)); print("\n".join("  " + x for x in L)); open(p.b("check-report.txt"), "w", encoding="utf-8").write("\n".join(L) + "\n"); return not nf
