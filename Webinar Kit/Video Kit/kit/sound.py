"""Soft synthesized music under the voice, small sound effects, loudness. Works in pieces, so a long webinar needs little memory."""
import wave
from .common import *
f_ = lambda m: 440 * 2 ** ((m - 69) / 12); tt = lambda d: np.arange(int(d * SR)) / SR
def keys_(m, d=2.6, v=1): t = tt(d); w = f_(m); return v * (np.sin(2 * np.pi * w * t + 1.1 * np.exp(-t * 5) * np.sin(2 * np.pi * w * t)) + .25 * np.sin(4 * np.pi * w * t) * np.exp(-t * 3)) * np.exp(-t * 1.7) * np.minimum(1, t / .006)
def loops():
    """Three loops of 80 s that fit on each other: quiet, normal, up."""
    r = np.random.default_rng(3); B = 60 / 96; BAR = 4 * B; n = 32; N = int(round(BAR * n * SR)); P = [[57, 60, 64, 69], [53, 57, 60, 65], [48, 55, 60, 64], [55, 59, 62, 67]]; L = [np.zeros(N) for _ in range(3)]
    def add(b, x, t, g): i = np.arange(len(x)) + int(t * SR); np.add.at(b, i % N, x * g)
    def pad(ms, d): t = tt(d + 1.2); e = np.minimum(1, t) * np.minimum(1, np.maximum(0, (d + 1.2 - t) / 1.2)); return sum(np.sin(2 * np.pi * f_(m) * c * t + p) * a for m in ms for c, p, a in ((1, 0, 1), (1.003, 1, .7), (.997, 2, .7), (2, .5, .18))) * e / len(ms)
    t = tt(.28); kick = np.sin(2 * np.pi * (46 * t + 34 * (1 - np.exp(-t * 30)) / 10)) * np.exp(-t * 13)
    for b in range(n):
        c = P[b % 4]; x = pad([c[0] - 12] + c, BAR); q = b * BAR; add(L[0], x, q, .1); add(L[1], x, q, .16); add(L[2], x, q, .16); lift = 12 if b // 8 % 2 else 0
        for i, (m1, m2) in enumerate(zip([c[0] + 12, None, c[2], None, c[1] + 12, None, c[2], None], [c[0], c[2], c[3], c[2] + 12, c[3], c[2], c[1], c[2]])):
            v = .8 + .3 * r.random(); m1 and add(L[1], keys_(m1 + (lift and 0), v=v), q + i * B / 2, .085); add(L[2], keys_(m2 + lift * (i % 2), v=v), q + i * B / 2, .085)
        for i in range(4): add(L[2], kick, q + i * B, .34 if i % 2 == 0 else .2)
        for i in range(8): h = r.normal(size=int(.05 * SR)); h = (h - np.convolve(h, np.ones(6) / 6, "same")) * np.exp(-tt(.05) * 90); add(L[2], h, q + i * B / 2, .05 if i % 2 else .025)
    ir = r.normal(size=int(1.4 * SR)) * np.exp(-tt(1.4) * 4.5); I = np.fft.rfft(ir, N); L = [x + np.fft.irfft(np.fft.rfft(x) * I, N) * .018 for x in L]; k = np.sqrt(np.mean(L[1] ** 2)); return [(x / k).astype(np.float32) for x in L]
def fx(k, d=0, ph=0., r=np.random.default_rng(5)):
    if k == "pen":
        t = tt(d); x = np.convolve(r.normal(size=len(t)), np.hanning(7) / 3.5, "same"); x = x - np.convolve(x, np.ones(30) / 30, "same"); return x * (.35 + .65 * np.abs(np.sin(2 * np.pi * 4.3 * t + ph))) * np.clip(np.minimum(t, d - t) / .03, 0, 1) * .55
    if k == "whoosh": t = tt(.6); return np.convolve(r.normal(size=len(t)), np.hanning(24) / 12, "same") * np.sin(np.pi * t / .6) ** 2 * .55
    if k == "pop": t = tt(.13); return np.sin(2 * np.pi * (420 * t + 1500 * t * t)) * np.exp(-t * 32) * .5
    if k == "chime": return sum(np.pad(keys_(m, 1.6), (int(i * .075 * SR), int((3 - i) * .075 * SR))) for i, m in enumerate((76, 79, 84, 88))) * .16
    t = tt(.06); return np.sin(2 * np.pi * 1250 * t) * np.exp(-t * 80) * .35
def make(p):
    J = load_json(p.b("show.json")); w = wave.open(p.b("voice.wav")); N = w.getnframes(); K = SR // 50; L = loops(); E = []; mood = []; gain = p.d.get("music_level", 1.)
    for i, o in enumerate(J["slides"]):
        T = o["t0"]; mood.append((T, {"quiet": 0, "normal": 1, "up": 2}.get(o["mood"], 1))); E += [("tick", T, 0)] if i else []; E += [("tick", T + s[0], 0) for s in o["states"] if s[0] > 0]
        E += [("pen", T + m["a"], m["b"] - m["a"]) for m in o["marks"] + o["qmarks"]]
        if "bar" in o: E.append(("pop", T + o["bar"][4], 0))
        if o.get("bigqr"): E += [("chime", T + o["bigqr"][0], 0), ("tick", T + o["bigqr"][1], 0)]
        if o.get("clip"): E.append(("whoosh", T + o["clip"]["a"] - .1, 0))
        if o.get("panel", -1) > 0: E.append(("whoosh", T + o["panel"], 0))
    # voice level over time, for ducking
    h = []
    while True:
        x = np.frombuffer(w.readframes(K * 3000), np.int16)
        if not len(x): break
        x = np.abs(np.pad(x, (0, -len(x) % K)).astype(np.float32).reshape(-1, K) / 32768).max(1); h.append(x)
    h = np.concatenate(h); a = np.zeros(len(h) + 1, np.float32); s = 0
    for i, x in enumerate(h): g = 1. if x > .03 else 0.; s += (g - s) * (.35 if g > s else .05); a[i] = s
    g3 = np.zeros((3, len(h) + 1), np.float32); ts = np.arange(len(h) + 1) / 50
    for z, (T, m) in enumerate(mood): g3[:, (ts >= T)] = np.eye(3, dtype=np.float32)[m][:, None]
    ker = np.hanning(75); ker /= ker.sum(); g3 = np.stack([np.convolve(np.pad(x, 37, "edge"), ker, "valid") for x in g3]); w.rewind(); o = wave.open(p.b("mix.wav"), "wb"); o.setnchannels(1); o.setsampwidth(2); o.setframerate(SR); C = SR * 20; E = sorted((max(0, t - (.12 if k == "whoosh" else .02)), k, d) for k, t, d in E); tail = np.zeros(SR * 8)
    for n0 in range(0, N, C):
        v = np.frombuffer(w.readframes(C), np.int16) / 32768.; n = len(v); i = np.arange(n0, n0 + n); tk = i / K; duck = 1 - .5 * np.interp(tk, np.arange(len(a)), a); M = sum(x[i % len(x)] * np.interp(tk, np.arange(len(a)), g3[z]) for z, x in enumerate(L)); fade = np.minimum(1, i / SR / .6) * np.minimum(1, (N - i) / SR / .9); F = np.zeros(n + len(tail)); F[:len(tail)] += tail
        for t, k, d in E:
            if n0 <= t * SR < n0 + n: x = fx(k, d, t); j = int(t * SR) - n0; x = x[:len(F) - j]; F[j:j + len(x)] += x
        tail = F[n:n + len(tail)]; y = v + M * .024 * gain * duck * fade + F[:n] * .11; o.writeframes((np.clip(y, -1, 1) * 32767).astype(np.int16).tobytes())
    o.close(); w.close()
    r = run([ffmpeg(), "-hide_banner", "-i", p.b("mix.wav"), "-af", "loudnorm=I=-15.5:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"]).stderr.decode(); q = json.loads(r[r.rindex("{"):r.rindex("}") + 1])
    r = run([ffmpeg(), "-y", "-loglevel", "error", "-i", p.b("mix.wav"), "-af", f"loudnorm=I=-15.5:TP=-1.5:LRA=11:measured_I={q['input_i']}:measured_TP={q['input_tp']}:measured_LRA={q['input_lra']}:measured_thresh={q['input_thresh']}:offset={q['target_offset']}:linear=true", "-ar", "48000", "-ac", "2", p.b("sound.wav")])
    if r.returncode: die("sound: " + r.stderr.decode()[-300:])
