"""Every pose and animation, as plain functions of time. Used by build_cat.py, which bakes them into Actions."""
import math
from mathutils import Matrix, Vector, Euler

TAU = 2 * math.pi
sin, cos = math.sin, math.cos
REST_ANGLE = [27, 51, 72, 88, 104, 117]     # tail bone directions above the horizon at rest
REST_BEND = [0, 24, 21, 16, 16, 13]          # how much each tail bone already bends upward at rest

# ------------------------------------------------------------------ pose algebra (angles in degrees, offsets in units)
def P(base=None, **kw):
    d = dict(base or {}); d.update(kw); return d

def add(a, **kw):
    d = dict(a)
    for k, v in kw.items(): d[k] = d.get(k, DEF.get(k, 0)) + v
    return d

DEF = dict(tbend=1, open=1, eye=0)
def get(p, k): return p.get(k, DEF.get(k, 0))

def mix(a, b, t):
    out = {}
    for k in set(a) | set(b):
        if k == 'eye': out[k] = get(a, k) if t < .5 else get(b, k)
        else: out[k] = get(a, k) + (get(b, k) - get(a, k)) * t
    return out

def ease(t): t = min(max(t, 0), 1); return t * t * (3 - 2 * t)
def out(t): t = min(max(t, 0), 1); return 1 - (1 - t) ** 3
def bump(t, a, b):
    """0 -> 1 -> 0 between a and b"""
    return sin(math.pi * min(max((t - a) / (b - a), 0), 1))

def keys(t, *ks):
    """ks: (time, pose[, easing])"""
    if t <= ks[0][0]: return ks[0][1]
    for a, b in zip(ks, ks[1:]):
        if t <= b[0]:
            return mix(a[1], b[1], (b[2] if len(b) > 2 else ease)((t - a[0]) / (b[0] - a[0])))
    return ks[-1][1]

def blink(t, *at, w=.05):
    return min([1] + [max(.06, abs(t - a) / w) for a in at])

def feet(p, **kw):
    """feet(p, f=(x,y,z,pitch), h=...) sets both sides, x is outward"""
    d = dict(p)
    for k, v in kw.items():
        for s, n in ((1, 'L'), (-1, 'R')):
            v4 = tuple(v) + (0,) * (4 - len(v))
            d[k + n + 'x'], d[k + n + 'y'], d[k + n + 'z'], d[k + n + 'p'] = s * v4[0], v4[1], v4[2], v4[3]
    return d

# ------------------------------------------------------------------ key poses
STAND = P()
SIT = feet(P(bz=-.035, by=.02, bp=-54, neck=20, head=30, spine=0, chest=0, tbend=.05, tb=20, drop=30, tsb=-30, ts=9),
           f=(-.030, .075, 0), h=(.010, -.090, 0))
LIE = feet(P(bz=-.185, head=2, neck=4, tbend=.05, tb=-24, drop=42, tsb=20, ts=27), f=(-.012, -.060, 0), h=(.045, -.110, 0))
SLEEP = feet(P(bz=-.190, bp=2, chest=16, neck=52, head=-66, hr=9, hz=-.02, tbend=.05, tb=-27, drop=42, tsb=26, ts=33, eye=2, earp=8),
             f=(-.03, .02, 0), h=(.045, -.110, 0))
BALL = feet(P(by=.088, bz=.37, spine=45, chest=49, neck=64, head=4, hz=-.06, hips=-75, hipsy=-.064, hipsz=-.08, tbend=.6, tb=-98, tc=-20, eye=2, earp=45),
            f=(-.03, .097, .72), h=(-.02, -.156, .498))            # roundest curl found by searching the pose space
BOW = feet(P(bz=-.075, bp=19, chest=8, neck=-18, head=-14, tb=18, tbend=.9), f=(0, -.135, 0), h=(0, .02, 0))
REAR = feet(P(bz=.055, by=.09, bp=-42, neck=14, head=20, tb=14, tbend=.6), f=(.02, -.10, .46, -35), h=(.01, .0, 0))
FLOP = feet(P(roll=100, rpz=0, rz=.235, rx=-.40, ry=-.12, neck=-14, head=-8, hr=-10, hips=-8, tbend=.8, tb=-30, tsb=8, ts=5, eye=3, earp=-10, mo=.45),
            f=(.03, -.13, .03, 25), h=(.03, .06, .02, -30))
A = {}
FPS = dict(idle=12, walk=24, run=24, sit=24, sit_loop=12, load=20, lie=20, lie_loop=10, sleep_in=18, sleep=12, wake=20, tap_l=30, tap_r=30,
           both=28, roll=30, dizzy=24, purr=16, stretch=20, meow=22, grab=18,
           groom=16, scratch=24, yawn=16, loaf=10, stalk=24, pounce=26, leap=24, tail=22, belly=18, startle=22, sneeze=20, stare=12)
def anim(name, frames, loop):
    def deco(fn): A[name] = (frames, loop, fn); return fn
    return deco

def breathe(p, t, n=1, amp=1.0):
    s = sin(TAU * n * t)
    return add(p, bz=.006 * s * amp, chest=-1.2 * s * amp, head=1.0 * s * amp)

@anim('idle', 48, True)
def _(t):
    p = breathe(STAND, t, 2)
    p = add(p, ts=7 * sin(TAU * t), tsb=5 * sin(TAU * t + .8), tc=2.5 * sin(TAU * 2 * t),
            hy=5 * sin(TAU * t - .6), hr=2.5 * sin(TAU * t))
    p['open'] = blink(t, .30, .36, .82, w=.035)
    p['earRt'] = 16 * bump(t, .55, .63)
    return p

def gait(t, amp, lift, phases, duty):
    d = {}
    for leg, ph in phases.items():
        u = (t + ph) % 1
        if u < duty:
            q = u / duty; y, z, pt = amp * (2 * q - 1), 0, 0
        else:
            q = (u - duty) / (1 - duty); y = amp * (1 - 2 * ease(q)); z = lift * sin(math.pi * q); pt = 34 * sin(math.pi * q) * (1 - q)
        d[leg + 'y'], d[leg + 'z'], d[leg + 'p'] = y, z, pt
    return d

@anim('walk', 16, True)
def _(t):
    p = gait(t, .088, .062, dict(hL=0, fL=.25, hR=.5, fR=.75), .62)
    w = TAU * t
    return P(p, bz=-.012 + .010 * cos(2 * w), br=3.2 * sin(w), by_=0, hipy=5 * sin(w), spiney=-5 * sin(w), spine=1.5 * sin(2 * w),
             head=2.5 * sin(2 * w + .8), hr=-3 * sin(w), neck=3, ts=7 * sin(w - .9), tsb=6 * sin(w), tc=2 * sin(2 * w - 1), tb=4)

@anim('run', 10, True)
def _(t):
    p = gait(t, .185, .115, dict(hL=.02, hR=.12, fL=.52, fR=.62), .42)
    w = TAU * t
    flex = sin(w + .5)
    return P(p, bz=.028 + .045 * sin(2 * w - .4) * .5 + .03 * flex, bp=6 * sin(w - .5), spine=10 * flex, hips=-13 * flex, chest=3 * flex,
             neck=9 - 5 * flex, head=-10 - 3 * flex, tb=-26 + 10 * sin(w - .8), tbend=.55, tc=6 * sin(w - 1.8), earp=20)

@anim('sit', 10, False)
def _(t):
    p = mix(STAND, SIT, ease(t))
    return add(p, bz=-.02 * bump(t, .5, 1), head=7 * bump(t, 0, .8))

@anim('sit_loop', 48, True)
def _(t):
    p = breathe(SIT, t, 2)
    p = add(p, hy=9 * sin(TAU * t), hr=4 * sin(TAU * t + 1), ts=4 * sin(TAU * t))
    p['tsb'] = SIT['tsb'] + 6 * sin(TAU * t - 1); p['tc'] = 3.5 * max(0, sin(TAU * 2 * t))
    p['open'] = blink(t, .22, .70, w=.035); p['earLt'] = 16 * bump(t, .42, .5)
    return p

@anim('load', 24, True)
def _(t):
    p = breathe(SIT, t)
    return add(p, px=.018 * cos(TAU * t), pz=.015 * sin(TAU * t), hy=7 * cos(TAU * t), head=-4 * sin(TAU * t) - 4, hr=3 * cos(TAU * t),
               ts=5 * sin(TAU * t), tc=3 * max(0, sin(TAU * t)))

@anim('lie', 12, False)
def _(t):
    return add(mix(SIT, LIE, ease(t)), head=6 * bump(t, 0, .8))

@anim('lie_loop', 48, True)
def _(t):
    p = add(breathe(LIE, t, 2, .8), hr=3 * sin(TAU * t), hy=5 * sin(TAU * t + .7), ts=3 * sin(TAU * t))
    slow = .55 + .45 * cos(TAU * t)
    p['open'] = max(.10, min(1, .22 + slow)) * blink(t, .5, w=.12)
    return p

@anim('sleep_in', 12, False)
def _(t): return mix(add(LIE, open=-.8 * min(1, t * 2)), SLEEP, ease(t))

@anim('sleep', 48, True)
def _(t):
    s = sin(TAU * t)
    p = add(SLEEP, bz=.010 * s, chest=-1.6 * s, neck=-1.0 * s, spine=1.2 * s)
    p['earLt'] = 13 * bump(t, .62, .70)
    return p

@anim('wake', 22, False)
def _(t):
    yawn = P(BOW, eye=2, mo=1.0, head=-26)
    return keys(t, (0, SLEEP), (.22, P(LIE, open=.4)), (.55, yawn), (.74, P(yawn, mo=.7, tb=26)), (1, STAND))

def tap(t, s):
    o = 'R' if s == 'L' else 'L'; q = 1 if s == 'L' else -1
    up = {'f' + s + 'y': -.215, 'f' + s + 'z': .315, 'f' + s + 'p': -45, 'f' + s + 'x': -.02 * q}
    hit = {'f' + s + 'y': -.250, 'f' + s + 'z': .004, 'f' + s + 'p': 4, 'f' + s + 'x': -.02 * q}
    lean = dict(bx=-.018 * q, br=5 * q, hr=-7 * q)
    return keys(t, (0, STAND), (.34, P(up, **lean, bp=-10, head=5), out), (.52, P(hit, **lean, bp=9, bz=-.035, by=-.02, neck=-5, head=-3), lambda x: x * x),
                (.68, P(hit, **lean, bp=7, bz=-.028, by=-.015, neck=-4, head=-2)), (1, STAND))

@anim('tap_l', 12, False)
def _(t): return tap(t, 'L')
@anim('tap_r', 12, False)
def _(t): return tap(t, 'R')

@anim('both', 14, False)
def _(t):
    slam = feet(P(bz=-.045, bp=12, neck=-6, head=2, open=.5, tb=10), f=(0, -.12, 0))
    return keys(t, (0, STAND), (.38, REAR, out), (.56, slam, lambda x: x * x), (.70, slam), (1, STAND))

@anim('roll', 16, True)
def _(t): return P(BALL, spin=360 * t, rpz=.40)

@anim('dizzy', 48, False)
def _(t):
    tuck = P(STAND, bz=-.03, eye=3, tb=-10, mo=.3, earp=15)
    if t < .34:
        q = t / .34
        p = add(P(mix(STAND, tuck, min(1, q * 4)), **gait(q * 4 % 1, .06, .06, dict(hL=0, fL=.5, hR=.5, fR=0), .5)), ts=16)
        return P(p, yaw=720 * (q * .75 + .25 * out(q)), br=8 * sin(q * 12))
    wob = lambda a: P(tuck, br=a, bx=a * .003, hr=a * .9, tsb=-a)
    p = keys(t, (.34, wob(8)), (.40, wob(-11)), (.46, wob(9)), (.55, FLOP, lambda x: x * x), (.585, add(FLOP, rz=.03, roll=-6)), (.62, FLOP),
             (.86, FLOP), (.94, P(STAND, bz=-.06, open=.3)), (1, STAND))
    if .60 < t < .87:
        w = sin(t * 60)
        p = add(p, hr=5 * w, fLz=.02 * w, fRz=-.02 * w, hLz=.015 * w, tc=4 * w)
    return p

@anim('purr', 40, True)
def _(t):
    w = TAU * t * 2                                                             # two sways while she turns once around
    p = P(STAND, eye=1, br=3 * sin(w), bx=.010 * sin(w), hr=11 * sin(w), hy=9, head=-6, bz=.006 * sin(2 * w),
          ts=9 * sin(w - .8), tc=3 + 1.5 * sin(6 * w), tb=5, earp=7, yaw=-360 * t)
    return P(p, fLz=.030 * max(0, sin(w)), fRz=.030 * max(0, -sin(w)), hLz=.022 * max(0, -sin(w)), hRz=.022 * max(0, sin(w)))

@anim('stretch', 34, False)
def _(t):
    bow = P(BOW, eye=2, mo=.9, head=-24)
    fwd = feet(P(bz=.025, by=-.045, bp=-9, neck=-10, head=-10, tb=-20, tbend=.7, eye=2), f=(0, -.03, 0), h=(0, .10, 0, 24))
    return keys(t, (0, STAND), (.24, bow), (.46, add(bow, tb=8, bz=-.012, bp=2)), (.68, fwd), (.80, fwd), (1, STAND))

@anim('meow', 24, False)
def _(t):
    call = P(STAND, bp=-6, neck=-8, head=-15, tb=8, tc=4, eye=1, mo=1, earp=6, bz=.012)
    p = keys(t, (0, STAND), (.18, P(STAND, head=8, neck=4)), (.34, call, out), (.50, P(call, mo=.75)), (.62, P(call, mo=1)), (.76, P(call, mo=.8)), (1, STAND))
    return add(p, tsb=6 * sin(TAU * 2 * t) * bump(t, 0, 1))

@anim('grab', 16, True)
def _(t):
    w = TAU * t
    p = feet(P(BOW, bz=-.095, bp=15), f=(-.035, -.150, .012, 12), h=(0, .0, 0))
    return add(p, hipy=6 * sin(w), tsb=12 * sin(w - .7), ts=7 * sin(w - 1.4), hr=3 * sin(w), bz=.005 * sin(2 * w))

# ------------------------------------------------------------------ things she does by herself
@anim('groom', 40, True)
def _(t):
    lick = max(0, sin(TAU * 5 * t))                                             # five licks, then a wipe over the ear
    wipe = bump(t, .58, .98)
    p = P(breathe(SIT, t), head=SIT['head'] + 14 - 10 * wipe + 5 * lick * (1 - wipe), hy=8, hr=8 + 12 * wipe, eye=2 if wipe < .15 else 1, mo=0, ts=9 + 4 * sin(TAU * t))
    return P(p, fLx=-.05 + .11 * wipe, fLy=-.20, fLz=.53 + .17 * wipe + .025 * lick * (1 - wipe), fLp=-80)

@anim('scratch', 12, True)
def _(t):
    k = sin(TAU * 2 * t)
    p = P(SIT, bp=-32, bz=-.075, br=-16, bx=-.03, neck=30, head=26, hr=34 + 3 * k, hy=24, eye=2, earLt=14 * k, ts=9)
    return P(p, hLx=.150, hLy=-.36 + .02 * k, hLz=.36 + .05 * k, hLp=-50)

@anim('yawn', 26, False)
def _(t):
    big = P(SIT, head=SIT['head'] - 26, neck=SIT['neck'] - 6, eye=2, mo=1, earp=16, bz=SIT['bz'] + .008)
    return keys(t, (0, SIT), (.16, P(SIT, open=.5, head=SIT['head'] + 4)), (.42, big, out), (.66, P(big, hr=6)), (.82, P(SIT, open=.3)), (1, SIT))

LOAF = feet(P(bz=-.195, bp=-7, neck=9, head=8, spine=4, tbend=.05, tb=-24, drop=42, tsb=34, ts=36), f=(-.045, .075, .02), h=(.02, -.115, 0))
@anim('loaf', 48, True)
def _(t):
    p = add(breathe(LOAF, t, 2, .9), hr=2 * sin(TAU * t), ts=2 * sin(TAU * t))
    p['open'] = .42 * blink(t, .5, w=.16) + .02; p['earRt'] = 14 * bump(t, .2, .28)
    return p

STALK = feet(P(bz=-.125, bp=9, by=-.01, chest=5, neck=-7, head=-9, tb=-24, tbend=.75, earp=-6), f=(-.01, -.075, 0), h=(.01, -.01, 0))
@anim('stalk', 12, True)
def _(t):
    w = TAU * t
    return P(STALK, hipy=13 * sin(w), bx=.012 * sin(w), br=4 * sin(w), tsb=-15 * sin(w), ts=8 * sin(w - 1), hLz=.018 * max(0, sin(w)), hRz=.018 * max(0, -sin(w)))

@anim('pounce', 16, False)
def _(t):
    fly = feet(P(bz=.08, rz=.09, bp=-20, spine=-6, neck=2, head=8, hips=10, tb=-14, tbend=.8, earp=14), f=(-.01, -.21, .13, -25), h=(0, .16, .05, 40))
    land = feet(P(bz=-.07, bp=17, neck=-14, head=-4, tb=16, tbend=.8), f=(-.035, -.15, 0), h=(0, -.03, 0))
    return keys(t, (0, STALK), (.16, P(STALK, bz=-.15)), (.46, fly, out), (.70, land, lambda x: x * x), (.84, land), (1, STAND))

@anim('leap', 20, False)
def _(t):
    air = feet(P(rz=.17, bz=.09, by=.06, bp=-50, neck=8, head=12, tb=-26, tbend=.45, earp=8), f=(.015, -.10, .52, -50), h=(0, .05, .04, 38))
    crouch = P(STAND, bz=-.10, bp=-6, head=-14, tb=-12)
    return keys(t, (0, STAND), (.20, crouch), (.46, air, out), (.58, P(air, fLz=.44, fRz=.56)), (.78, P(STAND, bz=-.09, bp=6), lambda x: x * x), (1, STAND))

@anim('tail', 24, True)
def _(t):
    w = TAU * 4 * t
    p = P(gait(t * 4 % 1, .07, .06, dict(hL=0, fL=.5, hR=.5, fR=0), .5), bz=-.03 + .012 * sin(2 * w), hy=48, neck=10, head=6, hr=-10, spiney=22, hipy=-30,
          tbend=.35, tb=-42, tsb=-38, ts=-22 + 5 * sin(w), earp=8)
    return P(p, yaw=360 * t, br=-7)

@anim('belly', 60, False)
def _(t):
    side = P(FLOP, eye=0, mo=0)
    back = feet(P(FLOP, roll=128, rz=.25, rx=-.44, neck=-8, head=4, hr=-34, hy=-8, eye=1, mo=0, tb=-20), f=(.0, -.05, .16, 60), h=(.02, .02, .10, 30))
    p = keys(t, (0, STAND), (.10, LIE), (.22, side, lambda x: x * x), (.32, back), (.74, back), (.84, side), (.93, LIE), (1, STAND))
    if .32 < t < .74:
        w = TAU * (t - .32) / .42 * 3
        p = add(p, roll=7 * sin(w), hr=8 * sin(w + .6), ts=12 * sin(w), fLz=.05 * sin(2 * w), fRz=-.05 * sin(2 * w), hLz=-.035 * sin(2 * w), hRz=.035 * sin(2 * w))
    return p

@anim('startle', 26, False)
def _(t):
    arch = feet(P(bz=.150, spine=36, chest=24, hips=-52, neck=-34, head=-8, tb=30, tbend=.75, earp=34), f=(-.02, .075, 0), h=(-.02, -.095, 0))
    p = keys(t, (0, STAND), (.14, P(arch, rz=.15), out), (.26, arch, lambda x: x * x), (.74, arch), (1, STAND))
    return add(p, bx=.006 * sin(t * 95) * bump(t, .2, .8), tc=2 * sin(t * 70) * bump(t, .2, .8))

@anim('sneeze', 22, False)
def _(t):
    up = P(STAND, head=-18, neck=-8, eye=2, mo=.35, earp=10, bz=.01)
    choo = P(STAND, head=26, neck=16, chest=6, eye=2, mo=.25, earp=26, bz=-.045, tb=16)
    return keys(t, (0, STAND), (.22, P(up, head=-9, mo=.2)), (.30, P(up, head=-6)), (.48, up), (.56, choo, out), (.70, choo), (.84, P(STAND, hr=9, eye=2)), (1, STAND))

@anim('stare', 48, True)
def _(t):
    p = breathe(SIT, t, 1, .6)
    return add(p, hr=17 * (ease(t * 5) - ease((t - .75) * 5)), head=-9, ts=0, earLt=10 * bump(t, .4, .47))

# ------------------------------------------------------------------ pose -> bones
def rot(p=0, y=0, r=0):
    """degrees. p: nose down, y: turn left/right, r: roll"""
    return (Matrix.Rotation(math.radians(y), 3, 'Z') @ Matrix.Rotation(math.radians(r), 3, 'Y') @ Matrix.Rotation(math.radians(p), 3, 'X'))

def bones(p):
    """pose dict -> {bone: (offset, rotation, scale)} in cat axes"""
    G = lambda k: get(p, k)
    R = rot(G('spin'), G('yaw'), G('roll'))
    c = Vector((0, 0, G('rpz')))                       # turn about this point instead of the ground
    b = {'root': (c - R @ c + Vector((G('rx'), G('ry'), G('rz'))), R, None),
         'body': (Vector((G('bx'), G('by'), G('bz'))), rot(G('bp'), 0, G('br')), None),
         'hips': (Vector((0, G('hipsy'), G('hipsz'))), rot(G('hips'), G('hipy')), None), 'spine': (None, rot(G('spine'), G('spiney')), None),
         'chest': (None, rot(G('chest')), None), 'neck': (None, rot(G('neck'), G('hy') * .4), None),
         'head': (Vector((0, 0, G('hz'))), rot(G('head'), G('hy') * .6, G('hr')), None)}
    for i in range(6):
        # sway around the tail's own upright axis first, then bend, so a tail lying flat curls along the floor
        up = Matrix.Rotation(math.radians(REST_ANGLE[i]), 3, 'X') @ Vector((0, 0, 1))
        sway = Matrix.Rotation(math.radians((G('ts') if i > 1 or not G('drop') else 0) + (G('tsb') if i == 0 else 0)), 3, up)
        b['tail%d' % (i + 1)] = (None, rot((G('tbend') - 1) * REST_BEND[i] + G('tc') + (G('tb') - G('drop') if i == 0 else G('drop') if i == 2 else 0)) @ sway, None)
    for s, n in ((1, 'L'), (-1, 'R')):
        b['ear.' + n] = (None, rot(-G('earp'), s * G('earp') * .5, s * G('ear%st' % n)), None)
        for k in 'fh':
            q = k + n
            b['ik_%s.%s' % (k, n)] = (Vector((G(q + 'x'), G(q + 'y'), G(q + 'z'))), rot(G(q + 'p')), None)
    hid = (Vector((0, .22, 0)), None, (.01, .01, .01))
    e, mo, op = round(G('eye')), G('mo'), max(G('open'), .06)
    b['eyes'] = (None, None, (1, 1, op)) if e == 0 else hid
    b['pupils'] = (Vector((G('px'), 0, G('pz') * op)), None, (1, 1, op)) if e == 0 else hid
    for i, n in ((1, 'eyes_happy'), (2, 'eyes_shut'), (3, 'eyes_dizzy')):
        b[n] = (None, None, (1, 1, 1)) if e == i else hid
    b['mouth'] = hid if mo > .12 else (None, None, (1, 1, 1))
    b['mouth_open'] = (Vector((0, 0, .012 * (1 - mo))), None, (.55 + .45 * mo, 1, max(.2, mo))) if mo > .12 else hid
    return b

def apply(rig, p):
    for name, (loc, r, sc) in bones(p).items():
        pb = rig.pose.bones[name]
        B = pb.bone.matrix_local.to_3x3()               # bone axes in cat axes
        pb.location = B.inverted() @ loc if loc else (0, 0, 0)
        q = (B.inverted() @ r @ B).to_quaternion() if r else Matrix.Identity(3).to_quaternion()
        if q.dot(pb.rotation_quaternion) < 0: q.negate()
        pb.rotation_quaternion = q
        # face bones point up: their local axes are X, Z(up), -Y
        pb.scale = (sc[0], sc[2], sc[1]) if sc else (1, 1, 1)

def build(rig):
    import bpy
    rig.animation_data_create()
    for name, (n, loop, fn) in A.items():
        act = bpy.data.actions.new(name)
        act.use_fake_user = True
        rig.animation_data.action = act
        for f in range(n):
            pose = fn(f / n if loop else f / (n - 1))
            apply(rig, pose)
            for bone in bones(pose):
                pb = rig.pose.bones[bone]
                pb.keyframe_insert('rotation_quaternion', frame=f)
                if bone in ('root', 'body', 'head', 'hips') or bone[:2] == 'ik' or bone[:3] in ('eye', 'pup', 'mou'): pb.keyframe_insert('location', frame=f)
                if bone[:3] in ('eye', 'pup', 'mou'): pb.keyframe_insert('scale', frame=f)
    rig.animation_data.action = bpy.data.actions['idle']
