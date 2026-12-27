"""Render and verify Shin profile frames, or pass an existing PNG prefix."""
import subprocess
import tempfile
from pathlib import Path
import sys
import numpy as np
from PIL import Image

def check(prefix):
    counts = []
    for frame in range(300):
        path = Path(f"{prefix}{frame:03}.png")
        with Image.open(path) as im:
            pixels = np.asarray(im)
            red = (pixels[:,:,0]==120) & (pixels[:,:,1]==31) & (pixels[:,:,2]==38)
            counts.append(red.reshape(2,320,4,300).sum((1,3)).flatten())

    counts = np.array(counts)
    print("Lip pixels per view, minimum", counts.min(axis=0), "maximum", counts.max(axis=0))
    print("Smallest frame per view", counts.argmin(axis=0))
    # Camera rotation, walking, running, dizzy, sleeping. The sleeping mouth
    # stays small and must never be doubled by the awake face shader.
    assert counts[:,:7].min()>125
    assert 45 < counts[:,7].min() and counts[:,7].max()<90
    assert np.max(np.abs(counts[:,:2]-counts[:,3:1:-1]))<15

if __name__ == "__main__":
    if len(sys.argv) > 1:
        check(sys.argv[1])
    else:
        tools = Path(__file__).resolve().parents[1] / "dist" / "Tools.exe"
        if not tools.is_file():
            raise SystemExit(r"Build the renderer first with .\build.ps1 -Tools")
        with tempfile.TemporaryDirectory(prefix="meow-profile-") as tmp:
            prefix = str(Path(tmp) / "p")
            subprocess.run([str(tools), "shin-profile", prefix], check=True)
            check(prefix)
