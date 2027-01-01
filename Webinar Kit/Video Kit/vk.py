#!/usr/bin/env python3
"""Video Kit. One command for everything:  python3 vk.py <command> ...   (see README.md)"""
import os, shutil, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
VENV = os.environ.get("VK_VENV") or os.path.join(os.path.expanduser("~"), ".cache", "video-kit", "venv")
PY = os.path.join(VENV, "Scripts", "python.exe") if os.name == "nt" else os.path.join(VENV, "bin", "python")
REQ = os.path.join(HERE, "requirements.txt"); MARK = os.path.join(VENV, "video-kit-ready.txt")

def setup():
    """First run only: a private Python folder with the packages. Nothing is installed system wide."""
    want = open(REQ).read()
    if os.path.exists(PY) and os.path.exists(MARK) and open(MARK).read() == want: return
    print("First-time setup: making a private Python folder in", VENV, flush=True)
    os.makedirs(os.path.dirname(VENV), exist_ok=True); uv = shutil.which("uv")
    if uv:
        if not os.path.exists(PY): subprocess.check_call([uv, "venv", "-q", "--python", "3.12", VENV])
        subprocess.check_call([uv, "pip", "install", "-q", "--python", PY, "-r", REQ])
    else:
        if not (3, 10) <= sys.version_info[:2] <= (3, 12): sys.exit("The kit needs Python 3.10, 3.11 or 3.12 (or uv, https://docs.astral.sh/uv/). This is Python %d.%d. Install one, then run this again." % sys.version_info[:2])
        if not os.path.exists(PY): subprocess.check_call([sys.executable, "-m", "venv", VENV])
        subprocess.check_call([PY, "-m", "pip", "install", "-q", "--upgrade", "pip"]); subprocess.check_call([PY, "-m", "pip", "install", "-q", "-r", REQ])
    open(MARK, "w").write(want)

if __name__ == "__main__":
    setup()
    env = dict(os.environ, PYTHONPATH=HERE, PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1", OMP_NUM_THREADS="2")
    sys.exit(subprocess.call([PY, "-m", "kit.main"] + sys.argv[1:], env=env))
