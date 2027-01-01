import argparse
from .common import *
def look(a):
    """All slides as pictures, and per slide a text file with every shape, its box and the notes."""
    from .slides import Deck; out = os.path.join(os.path.abspath(a.out), "look"); os.makedirs(out, exist_ok=True); D = Deck(a.deck, os.path.join(os.path.abspath(a.out), "cache")); N = nums(a.slides) or range(1, D.n + 1)
    D.render([(n, (), (), True) for n in N]); th = []
    for n in N:
        im = Image.open(D.png(n)); im.save(os.path.join(out, f"slide-{n:03d}.png")); th.append(im.resize((640, 360))); L = [f"SLIDE {n}", "id   kind        box x0,y0,x1,y1 (pixels of 1920x1080)   name   text"]
        for x in D.shapes(n): L.append(f"{x['id']:<4} {x['kind']:<11} {str(x['box']):<26} {x['name'][:40]!r}  {x['text']!r}")
        open(os.path.join(out, f"slide-{n:03d}.txt"), "w", encoding="utf-8").write("\n".join(L) + "\n\nNOTES\n" + D.notes(n) + "\n")
    for i in range(0, len(th), 12):
        q = th[i:i + 12]; S_ = Image.new("RGB", (1920, 360 * -(-len(q) // 3)), "gray"); [S_.paste(x, (j % 3 * 640, j // 3 * 360)) for j, x in enumerate(q)]; S_.save(os.path.join(out, f"all-{i // 12 + 1}.jpg"), quality=88)
    print("slides, shapes and notes are in", out)
def nums(s):
    o = []
    for p in (s or "").split(","):
        if p.strip(): a, _, b = p.partition("-"); o += range(int(a), int(b or a) + 1)
    return o
def main():
    P = argparse.ArgumentParser(prog="vk.py"); S_ = P.add_subparsers(dest="cmd", required=True)
    x = S_.add_parser("look", help="slides to pictures, with shape list and notes"); x.add_argument("deck"); x.add_argument("--out", default="build"); x.add_argument("--slides")
    x = S_.add_parser("cutout", help="photo with the background removed"); x.add_argument("photo"); x.add_argument("out")
    x = S_.add_parser("sample-qr", help="a QR for tests only, marked SAMPLE"); x.add_argument("link"); x.add_argument("out")
    S_.add_parser("setup", help="install what the kit needs")
    for c, h in (("voice", "clean the voice, find word times, add the waits"), ("prep", "slide states, pencil positions, all checks that need no video"), ("preview", "still pictures of every event, before the long render"), ("render", "make the video"), ("check", "check the finished video"), ("all", "voice, prep, preview, render, check"), ("timing", "timing sheet as a text file")):
        x = S_.add_parser(c, help=h); x.add_argument("plan"); x.add_argument("--slides", help="render: only these places in the plan, e.g. 3 or 2-4"); x.add_argument("--jobs", type=int); x.add_argument("--force", action="store_true")
    a = P.parse_args()
    if a.cmd == "setup": from . import tools; return tools.setup()
    if a.cmd == "look": return look(a)
    if a.cmd == "cutout": from . import tools; return tools.cutout(a.photo, a.out)
    if a.cmd == "sample-qr": from . import tools; return tools.sample_qr(a.link, a.out)
    p = Plan(a.plan); ok = True; check_text(p)
    if a.cmd in ("voice", "all"): from . import voice; voice.make(p)
    if a.cmd in ("prep", "all"): from . import prep; ok = prep.make(p)
    if not ok: sys.exit(1)
    if a.cmd in ("preview", "all"): from . import render; render.preview(p)
    if a.cmd in ("render", "all"): from . import render; render.make(p, nums(a.slides), a.jobs, a.force)
    if a.cmd == "timing": from . import check; check.timing(p)
    if a.cmd in ("check", "all"): from . import check; sys.exit(0 if check.make(p) else 1)
if __name__ == "__main__": main()
