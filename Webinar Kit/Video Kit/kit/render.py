"""Frames -> video. Each slide is made in parts of about 20 seconds; a part that did not change is not made again."""
import time
from multiprocessing import get_context
from .common import *
SHOW = None
def _init(b):
    global SHOW
    import cv2; cv2.setNumThreads(1); from .engine import Show; SHOW = Show(b)
def _part(a):
    i, f0, f1, out = a; t = time.time(); tmp = out[:-4] + ".tmp.mp4"
    q = subprocess.Popen([ffmpeg(), "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-vf", "scale=out_color_matrix=bt709:out_range=tv", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-threads", "2", "-video_track_timescale", "30000", tmp], stdin=subprocess.PIPE)
    for f in range(f0, f1): q.stdin.write(SHOW.frame(i, f).tobytes())
    q.stdin.close()
    if q.wait(): raise RuntimeError("ffmpeg failed on " + out)
    os.replace(tmp, out); return i, f1 - f0, time.time() - t
def code(): d = os.path.dirname(__file__); return sha(*[open(os.path.join(d, f)).read() for f in ("engine.py", "draw.py", "common.py", "render.py")])
def parts(p):
    J = load_json(p.b("show.json")); o = []; S_ = J["slides"]; C = code(); fh = {}
    def fk(f): fh[f] = fh.get(f) or fsha(f); return fh[f]
    slim = lambda s: {k: v for k, v in s.items() if k != "t0"}; fix = [fk(p.b("states", x)) for x in ("bigqr.png", "panel.png") if os.path.exists(p.b("states", x))]
    for i, s in enumerate(S_):
        n = round((s["t0"] + s["dur"]) * FPS) - round(s["t0"] * FPS); m = max(1, round(n / (20 * FPS))); h = sha(C, slim(s), slim(S_[i - 1]) if i else "", J["look"], fix, fk(J["presenter"]) if J["presenter"] else "", str(J["face_zoom"]), fk(s["clip"]["file"]) if s.get("clip") else "", str(i == 0))
        o += [(i, n * k // m, n * (k + 1) // m, p.b("parts", f"{i + 1:03d}-{k + 1}-{h}.mp4")) for k in range(m)]
    return o, J
def make(p, only=(), jobs=None, force=False):
    from . import sound; print("RENDER"); t = time.time(); P, J = parts(p); todo = [a for a in P if (force or not os.path.exists(a[3])) and (not only or a[0] + 1 in only)] if not only else [a for a in P if a[0] + 1 in only and (force or not os.path.exists(a[3]))]
    n = jobs or max(1, min(8, (os.cpu_count() or 4) - 2)); fr = sum(a[2] - a[1] for a in todo); print(f"  {len(P)} parts, {len(todo)} to make, {n} at a time", flush=True)
    if todo:
        with get_context("spawn").Pool(min(n, len(todo)), _init, (p.build,)) as E:
            for k, (i, f, s) in enumerate(E.imap_unordered(_part, sorted(todo, key=lambda a: a[1] - a[2])), 1): print(f"  part {k} of {len(todo)} ready (plan entry {i + 1}, {f / FPS:.0f} s of video)", flush=True)
    tv = time.time() - t; miss = [a for a in P if not os.path.exists(a[3])]
    if miss: print(f"  {len(miss)} parts are still missing. Run render without --slides to finish."); return
    t1 = time.time(); sound.make(p); keep = {a[3] for a in P}
    for f in os.listdir(os.path.dirname(P[0][3])):
        f = os.path.join(os.path.dirname(P[0][3]), f)
        if f not in keep: os.remove(f)
    open(p.b("parts.txt"), "w").write("".join(f"file '{a[3]}'\n" for a in P)); out = os.path.join(p.dir, p.d.get("output", "video.mp4"))
    r = run([ffmpeg(), "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", p.b("parts.txt"), "-i", p.b("sound.wav"), "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-t", f"{sum(a[2] - a[1] for a in P) / FPS:.4f}", "-movflags", "+faststart", out])
    if r.returncode: die("joining: " + r.stderr.decode()[-300:])
    m = J["total"] / 60; print(f"  saved {out}  ({J['total']:.1f} s, {os.path.getsize(out) / 1e6:.1f} MB)"); print(f"  speed: pictures {tv:.0f} s" + (f" = {tv / (fr / FPS / 60):.0f} s per minute of video" if fr else " (nothing changed)") + f", sound and joining {time.time() - t1:.0f} s = {(time.time() - t1) / m:.0f} s per minute")

def events(J):
    """(entry, second in the entry, name) of everything worth looking at."""
    o = []
    for i, s in enumerate(J["slides"]):
        who = f"slide {s['n']}" if s["n"] else "card"; d = s["dur"]; o.append((i, 0 if i == 0 else .5, who + " start")); o += [(i, m["a"] + .6 * (m["b"] - m["a"]), who + " " + m["what"]) for m in s["marks"]] + [(i, (s["bigqr"][0] + .5 if z == 0 else m["b"]) + .2, who + " big QR") for z, m in enumerate(s["qmarks"][:1]) if s.get("bigqr")]
        o += [(i, q[0] + .35, who + " show") for q in s["states"] if q[0] > 0]
        if "bar" in s: o.append((i, (s["bar"][4] + s["bar"][5]) / 2, who + " wait"))
        if s.get("clip"): o.append((i, (s["clip"]["a"] + s["clip"]["b"]) / 2, who + " clip"))
        if s.get("bigqr"): o.append((i, sum(s["bigqr"]) / 2, who + " big QR"))
        o.append((i, d - .1, who + " end"))
    return sorted((i, min(max(0, t), J["slides"][i]["dur"] - .04), n) for i, t, n in o)
def sheet(items, out, cols=4, w=640):
    """items: (frame, label). Writes one or more contact sheets."""
    h = w * 9 // 16; files = []
    for k in range(0, len(items), cols * 6):
        q = items[k:k + cols * 6]; S_ = Image.new("RGB", (cols * w, -(-len(q) // cols) * (h + 30)), (40, 40, 40)); d = ImageDraw.Draw(S_)
        for j, (f, n) in enumerate(q): x, y = j % cols * w, j // cols * (h + 30); S_.paste(Image.fromarray(f).resize((w, h), Image.LANCZOS), (x, y + 30)); draw_text(d, x + 8, y + 22, n[:60], "label", 20, (255, 255, 255))
        files.append(f"{out}-{k // (cols * 6) + 1}.jpg"); S_.save(files[-1], quality=88)
    return files
def preview(p):
    from .engine import Show; s = Show(p.build); E = events(s.J); print("PREVIEW"); d = p.b("preview", "x")[:-1]; [os.remove(d + f) for f in os.listdir(d)]; it = []
    for k, (i, t, n) in enumerate(E): f = s.frame(i, int(t * FPS)); Image.fromarray(f).save(os.path.join(d, f"{k + 1:03d}-entry{i + 1}-{t:.1f}s.jpg"), quality=90); it.append((f, f"{k + 1:03d} {n} @{t:.1f}s"))
    print("  look at:", *sheet(it, p.b("preview", "sheet")))
