"""All 32 animations for Rowlet (Mokuroh) — unique round-owl movement & expressions!
- Walk: plump bouncy owl waddle with tiny balancing folded wings & bobbing leaf tail
- Run / Chase / Leap / Pounce: full owl FLIGHT! Wings unfold revealing emerald-green inner feathers,
  feet tuck back under belly, lively smooth wingbeats with body lift & follow-through
- Stare: iconic 180-degree owl head swivel around the spherical body!
- Loaf / Sleep / Lie: tucked round photosynthesis orb ('︶ ︶' eyes), gently dozing
- Stalk / Pounce / Both: adorable battle glare + flapping dive
- Meow / Yawn: open-beak hoot with cheerful wing puff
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
    bsx=1.0, bsy=1.0, bsz=1.0,
    hp=0.0, hy=0.0, hr=0.0,
    fly=0,           # 0 = folded wings, 1 = spread emerald-green flying wings!
    wLp=0.0, wLy=0.0, wLr=0.0,
    wRp=0.0, wRy=0.0, wRr=0.0,
    fLy=0.0, fLz=0.0, fLp=0.0,
    fRy=0.0, fRz=0.0, fRp=0.0,
    tp=0.0, ty=0.0,
    bowp=0.0,
    eye='def',       # 'def', 'happy', 'shut', 'glare', 'dizzy'
    mouth='beak',    # 'beak', 'open'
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
        if k in ('eye', 'mouth', 'fly'):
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

STAND = P()
SIT   = P(bz=-0.042, bsx=1.05, bsy=1.05, bsz=0.93, fLp=-18, fRp=-18, fLz=0.02, fRz=0.02, tp=12)
LOAF  = P(bz=-0.075, bsx=1.10, bsy=1.08, bsz=0.88, fLp=-48, fRp=-48, fLy=0.06, fRy=0.06, fLz=0.06, fRz=0.06, tp=18, eye='shut')
SLEEP = P(LOAF, bz=-0.088, bp=8, hp=10, hr=8, eye='shut')
FLY_BASE = P(bz=0.22, bp=14, hp=-12, fly=1, fLp=55, fRp=55, fLy=0.05, fRy=0.05, fLz=0.06, fRz=0.06, tp=-12)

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

def breathe(p, t, n=1, amp=1.0):
    s = sin(TAU * n * t)
    return add(p, bz=0.008 * s * amp, bsz=0.018 * s * amp, bsx=-0.010 * s * amp, tp=4 * s * amp)

@anim('idle', 48, True)
def _(t):
    p = breathe(STAND, t, 2)
    # Curious owl head tilt & tiny blink!
    p = add(p, hy=14 * sin(TAU * t), hr=8 * sin(TAU * t + 0.6), wLr=3 * sin(TAU * 2 * t), wRr=-3 * sin(TAU * 2 * t))
    if 0.32 < t < 0.38 or 0.78 < t < 0.83: p['eye'] = 'shut'
    return p

@anim('walk', 16, True)
def _(t):
    # Plump adorable owl waddle! Alternating webbed feet + side-to-side orb rock + balancing wings
    w = TAU * t
    l_up = max(0.0, sin(w)); r_up = max(0.0, -sin(w))
    return P(
        bz=0.024 * abs(sin(w)),
        br=9.5 * cos(w), byaw=6.5 * sin(w), bp=5 + 3 * cos(2 * w),
        bsz=1.0 + 0.03 * abs(sin(w)), bsx=1.0 - 0.02 * abs(sin(w)),
        hr=-5 * cos(w), hy=-4 * sin(w),
        fLy=-0.065 * cos(w), fLz=0.058 * l_up, fLp=-28 * l_up,
        fRy= 0.065 * cos(w), fRz=0.058 * r_up, fRp=-28 * r_up,
        wLr=14 + 10 * abs(sin(w)), wRr=-14 - 10 * abs(sin(w)),
        tp=8 * sin(2 * w), ty=12 * cos(w)
    )

@anim('run', 12, True)
def _(t):
    # ICONIC OWL FLIGHT RUN!! Wings spread wide showing emerald-green inner feathers, lively smooth beats!
    w = TAU * t
    flap = sin(w)
    lift = -cos(w)   # lags wing downstroke by 90 deg for real aerodynamic follow-through!
    return P(
        FLY_BASE,
        bz=0.22 + 0.065 * lift,
        bp=16 + 5 * lift,
        hp=-14 - 4 * lift,
        bsz=1.0 + 0.04 * lift, bsx=1.0 - 0.03 * lift,
        wLr=26 * flap + 6, wRr=-26 * flap - 6,
        wLp=-14 * cos(w), wRp=-14 * cos(w),
        wLy=-10 * flap, wRy=10 * flap,
        tp=-14 - 10 * lift,
        fLp=58 + 8 * lift, fRp=58 + 8 * lift,
    )

@anim('sit', 10, False)
def _(t):
    return mix(STAND, SIT, ease(t))

@anim('sit_loop', 48, True)
def _(t):
    p = breathe(SIT, t, 2)
    p = add(p, hr=7 * sin(TAU * t), hy=10 * sin(TAU * t - 0.5))
    if 0.45 < t < 0.51: p['eye'] = 'shut'
    return p

@anim('load', 24, True)
def _(t):
    # Cute inquisitive owl head-bobbing circle while Windows loads!
    w = TAU * t
    return add(breathe(SIT, t), hy=16 * cos(w), hr=10 * sin(w), hp=-6 * sin(w))

@anim('lie', 12, False)
def _(t):
    return mix(SIT, LOAF, ease(t))

@anim('lie_loop', 48, True)
def _(t):
    p = breathe(LOAF, t, 2, 0.8)
    p['eye'] = 'def' if (0.15 < t < 0.35) else 'shut'
    return add(p, hr=4 * sin(TAU * t))

@anim('sleep_in', 12, False)
def _(t):
    return mix(LOAF, SLEEP, ease(t))

@anim('sleep', 48, True)
def _(t):
    # Peaceful round photosynthesis owl orb gently breathing!
    s = sin(TAU * t)
    return add(SLEEP, bz=0.012 * s, bsz=0.032 * s, bsx=-0.018 * s, bsy=-0.018 * s, hp=3 * s)

@anim('wake', 22, False)
def _(t):
    puff = P(STAND, bz=0.04, bsx=1.10, bsz=0.92, fly=1, wLr=22, wRr=-22, eye='happy', mouth='open', hp=-10)
    return keys(t, (0, SLEEP), (0.30, LOAF), (0.62, puff), (0.82, P(STAND, eye='happy')), (1.0, STAND))

def tap(t, s):
    # Quick cute wing-slap toward cursor!
    reach = P(STAND, bz=0.06, bp=10, byaw=-18 * s, fly=1,
              wLr=(32 if s > 0 else 8), wRr=(-32 if s < 0 else -8),
              wLy=(-24 if s > 0 else 0), wRy=(24 if s < 0 else 0),
              eye='glare')
    return keys(t, (0, STAND), (0.28, P(STAND, bz=-0.03, bsz=0.93, byaw=10*s)), (0.55, reach, out), (0.78, reach), (1.0, STAND))

@anim('tap_l', 16, False)
def _(t): return tap(t, 1)

@anim('tap_r', 16, False)
def _(t): return tap(t, -1)

@anim('both', 18, False)
def _(t):
    clap = P(STAND, bz=0.14, bp=12, fly=1, wLr=18, wRr=-18, wLy=-28, wRy=28, eye='glare', mouth='open')
    return keys(t, (0, STAND), (0.24, P(SIT, bsz=0.88, bsx=1.08)), (0.52, clap, out), (0.75, clap), (1.0, STAND))

@anim('roll', 24, False)
def _(t):
    # Adorable centered owl barrel roll! Pivots around orb center (z=0.46) so Rowlet rolls smoothly on the floor!
    a = ease(t)
    ang = TAU * a
    return P(STAND, bx=-0.46 * sin(ang), bz=0.46 * (1.0 - cos(ang)) + 0.06 * sin(math.pi * a),
             br=360.0 * a, bsx=1.04, bsz=0.96, eye='happy')

@anim('dizzy', 44, False)
def _(t):
    # Wobbling stunned owl orb + fluttering wings -> plop!
    wob = P(STAND, bz=0.04, br=22 * sin(t * 28), byaw=16 * cos(t * 24), fly=1, wLr=20 * sin(t * 32), wRr=-20 * sin(t * 32), eye='dizzy', mouth='open')
    plop = P(LOAF, br=38, bz=-0.04, eye='dizzy')
    return keys(t, (0, STAND), (0.15, wob), (0.52, wob), (0.70, plop), (0.86, plop), (1.0, STAND))

@anim('purr', 24, True)
def _(t):
    # Happy vibrating puffy owl orb with '^ ^' eyes & happy little wing flutters!
    w = TAU * t
    return P(SIT, bz=-0.03 + 0.025 * abs(sin(w)), bsx=1.08 + 0.03 * sin(2*w), bsz=0.94 - 0.03 * sin(2*w),
             br=6 * sin(w), wLr=16 + 10 * sin(2*w), wRr=-16 - 10 * sin(2*w), eye='happy', mouth='beak')

@anim('stretch', 36, False)
def _(t):
    # Big puff-up wing stretch!
    big = P(STAND, bz=0.08, bsx=0.92, bsz=1.12, fly=1, wLr=38, wRr=-38, hp=-14, eye='shut')
    return keys(t, (0, STAND), (0.28, big), (0.68, big), (1.0, STAND))

@anim('meow', 22, False)
def _(t):
    # Classic Rowlet open-beak HOOT! Head tips up, chest puffs, little happy wing lift!
    hoot = P(STAND, bz=0.045, bsz=1.08, bsx=0.95, hp=-18, mouth='open', eye='happy', wLr=18, wRr=-18, tp=16)
    return keys(t, (0, STAND), (0.22, P(SIT, hp=6)), (0.44, hoot, out), (0.74, hoot), (1.0, STAND))

@anim('grab', 18, True)
def _(t):
    # Hovering & grabbing toy with curled orange talons!
    w = TAU * t
    return P(FLY_BASE, bz=0.14 + 0.035 * sin(w), bp=20, wLr=22 * sin(w), wRr=-22 * sin(w),
             fLp=20 + 18 * sin(w), fRp=20 - 18 * sin(w), eye='glare')

@anim('groom', 32, True)
def _(t):
    # Cute owl preening its emerald-green leaf bow tie!
    w = TAU * t
    return P(SIT, hp=18 + 6 * sin(2 * w), hy=14 * sin(w), hr=8 * sin(w), eye='happy', bowp=10 * sin(2 * w))

@anim('scratch', 28, False)
def _(t):
    # Balancing on right foot while scratching cheek with left orange foot!
    sc = P(STAND, br=-14, hy=18, hr=12, fLz=0.20, fLy=-0.10, fLp=-40 + 18 * sin(t * 36), eye='shut')
    return keys(t, (0, STAND), (0.22, sc), (0.78, sc), (1.0, STAND))

@anim('yawn', 32, False)
def _(t):
    yn = P(LOAF, bz=-0.05, bsz=1.06, bsx=0.96, hp=-16, eye='shut', mouth='open')
    return keys(t, (0, LOAF), (0.26, yn), (0.72, yn), (1.0, LOAF))

@anim('loaf', 48, True)
def _(t):
    # Peak Rowlet orb photosynthesis!
    s = sin(TAU * t)
    return add(LOAF, bz=0.008 * s, bsz=0.022 * s, bsx=-0.012 * s)

@anim('stalk', 16, True)
def _(t):
    # Low focused battle-glare crouch wiggling before swooping!
    w = TAU * t
    return P(SIT, bz=-0.05, bp=14, hp=-12, br=6 * sin(w), ty=18 * sin(w), eye='glare')

@anim('pounce', 20, False)
def _(t):
    # Swooping owl dive!
    dive = P(FLY_BASE, bz=0.28, bp=24, hp=-20, wLr=30, wRr=-30, eye='glare')
    land = P(SIT, bz=-0.04, bsz=0.90, bsx=1.08, bp=8, eye='glare')
    return keys(t, (0, SIT), (0.18, P(SIT, bz=-0.06, bsz=0.88)), (0.48, dive, out), (0.80, land), (1.0, STAND))

@anim('leap', 22, False)
def _(t):
    # Joyful fluttering upward owl hop with emerald wings wide!
    apex = P(FLY_BASE, bz=0.38, bp=-8, hp=-8, wLr=34, wRr=-34, eye='happy', mouth='open')
    return keys(t, (0, STAND), (0.18, P(SIT, bz=-0.05, bsz=0.88)), (0.50, apex, out), (0.82, P(SIT, bz=-0.02)), (1.0, STAND))

@anim('tail', 24, True)
def _(t):
    # Spinning playfully trying to peck its own green leaf tail!
    w = TAU * t
    return P(STAND, byaw=360.0 * t, bz=0.05 * abs(sin(2 * w)), br=10 * sin(2 * w), hy=45, fly=1, wLr=18 * sin(2*w), wRr=-18 * sin(2*w), eye='happy')

@anim('belly', 36, False)
def _(t):
    # Flopping backward onto round back kicking cute orange feet in the air!
    back = P(STAND, bz=0.08, bp=-82, hp=14, fLp=-30 + 20 * sin(t * 24), fRp=-30 - 20 * sin(t * 24), eye='happy')
    return keys(t, (0, STAND), (0.24, back), (0.76, back), (1.0, STAND))

@anim('startle', 26, False)
def _(t):
    # Startled puff-up hop with wings flared & beak wide open!
    pop = P(STAND, bz=0.22, bsx=1.06, bsz=1.06, fly=1, wLr=36, wRr=-36, eye='dizzy', mouth='open')
    return keys(t, (0, STAND), (0.16, pop, out), (0.42, P(STAND, bz=0.06, fly=1, wLr=26, wRr=-26, eye='dizzy', mouth='open')), (0.75, P(STAND, eye='dizzy')), (1.0, STAND))

@anim('sneeze', 22, False)
def _(t):
    # Cute wind-up -> feather-puff sneeze!
    up = P(STAND, bz=0.04, bsz=1.08, hp=-18, eye='shut', mouth='open')
    choo = P(STAND, bz=-0.04, bsx=1.10, bsz=0.88, bp=14, hp=16, fly=1, wLr=26, wRr=-26, eye='dizzy', mouth='open')
    return keys(t, (0, STAND), (0.38, up), (0.56, choo, out), (0.76, choo), (1.0, STAND))

@anim('stare', 48, True)
def _(t):
    # ROWLET'S SIGNATURE 180-DEGREE OWL HEAD TURN!!
    # Smoothly swivels head ~172 deg right around the spherical orb, stares curiously, then swivels smoothly back!
    turn = ease(min(max((t - 0.12) / 0.24, 0.0), 1.0)) - ease(min(max((t - 0.66) / 0.24, 0.0), 1.0))
    tilt = 12.0 * bump(t, 0.34, 0.68)
    return add(breathe(SIT, t, 1, 0.6), hy=172.0 * turn, hr=tilt, hp=-4.0 * turn)

# ------------------------------------------------------------------ pose -> bones
def rot(p=0.0, y=0.0, r=0.0):
    return (Matrix.Rotation(math.radians(y), 3, 'Z') @
            Matrix.Rotation(math.radians(r), 3, 'Y') @
            Matrix.Rotation(math.radians(p), 3, 'X'))

def bones(p):
    G = lambda k: get(p, k)
    fly = int(round(G('fly')))
    eye = G('eye')
    mouth = G('mouth')
    hid = (None, None, (0.0001, 0.0001, 0.0001))

    b = {
        'root': (Vector((G('bx'), G('by'), G('bz'))), rot(G('bp'), G('byaw'), G('br')), (G('bsx'), G('bsy'), G('bsz'))),
        'body': (None, None, None),
        'head': (None, rot(G('hp'), G('hy'), G('hr')), None),
        'bow':  (None, rot(G('bowp'), 0, 0), None),
        'tail': (None, rot(G('tp'), G('ty'), 0), None),
        'foot.L': (Vector((0, G('fLy'), G('fLz'))), rot(G('fLp'), 0, 0), None),
        'foot.R': (Vector((0, G('fRy'), G('fRz'))), rot(G('fRp'), 0, 0), None),
    }
    # Folded vs spread flying wings (zero location jump -> 0.000 smoothness hop!)
    if fly:
        b['wing_fold.L'] = hid
        b['wing_fold.R'] = hid
        b['wing_fly.L']  = (None, rot(G('wLp'), G('wLy'), G('wLr')), (1, 1, 1))
        b['wing_fly.R']  = (None, rot(G('wRp'), G('wRy'), G('wRr')), (1, 1, 1))
    else:
        b['wing_fold.L'] = (None, rot(0, 0, G('wLr') * 0.4), (1, 1, 1))
        b['wing_fold.R'] = (None, rot(0, 0, G('wRr') * 0.4), (1, 1, 1))
        b['wing_fly.L']  = hid
        b['wing_fly.R']  = hid

    for ek in ('def', 'happy', 'shut', 'glare', 'dizzy'):
        b['eyes_' + ek] = (None, None, (1, 1, 1)) if eye == ek else hid
    b['mouth_beak'] = (None, None, (1, 1, 1)) if mouth == 'beak' else hid
    b['mouth_open'] = (None, None, (1, 1, 1)) if mouth == 'open' else hid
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
