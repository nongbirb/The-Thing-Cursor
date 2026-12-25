"""All 32 animations for Ditto (Pokopia style) — volume-preserving jelly squash & stretch,
overlapping crown/arm follow-through, flat lavender puddle sleep, and Pokopia coral-pink smile!
"""
import math
from mathutils import Matrix, Vector

TAU = 2.0 * math.pi
sin, cos = math.sin, math.cos

def ease(t):
    t = min(max(t, 0.0), 1.0)
    return t * t * (3.0 - 2.0 * t)

def out(t):
    t = min(max(t, 0.0), 1.0)
    return 1.0 - (1.0 - t) ** 3

def bump(t, a, b):
    return sin(math.pi * min(max((t - a) / max(b - a, 1e-6), 0.0), 1.0))

DEF = dict(
    bx=0.0, by=0.0, bz=0.0, bp=0.0, byaw=0.0, br=0.0,
    sx=1.0, sy=1.0, sz=1.0,
    hp=0.0, hy=0.0, hr=0.0,
    crp=0.0, crr=0.0,
    aLp=0.0, aLy=0.0, aLr=0.0,
    aRp=0.0, aRy=0.0, aRr=0.0,
    eye='def',       # 'def', 'happy', 'shut', 'dizzy'
    mouth='def',     # 'def', 'happy' (Pokopia coral-pink smile!)
)

def P(base=None, **kw):
    d = dict(base or {}); d.update(kw); return d

def add(a, **kw):
    d = dict(a)
    for k, v in kw.items(): d[k] = d.get(k, DEF.get(k, 0.0)) + v
    return d

def get(p, k): return p.get(k, DEF[k])

def mix(a, b, t):
    out_d = {}
    for k in set(a) | set(b):
        if k in ('eye', 'mouth'):
            out_d[k] = get(a, k) if t < 0.5 else get(b, k)
        else:
            out_d[k] = get(a, k) + (get(b, k) - get(a, k)) * t
    return out_d

def keys(t, *ks):
    if t <= ks[0][0]: return ks[0][1]
    for a, b in zip(ks, ks[1:]):
        if t <= b[0]:
            ef = b[2] if len(b) > 2 else ease
            return mix(a[1], b[1], ef((t - a[0]) / max(b[0] - a[0], 1e-6)))
    return ks[-1][1]

STAND  = P()
SIT    = P(sx=1.10, sy=1.08, sz=0.86)
PUDDLE = P(sx=1.28, sy=1.24, sz=0.62, hp=10, aLr=-18, aRr=18, eye='shut')
SLEEP  = P(PUDDLE, sx=1.32, sy=1.28, sz=0.56, hr=6, eye='shut')

A = {}
FPS = dict(
    idle=12, walk=24, run=24, sit=24, sit_loop=12, load=20, lie=20, lie_loop=10,
    sleep_in=18, sleep=12, wake=20, tap_l=30, tap_r=30, both=28, roll=30, dizzy=24,
    purr=16, stretch=20, meow=22, grab=18, groom=16, scratch=24, yawn=16, loaf=10,
    stalk=24, pounce=26, leap=24, tail=22, belly=18, startle=22, sneeze=20, stare=12
)

def anim(name, frames, loop):
    def deco(fn): A[name] = (frames, loop, fn); return fn
    return deco

def jiggle(p, t, n=1, amp=1.0):
    s = sin(TAU * n * t)
    lag = sin(TAU * n * t - 0.8)
    return add(p, sz=0.04 * s * amp, sx=-0.022 * s * amp, sy=-0.022 * s * amp,
               crr=7 * lag * amp, aLr=6 * lag * amp, aRr=-6 * lag * amp)

@anim('idle', 48, True)
def _(t):
    p = jiggle(STAND, t, 2, 0.9)
    # Cheerful little Pokopia wave & smile!
    wave = bump(t, 0.25, 0.58)
    p = add(p, hy=10 * sin(TAU * t), hr=5 * sin(TAU * t + 0.5),
            aLr=24 * wave * sin(t * 28), aRr=-10 * wave)
    if 0.28 < t < 0.56: p['mouth'] = 'happy'
    return p

@anim('walk', 16, True)
def _(t):
    # Squishy inchworm-jelly scoot with overlapping crown lag!
    w = TAU * t
    sq = sin(w)
    lag = sin(w - 0.9)
    return P(
        bz=0.045 * max(0.0, sin(w)),
        sx=1.0 - 0.10 * sq, sy=1.0 + 0.12 * sq, sz=1.0 + 0.10 * sq,
        bp=8 * cos(w), br=7 * sin(w),
        hp=-6 * lag, crr=14 * lag, crp=-10 * cos(w - 0.7),
        aLr=18 * sin(w), aRr=18 * sin(w),
        mouth='def'
    )

@anim('run', 12, True)
def _(t):
    # Bouncy Pokopia jelly hop-dash! Dramatic volume-preserving squash-and-stretch!
    w = TAU * t
    air = max(0.0, sin(w))
    st = sin(w)
    lag = sin(w - 0.85)
    return P(
        bz=0.20 * (air ** 0.85),
        sx=1.0 - 0.16 * st, sy=1.0 - 0.12 * st, sz=1.0 + 0.22 * st,
        bp=12 * cos(w) + 6,
        hp=-8 * lag, crp=-16 * lag, crr=10 * cos(w),
        aLr=28 * st, aRr=-28 * st, aLp=-18 * air, aRp=-18 * air,
        mouth='happy'
    )

@anim('sit', 10, False)
def _(t): return mix(STAND, SIT, ease(t))

@anim('sit_loop', 48, True)
def _(t):
    p = jiggle(SIT, t, 2, 0.8)
    if 0.40 < t < 0.75: p['mouth'] = 'happy'
    return add(p, hr=6 * sin(TAU * t), hy=8 * sin(TAU * t - 0.6))

@anim('load', 24, True)
def _(t):
    w = TAU * t
    return P(SIT, hr=12 * sin(w), hp=8 * cos(w), crr=18 * sin(w - 0.8), crp=12 * cos(w - 0.8),
             aLr=16 * sin(w), aRr=-16 * cos(w))

@anim('lie', 12, False)
def _(t): return mix(SIT, PUDDLE, ease(t))

@anim('lie_loop', 48, True)
def _(t):
    p = jiggle(PUDDLE, t, 2, 0.7)
    p['eye'] = 'def' if (0.15 < t < 0.40) else 'shut'
    return p

@anim('sleep_in', 12, False)
def _(t): return mix(PUDDLE, SLEEP, ease(t))

@anim('sleep', 48, True)
def _(t):
    # Melted flat lavender jelly puddle breathing softly!
    s = sin(TAU * t)
    return add(SLEEP, sx=0.05 * s, sy=0.05 * s, sz=-0.04 * s)

@anim('wake', 22, False)
def _(t):
    pop = P(STAND, bz=0.14, sx=0.86, sy=0.88, sz=1.22, aLr=30, aRr=-30, mouth='happy')
    return keys(t, (0, SLEEP), (0.30, SIT), (0.60, pop, out), (0.82, P(SIT, mouth='happy')), (1.0, STAND))

def tap(t, s):
    slap = P(STAND, bx=0.05 * s, bp=10, byaw=-16 * s, sx=0.94, sz=1.08,
             aLr=(34 if s > 0 else -10), aRr=(-34 if s < 0 else 10),
             aLp=(-26 if s > 0 else 0), aRp=(-26 if s < 0 else 0), mouth='happy')
    return keys(t, (0, STAND), (0.26, P(SIT, byaw=10*s)), (0.54, slap, out), (0.78, slap), (1.0, STAND))

@anim('tap_l', 16, False)
def _(t): return tap(t, 1)

@anim('tap_r', 16, False)
def _(t): return tap(t, -1)

@anim('both', 18, False)
def _(t):
    hug = P(STAND, bz=0.14, bp=12, sx=0.90, sz=1.14, aLp=-36, aRp=-36, aLr=26, aRr=-26, mouth='happy')
    return keys(t, (0, STAND), (0.24, P(SIT, sz=0.78, sx=1.18)), (0.52, hug, out), (0.76, hug), (1.0, STAND))

@anim('roll', 24, False)
def _(t):
    # Centered jelly somersault roll! Pivots around Ditto's center (z=0.40) so it stays cleanly on the floor!
    a = ease(t)
    ang = TAU * a
    return P(STAND, bx=-0.40 * sin(ang), bz=0.40 * (1.0 - cos(ang)) + 0.08 * sin(math.pi * a),
             br=360.0 * a, sx=0.96, sz=1.04, mouth='happy')

@anim('dizzy', 44, False)
def _(t):
    wob = P(STAND, br=22 * sin(t * 28), crr=26 * sin(t * 28 - 0.7), sx=1.0 + 0.12 * sin(t * 24), sz=1.0 - 0.10 * sin(t * 24), eye='dizzy')
    splat = P(SLEEP, sx=1.38, sy=1.32, sz=0.52, eye='dizzy')
    return keys(t, (0, STAND), (0.14, wob), (0.50, wob), (0.68, splat), (0.86, splat), (1.0, STAND))

@anim('purr', 24, True)
def _(t):
    # SUPER happy Pokopia bouncy jelly dance with wide coral-pink smile!
    w = TAU * t
    return P(STAND, bz=0.05 * abs(sin(w)), sx=1.06 + 0.08 * sin(2*w), sy=1.04 + 0.06 * sin(2*w), sz=0.94 - 0.08 * sin(2*w),
             br=9 * sin(w), crr=16 * sin(w - 0.6), aLr=26 * sin(w) + 12, aRr=26 * sin(w) - 12,
             eye='happy', mouth='happy')

@anim('stretch', 36, False)
def _(t):
    tall = P(STAND, sx=0.78, sy=0.80, sz=1.34, aLr=34, aRr=-34, crp=-12, mouth='happy')
    return keys(t, (0, STAND), (0.30, tall), (0.68, tall), (1.0, STAND))

@anim('meow', 22, False)
def _(t):
    # Pokopia cheerful wave + wide coral-pink smile!
    hi = P(STAND, bz=0.08, sx=0.92, sz=1.12, aLr=38, aRr=-24, crr=-10, mouth='happy')
    return keys(t, (0, STAND), (0.22, P(SIT, sz=0.84, sx=1.12)), (0.46, hi, out), (0.76, hi), (1.0, STAND))

@anim('grab', 18, True)
def _(t):
    w = TAU * t
    return P(STAND, bp=14, sx=1.04 + 0.05*sin(w), sz=0.96 - 0.05*sin(w), aLp=-36, aRp=-36, aLr=16*sin(w), aRr=-16*sin(w), mouth='happy')

@anim('groom', 32, True)
def _(t):
    # Wiggling side-to-side shining its squishy lavender gel!
    w = TAU * t
    return P(SIT, br=12 * sin(w), crr=20 * sin(w - 0.8), aLr=18 * sin(2*w), aRr=-18 * sin(2*w), eye='happy', mouth='happy')

@anim('scratch', 28, False)
def _(t):
    sc = P(STAND, br=-10, hr=12, aLr=34 + 14 * sin(t * 36), eye='happy')
    return keys(t, (0, STAND), (0.22, sc), (0.78, sc), (1.0, STAND))

@anim('yawn', 32, False)
def _(t):
    yn = P(SIT, sx=0.92, sz=1.12, hp=-10, eye='shut', mouth='happy')
    return keys(t, (0, SIT), (0.28, yn), (0.72, yn), (1.0, SIT))

@anim('loaf', 48, True)
def _(t):
    s = sin(TAU * t)
    return add(PUDDLE, sx=0.04 * s, sy=0.04 * s, sz=-0.03 * s, eye='def', mouth='def')

@anim('stalk', 16, True)
def _(t):
    # Squished flat jelly coil ready to spring!
    w = TAU * t
    return P(SIT, sx=1.20 + 0.05*sin(w), sy=1.16, sz=0.74, bp=10, br=8 * sin(w), crr=16 * sin(w - 0.6))

@anim('pounce', 20, False)
def _(t):
    fly = P(STAND, bz=0.26, bp=18, sx=0.84, sy=0.88, sz=1.24, aLp=-24, aRp=-24, mouth='happy')
    land = P(PUDDLE, sz=0.68, sx=1.24, mouth='happy')
    return keys(t, (0, SIT), (0.18, P(SIT, sz=0.72, sx=1.22)), (0.48, fly, out), (0.80, land), (1.0, STAND))

@anim('leap', 22, False)
def _(t):
    apex = P(STAND, bz=0.34, sx=0.82, sy=0.84, sz=1.28, aLr=34, aRr=-34, mouth='happy')
    return keys(t, (0, STAND), (0.18, P(SIT, sz=0.74, sx=1.20)), (0.50, apex, out), (0.82, P(SIT, sz=0.84, sx=1.12)), (1.0, STAND))

@anim('tail', 24, True)
def _(t):
    # Joyful spinning lavender jelly swirl!
    w = TAU * t
    return P(STAND, byaw=360.0 * t, bz=0.05 * abs(sin(2*w)), sx=1.06, sz=0.94, aLr=28, aRr=-28, mouth='happy')

@anim('belly', 36, False)
def _(t):
    flop = P(STAND, bz=0.06, bp=-72, sx=1.14, sz=0.86, aLr=24*sin(t*22), aRr=-24*sin(t*22), eye='happy', mouth='happy')
    return keys(t, (0, STAND), (0.24, flop), (0.76, flop), (1.0, STAND))

@anim('startle', 26, False)
def _(t):
    # Classic cartoon tall jelly stretch spike -> bounce!
    spike = P(STAND, bz=0.22, sx=0.76, sy=0.78, sz=1.36, aLr=38, aRr=-38, eye='dizzy')
    squish = P(SIT, sx=1.22, sy=1.18, sz=0.74, eye='dizzy')
    return keys(t, (0, STAND), (0.16, spike, out), (0.42, squish), (0.68, P(STAND, sz=1.08, sx=0.94)), (1.0, STAND))

@anim('sneeze', 22, False)
def _(t):
    up = P(STAND, sx=0.88, sz=1.16, hp=-14, eye='shut')
    choo = P(PUDDLE, sx=1.26, sy=1.20, sz=0.68, bp=14, aLr=-24, aRr=24, eye='dizzy', mouth='happy')
    return keys(t, (0, STAND), (0.38, up), (0.56, choo, out), (0.76, choo), (1.0, STAND))

@anim('stare', 48, True)
def _(t):
    # Deadpan Pokopia stare slowly tilting head side-to-side (`• ‿ •`)
    tilt = 15.0 * (ease(min(max((t - 0.15) / 0.20, 0.0), 1.0)) - ease(min(max((t - 0.65) / 0.20, 0.0), 1.0)))
    return add(jiggle(STAND, t, 1, 0.5), hr=tilt, crr=tilt * 0.7)

# ------------------------------------------------------------------ pose -> bones
def rot(p=0.0, y=0.0, r=0.0):
    return (Matrix.Rotation(math.radians(y), 3, 'Z') @
            Matrix.Rotation(math.radians(r), 3, 'Y') @
            Matrix.Rotation(math.radians(p), 3, 'X'))

def bones(p):
    G = lambda k: get(p, k)
    eye = G('eye')
    mouth = G('mouth')
    hid = (None, None, (0.0001, 0.0001, 0.0001))

    b = {
        'root':  (Vector((G('bx'), G('by'), G('bz'))), rot(G('bp'), G('byaw'), G('br')), (G('sx'), G('sy'), G('sz'))),
        'body':  (None, None, None),
        'head':  (None, rot(G('hp'), G('hy'), G('hr')), None),
        'crown': (None, rot(G('crp'), 0, G('crr')), None),
        'arm.L': (None, rot(G('aLp'), G('aLy'), G('aLr')), None),
        'arm.R': (None, rot(G('aRp'), G('aRy'), G('aRr')), None),
    }
    for ek in ('def', 'happy', 'shut', 'dizzy'):
        b['eyes_' + ek] = (None, None, (1, 1, 1)) if eye == ek else hid
    b['mouth_def']   = (None, None, (1, 1, 1)) if mouth == 'def' else hid
    b['mouth_happy'] = (None, None, (1, 1, 1)) if mouth == 'happy' else hid
    return b

def apply(rig, p):
    for name, (loc, r, sc) in bones(p).items():
        if name not in rig.pose.bones: continue
        pb = rig.pose.bones[name]
        B = pb.bone.matrix_local.to_3x3()
        pb.location = B.inverted() @ loc if loc else (0, 0, 0)
        q = (B.inverted() @ r @ B).to_quaternion() if r else Matrix.Identity(3).to_quaternion()
        if q.dot(pb.rotation_quaternion) < 0: q.negate()
        pb.rotation_quaternion = q
        pb.scale = (sc[0], sc[2], sc[1]) if sc else (1, 1, 1)
