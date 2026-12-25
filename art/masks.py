"""EXR passes -> 8-bit mask planes, and a reference compositor used for previews."""
import numpy as np, OpenImageIO as oiio
PLANES = ['cat', 'outline', 'shadow', 'line', 'shade', 'stripe', 'patchA', 'patchB', 'points', 'white', 'iris', 'dark', 'pink', 'faceline', 'shine']

def half(a): return (a[0::2, 0::2] + a[1::2, 0::2] + a[0::2, 1::2] + a[1::2, 1::2]) * .25

def blur(a, s):
    r = int(s * 3); k = np.exp(-np.arange(-r, r + 1) ** 2 / (2 * s * s)); k /= k.sum()
    for ax in (0, 1):
        p = np.pad(a, [(r, r) if i == ax else (0, 0) for i in (0, 1)])
        a = sum(k[i] * np.take(p, np.arange(i, i + a.shape[ax]), axis=ax) for i in range(2 * r + 1))
    return a

def dilate(a, r):
    """grow by a disc of radius r"""
    out = a.copy(); h, w = a.shape
    for dy in range(-r, r + 1):
        dx = int((r * r - dy * dy) ** .5); row = np.zeros_like(a)
        row[max(0, dy):h + min(0, dy)] = a[max(0, -dy):h - max(0, dy)]
        acc = row.copy(); reach = 0                         # running max, doubling steps
        while reach < dx:
            s = min(max(reach, 1), dx - reach); n = acc.copy()
            n[:, s:] = np.maximum(n[:, s:], acc[:, :-s]); n[:, :-s] = np.maximum(n[:, :-s], acc[:, s:])
            acc = n; reach += s
        out = np.maximum(out, acc)
    return out

def longest(a, least=46):
    """keep only long strokes: drop connected bits that span fewer than `least` px"""
    left = set(zip(*map(list, np.nonzero(a > .05)))); out = np.zeros_like(a)
    while left:
        q = [left.pop()]; part = q[:]
        while q:
            y, x = q.pop()
            for dy in (-2, -1, 0, 1, 2):
                for dx in (-2, -1, 0, 1, 2):
                    n = (y + dy, x + dx)
                    if n in left: left.remove(n); q.append(n); part.append(n)
        p = np.array(part)
        if np.hypot(*(p.max(0) - p.min(0))) >= least: out[p[:, 0], p[:, 1]] = a[p[:, 0], p[:, 1]]
    return out

def load(path, full=False):
    inp = oiio.ImageInput.open(path); ch, cols, i = {}, [], 0
    while inp.seek_subimage(i, 0):                          # one EXR part per pass
        sp = inp.spec(); px = np.asarray(inp.read_image(i, 0, 0, sp.nchannels, 'float'))
        for k, n in enumerate(sp.channelnames): ch[n.split('.', 1)[1] if n.count('.') > 1 else n] = len(cols); cols.append(px[..., k])
        i += 1
    inp.close(); px = np.stack(cols, -1)
    def g(pass_, c):
        for n in (pass_ + '.' + c, pass_ + '.' + c.lower()):
            if n in ch: return px[..., ch[n]]
        raise KeyError((pass_, c, list(ch)))
    m = {}
    for p, names in dict(M_A=('stripe', 'patchA', 'patchB'), M_B=('points', 'white', 'shade'), M_C=('iris', 'dark', 'pink'),
                         M_D=('cat', 'shadow', 'faceline'), M_E=('shine',)).items():
        for c, n in zip('RGB', names): m[n] = np.clip(g(p, c), 0, 1)
    zname = [n for n in ch if n.split('.')[0] in ('Depth', 'Z')][0]
    z = px[..., ch[zname]]
    # creases: where a nearer part of the cat overlaps a farther one
    c = m['cat'] > .5; z = np.where(c, z, 1e3)
    jump = np.zeros_like(z)
    for dy, dx in ((0, 1), (1, 0), (0, -1), (-1, 0)):
        for s in (1, 2):
            q = np.roll(z, (dy * s, dx * s), (0, 1)); d = q - z      # q farther than z
            jump = np.maximum(jump, np.where(c & (q < 1e2), d, 0))
    line = longest(np.clip((jump - .030) / .10, 0, 1))
    m['line'] = np.clip(blur(dilate(line, 1), 1.3) * 1.25, 0, 1) * (1 - dilate(1 - c.astype(line.dtype), 4))   # not along the outer edge
    m['outline'] = np.clip(blur(dilate(m['cat'], 9), .8), 0, 1)
    if full: m['shadow'] = blur(m['shadow'], 7); return m
    m = {k: half(v) for k, v in m.items()}
    m['shadow'] = blur(m['shadow'], 3.5)
    return m

def hexc(h): return np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)]) / 255.
def compose(m, coat, bg=(.91, .91, .90)):
    base = hexc(coat['base']); img = np.ones(m['cat'].shape + (3,)) * np.array(bg)
    def over(col, a): nonlocal img; img = img * (1 - a[..., None]) + np.array(col) * a[..., None]
    lum = base @ [.3, .59, .11]
    over((.25, .22, .2), m['shadow'] * .28)
    over((1, 1, 1), m['outline'])
    fur = np.ones_like(img) * base
    def f(col, a): nonlocal fur; fur = fur * (1 - a[..., None]) + col * a[..., None]
    pat = coat.get('pattern', 'solid')
    if pat == 'tabby': f(hexc(coat['mark']), m['stripe'])
    if pat == 'calico': f(hexc(coat['mark']), m['patchA']); f(hexc(coat['mark2']), m['patchB'])
    if pat == 'points': f(hexc(coat['mark']), m['points'])
    if coat.get('white'): f(hexc('#FFFBF4'), m['white'])
    L = (fur @ [.3, .59, .11])[..., None]
    dk = np.where(L < .25, fur + .07, fur * [.86, .82, .84]); s = 0 * m['shade'][..., None]                      # flat, like a sticker
    fur = fur * (1 - s) + dk * s
    ln = np.where(L < .25, fur + .17, fur * .72); s = m['line'][..., None]
    fur = fur * (1 - s) + ln * s
    img = img * (1 - m['cat'][..., None]) + fur * m['cat'][..., None]
    over(hexc(coat['eye']), m['iris']); over(hexc('#0B0A0B'), m['dark']); over(hexc('#E0484E'), m['pink'])
    over(hexc(coat['eye']) if lum < .3 else np.where(L < .4, fur + .35, hexc('#2B1D16')), m['faceline']); over((1, 1, 1), m['shine'])
    return np.clip(img, 0, 1)

COATS = dict(black=dict(base='#0B0A0B', eye='#E8B13A', pinkc='#7A4A4C'), orange=dict(base='#F2953D', mark='#B9591B', pattern='tabby', eye='#FFF6E4'),
             calico=dict(base='#FFF8EE', mark='#EE9440', mark2='#37302F', pattern='calico', eye='#E0A030'),
             siamese=dict(base='#F3E6D2', mark='#5B4438', pattern='points', eye='#5AA9E6'), grey=dict(base='#8C95A1', mark='#626B78', pattern='tabby', eye='#F0C040'))
def save(path, img):
    a = (np.clip(img, 0, 1) * 255 + .5).astype(np.uint8); o = oiio.ImageOutput.create(path)
    o.open(path, oiio.ImageSpec(a.shape[1], a.shape[0], a.shape[2], 'uint8')); o.write_image(a); o.close()
