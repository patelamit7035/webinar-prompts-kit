"""Small helpers: setup check, photo cut-out, sample QR."""
from .common import *
SWIFT = '''import Foundation
import Vision
import CoreImage
import CoreImage.CIFilterBuiltins
let a=CommandLine.arguments; let ci=CIImage(contentsOf:URL(fileURLWithPath:a[1]),options:[.applyOrientationProperty:true])!; let h=VNImageRequestHandler(ciImage:ci); let r=VNGenerateForegroundInstanceMaskRequest(); try h.perform([r])
guard let o=r.results?.first else { print("no person found"); exit(2) }
let m=CIImage(cvPixelBuffer: try o.generateScaledMaskForImage(forInstances:o.allInstances,from:h)); let b=CIFilter.blendWithMask(); b.inputImage=ci; b.maskImage=m; b.backgroundImage=CIImage.empty()
try CIContext().writePNGRepresentation(of:b.outputImage!.cropped(to:ci.extent),to:URL(fileURLWithPath:a[2]),format:.RGBA8,colorSpace:CGColorSpace(name:CGColorSpace.sRGB)!)'''
def setup():
    from . import slides; r = run([ffmpeg(), "-hide_banner", "-filters"]).stdout.decode(); print("ffmpeg:", ffmpeg(), "| loudnorm:", "loudnorm" in r)
    if "loudnorm" not in r: die("this ffmpeg has no loudnorm filter. Install the full ffmpeg.")
    print("slides to pictures with:", slides.way()); print("fonts:", {k: os.path.basename(next(iter([x[0] for x in _h(k)]), "MISSING")) for k in FONTS})
    try: import mlx_whisper; print("speech to text: mlx-whisper")
    except ImportError: import faster_whisper; print("speech to text: faster-whisper")
    print("READY. The speech model (about 1.6 GB) is downloaded once, at the first voice step.")
def _h(k): from .common import _have; return list(_have(k))
def cutout(a, b):
    """Removes only the background. The person is not changed."""
    a = os.path.abspath(a); b = os.path.abspath(b)
    if sys.platform == "darwin" and shutil.which("swift"):
        with tempfile.TemporaryDirectory() as T:
            s = os.path.join(T, "c.swift"); open(s, "w").write(SWIFT); r = run(["swift", s, a, b])
            if r.returncode == 0: return print("saved", b)
            print((r.stdout + r.stderr).decode()[-300:])
    die("no automatic cut-out on this computer. Use the photo as it is (the kit crops it round), or ask the user for a photo with a plain background.")
def sample_qr(link, out):
    import segno; q = segno.make(link, error="m", micro=False); q.save(out, scale=20, border=4); print("saved", out, "- for tests only. Set \"sample\": true in the plan.")
