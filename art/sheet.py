"""sheet.py EXRDIR OUT.png coat[,coat] cols [filter]  - contact sheet for eyeballing"""
import sys, glob, os, numpy as np, masks
from concurrent.futures import ThreadPoolExecutor
d, out, coats, cols = sys.argv[1:5]; flt = sys.argv[5] if len(sys.argv) > 5 else ''
fs = sorted(f for f in glob.glob(d + '/*.exr') if flt in os.path.basename(f))
with ThreadPoolExecutor(8) as ex: M = list(ex.map(masks.load, fs))
T = [masks.compose(m, masks.COATS[c]) for c in coats.split(',') for m in M]
n = int(cols); T += [np.ones_like(T[0])] * (-len(T) % n)
big = max(t.shape[0] for t in T)                       # frames come in two sizes
T = [np.pad(t, [((big - t.shape[0]) // 2,) * 2, ((big - t.shape[1]) // 2,) * 2, (0, 0)], mode='edge') for t in T]
masks.save(out, np.concatenate([np.concatenate(T[i:i + n], 1) for i in range(0, len(T), n)], 0)); print(len(fs), 'frames')
