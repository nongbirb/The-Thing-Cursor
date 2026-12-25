"""pack.py EXRDIR OUT.bin  - every frame as deflated 4-bit mask planes (coat colours are applied by the app)"""
import sys, os, struct, zlib, re, numpy as np
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import masks
FPS = dict(idle=12, walk=24, run=24, sit=24, sit_loop=12, load=20, lie=20, lie_loop=10, sleep_in=18, sleep=12, wake=20, tap_l=30, tap_r=30,
           both=28, roll=30, dizzy=24, purr=20, stretch=20, meow=22, grab=18)
LEVELS = np.array([0, 2, 4, 6, 9, 11, 13, 15], np.uint8)
CELL, GROUND = 320, (160, 208)      # px at 128 px per unit
ONCE = {'sit', 'lie', 'sleep_in', 'wake', 'tap_l', 'tap_r', 'both', 'dizzy', 'stretch', 'meow'}

def one(path):
    m = masks.load(path)
    q = {k: np.round(np.clip(m[k], 0, 1) * 15).astype(np.uint8) for k in masks.PLANES}
    solid = q['cat'] == 15
    q['outline'][solid] = 0; q['shadow'][solid | (q['outline'] == 15)] = 0          # never seen, so not worth storing
    for k in ('line', 'stripe', 'patchA', 'patchB', 'points', 'white'):
        q[k] = LEVELS[np.round(np.clip(m[k], 0, 1) * 7).astype(int)] * (q['cat'] > 0)
    q['shade'][:] = 0                                                               # the look is flat; plane kept free
    a = np.stack([q[k] for k in masks.PLANES] + [np.zeros(m['cat'].shape, np.uint8)])
    a0 = a.shape[1]; used = a.max(0); ys, xs = np.nonzero(used.max(1))[0], np.nonzero(used.max(0))[0]
    y0, y1, x0, x1 = ys[0], ys[-1] + 1, xs[0], xs[-1] + 1
    a = a[:, y0:y1, x0:x1]
    z = zlib.compressobj(9, zlib.DEFLATED, -15); b = z.compress((a[0::2] | a[1::2] << 4).tobytes()) + z.flush()
    pad = (CELL - a0) // 2                                                          # frames rendered smaller sit in the middle
    return x0 + pad, y0 + pad, x1 - x0, y1 - y0, b

if __name__ == '__main__':
    d, out = sys.argv[1:3]
    names = list(FPS); files = {}
    for f in os.listdir(d):
        k, r, i = re.match(r'(.+)_(\d)_(\d\d)\.exr', f).groups(); files[k, int(r), int(i)] = os.path.join(d, f)
    order = sorted(files, key=lambda q: (names.index(q[0]), q[1], q[2]))
    with ProcessPoolExecutor(12) as ex: res = list(ex.map(one, [files[q] for q in order], chunksize=8))
    head = b'MEOW' + struct.pack('<HHHH', len(names), CELL, *GROUND)      # cell size, ground point x, y
    table, blobs, off, n = b'', [], 0, {}
    for q in order: n[q[0]] = max(n.get(q[0], 0), q[2] + 1)
    for k in names:
        assert all((k, r, i) in files for r in range(8) for i in range(n[k])), 'missing frames of ' + k
        head += struct.pack('<B', len(k)) + k.encode() + struct.pack('<HBB', n[k], FPS[k], k not in ONCE)
    for x, y, w, h, b in res: table += struct.pack('<HHHHII', x, y, w, h, off, len(b)); blobs.append(b); off += len(b)
    open(out, 'wb').write(head + table + b''.join(blobs))
    edge = [q for q, r in zip(order, res) if r[0] == 0 or r[1] == 0 or r[0] + r[2] == CELL or r[1] + r[3] == CELL]
    print(len(res), 'frames', os.path.getsize(out) // 1024, 'KB; touching the cell edge:', len(edge), sorted({(q[0], q[1]) for q in edge})[:40])
