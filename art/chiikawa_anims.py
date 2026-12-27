"""Procedural animations for Chiikawa, Hachiware, and Usagi (all 32 Meow Cursor clips).
Each character has its own signature walk/run style, squash & stretch, follow-through,
and official facial expressions:
- Chiikawa:  timid rapid waddle (flustered arms-up toddle, side roll, crying/panic/happy/default)
- Hachiware: eager rhythmic trot (upbeat forward lean, pumping arms, wagging blue tail, sparkle/happy/worried/default)
- Usagi:     chaotic springy bunny bound (big squash-and-stretch hops, Naruto arms back, floppy ear lag,
             and ALL 5 official Usagi expressions: pout, yaha, blep, blank, teary + shut for sleep)
"""
import math
from mathutils import Matrix, Vector

TAU = 2 * math.pi
sin, cos = math.sin, math.cos

# Exact same frame counts & FPS as art/anims.py so Brain.cs timings match 100%!
FPS = dict(
    idle=12, walk=24, run=24, sit=24, sit_loop=12, load=20, lie=20, lie_loop=10,
    sleep_in=18, sleep=12, wake=20, tap_l=30, tap_r=30, both=28, roll=30, dizzy=24,
    purr=16, stretch=20, meow=22, grab=18, groom=16, scratch=24, yawn=16, loaf=10,
    stalk=24, pounce=26, leap=24, tail=22, belly=18, startle=22, sneeze=20, stare=12,
    dance=24
)

FRAMES = dict(
    idle=(48, True), walk=(16, True), run=(12, True), sit=(10, False), sit_loop=(48, True),
    load=(24, True), lie=(12, False), lie_loop=(48, True), sleep_in=(12, False), sleep=(48, True),
    wake=(22, False), tap_l=(12, False), tap_r=(12, False), both=(14, False), roll=(16, True),
    dizzy=(48, False), purr=(40, True), stretch=(34, False), meow=(24, False), grab=(16, True),
    groom=(40, True), scratch=(12, True), yawn=(26, False), loaf=(48, True), stalk=(12, True),
    pounce=(16, False), leap=(20, False), tail=(24, True), belly=(60, False), startle=(26, False),
    sneeze=(22, False), stare=(48, True), dance=(136, False)
)

# ------------------------------------------------------------------ pose algebra
DEF = dict(
    open=1.0, sx=1.0, sy=1.0, sz=1.0,
    eye='def', mouth='def'
)

def P(base=None, **kw):
    d = dict(base or {})
    d.update(kw)
    return d

def add(a, **kw):
    d = dict(a)
    for k, v in kw.items():
        if isinstance(v, str):
            d[k] = v
        else:
            d[k] = d.get(k, DEF.get(k, 0.0)) + v
    return d

def get(p, k):
    return p.get(k, DEF.get(k, 0.0))

def mix(a, b, t):
    out = {}
    for k in set(a) | set(b):
        va, vb = get(a, k), get(b, k)
        if isinstance(va, str) or isinstance(vb, str):
            out[k] = va if t < 0.5 else vb
        else:
            out[k] = va + (vb - va) * t
    return out

def ease(t):
    t = min(max(t, 0.0), 1.0)
    return t * t * (3.0 - 2.0 * t)

def out3(t):
    t = min(max(t, 0.0), 1.0)
    return 1.0 - (1.0 - t) ** 3

def in2(t):
    t = min(max(t, 0.0), 1.0)
    return t * t

def bump(t, a, b):
    return sin(math.pi * min(max((t - a) / (b - a), 0.0), 1.0))

def keys(t, *ks):
    if t <= ks[0][0]:
        return ks[0][1]
    for a, b in zip(ks, ks[1:]):
        if t <= b[0]:
            fn = b[2] if len(b) > 2 else ease
            return mix(a[1], b[1], fn((t - a[0]) / (b[0] - a[0])))
    return ks[-1][1]

def blink(t, *at, w=0.045):
    return min([1.0] + [max(0.06, abs(t - a) / w) for a in at])

def squash(amt):
    """Volume-preserving squash (>0 stretches tall, <0 squashes wide)."""
    sz = 1.0 + amt
    sxy = 1.0 / math.sqrt(max(0.5, sz))
    return dict(sx=sxy, sy=sxy, sz=sz)

# ------------------------------------------------------------------ Character-specific expression mapping
def expr_for(char, mood):
    """Maps semantic mood -> (eye_name, mouth_name) using each character's exact approved expressions!"""
    if char == 'chiikawa':
        table = {
            'def':     ('def',    'def'),
            'calm':    ('def',    'closed'),
            'happy':   ('happy',  'closed'),
            'joy':     ('happy',  'def'),
            'cry':     ('cry',    'cry'),       # Ref #1: trembling wiggly brows ~ || ~ + wavy white tear puddles + pinched frown!
            'teary':   ('teary',  'closed'),    # Ref #2: glossy watery eyes + clean white U teardrops + cute w + chin!
            'panic':   ('panic',  'gasp'),
            'shock':   ('cry',    'cry'),
            'yawn':    ('shut',   'gasp'),
            'sleep':   ('shut',   'closed'),
            'drowsy':  ('shut',   'closed'),
            'dizzy':   ('cry',    'cry'),
            'sneeze':  ('teary',  'gasp'),
            'run':     ('teary',  'closed'),    # Ref #2 adorable teary-eyed rapid waddle!
            'talk':    ('happy',  'def'),
        }
    elif char == 'hachiware':
        table = {
            'def':     ('def',     'def'),
            'calm':    ('def',     'closed'),
            'happy':   ('happy',   'def'),
            'joy':     ('sparkle', 'def'),
            'cry':     ('worried', 'wobble'),
            'panic':   ('worried', 'wobble'),
            'shock':   ('worried', 'wobble'),
            'yawn':    ('shut',    'def'),
            'sleep':   ('shut',    'closed'),
            'drowsy':  ('shut',    'closed'),
            'dizzy':   ('worried', 'wobble'),
            'sneeze':  ('worried', 'wobble'),
            'run':     ('happy',   'def'),
            'talk':    ('sparkle', 'def'),
        }
    else:  # usagi — ALL 5 OFFICIAL USAGI EXPRESSIONS (pout, yaha, blep, blank, teary) + shut for sleep!
        table = {
            'def':     ('def',   'pout'),   # #1 Top-Left: official glossy eyes + closed w pout
            'calm':    ('def',   'pout'),   # #1 Top-Left
            'happy':   ('def',   'blep'),   # #3 Center: cheeky side-tongue blep!
            'joy':     ('def',   'yaha'),   # #2 Top-Right: open tall U "YAHA!" shout!
            'cry':     ('teary', 'yaha'),   # #5 Bottom-Right: shimmering teary eyes + asymmetric dripping tears + open shout!
            'panic':   ('blank', 'pout'),   # #4 Bottom-Left: vacant hollow white eyes + closed pout!
            'shock':   ('blank', 'pout'),   # #4 Bottom-Left: pure deadpan unhinged stare!
            'yawn':    ('teary', 'yaha'),   # #5 Bottom-Right: watery yawning/shouting tears!
            'sleep':   ('shut',  'pout'),   # Peaceful closed eyes when sleeping
            'drowsy':  ('shut',  'pout'),
            'dizzy':   ('blank', 'pout'),   # #4 Bottom-Left: empty head pure chaos!
            'sneeze':  ('teary', 'yaha'),   # #5 Bottom-Right: teary chaotic sneeze!
            'run':     ('def',   'yaha'),   # #2 Top-Right: "YAHA!" chaotic bounding shout!
            'talk':    ('def',   'yaha'),   # #2 Top-Right: "YAHA!"
        }
    e, m = table[mood]
    return dict(eye=e, mouth=m)

# ------------------------------------------------------------------ Shared base postures (mochi biped)
STAND = P()
SIT = P(bz=-0.055, bp=-6, legLp=-72, legRp=-72, legLy=-0.04, legRy=-0.04,
        armLp=18, armRp=18, armLr=-14, armRr=14, head=6, **squash(-0.04))
LIE = P(bz=-0.105, bp=24, head=-18, neck=-8,
        armLp=-52, armRp=-52, armLr=14, armRr=-14,
        legLp=58, legRp=58, legLr=14, legRr=-14, **squash(-0.06))
SLEEP = P(bz=-0.125, bp=26, head=-10, hr=12, neck=-6,
          armLp=-46, armRp=-46, armLr=10, armRr=-10,
          legLp=62, legRp=62, legLr=12, legRr=-12, **squash(-0.08))
LOAF = P(bz=-0.090, bp=8, head=4,
         armLp=28, armRp=28, armLr=-24, armRr=24,
         legLp=-58, legRp=-58, **squash(-0.09))
STALK = P(bz=-0.075, bp=22, head=-16, neck=-6,
          armLp=-28, armRp=-28, armLr=22, armRr=-22,
          legLp=-16, legRp=-16, earp=14, **squash(-0.07))
FLOP = P(roll=94, rz=0.29, rx=-0.30, head=-6, hr=-12,
         armLp=-20, armRp=30, armLr=35, armRr=-25,
         legLp=18, legRp=-14)

def breathe(base, t, char, n=1, amp=1.0, mood='def'):
    s = sin(TAU * n * t)
    p = P(base, **expr_for(char, mood))
    p = add(p, bz=0.008 * s * amp, head=1.8 * s * amp,
            armLr=4.0 * s * amp, armRr=-4.0 * s * amp)
    sc = squash(0.016 * s * amp)
    p['sx'] = get(base, 'sx') * sc['sx']
    p['sy'] = get(base, 'sy') * sc['sy']
    p['sz'] = get(base, 'sz') * sc['sz']
    return p

# ------------------------------------------------------------------ Build all 32 clip functions for a given character
def make_clips(char):
    C = {}
    def reg(name):
        def deco(fn):
            n, loop = FRAMES[name]
            C[name] = (n, loop, fn)
            return fn
        return deco

    # ---- IDLE (soft living breath, head sway, ear twitch, blink)
    @reg('idle')
    def _(t):
        p = breathe(STAND, t, char, 2, 1.0, 'def')
        w = TAU * t
        if char == 'usagi':
            # Usagi idle: slightly bouncier ear bob & cheeky subtle sway
            p = add(p, hy=6 * sin(w - 0.5), hr=3.5 * sin(w), earp=4 * sin(2 * w),
                    ear2p=6 * sin(2 * w - 0.9), ts=8 * sin(w))
        elif char == 'hachiware':
            # Hachiware idle: happy lively tail wag & eager subtle ear perk
            p = add(p, hy=6 * sin(w - 0.6), hr=3 * sin(w),
                    ts=12 * sin(2 * w), ts2=14 * sin(2 * w - 0.9), earLt=12 * bump(t, 0.52, 0.60))
        else:
            # Chiikawa idle: gentle shy micro-sway & tiny ear twitch
            p = add(p, hy=5 * sin(w - 0.6), hr=2.8 * sin(w),
                    ts=5 * sin(w), earRt=11 * bump(t, 0.56, 0.64))
        p['open'] = blink(t, 0.30, 0.36, 0.82, w=0.036)
        return p

    # ---- WALK (character-distinct smooth walks, matching leg phase polarity with run!)
    @reg('walk')
    def _(t):
        w = TAU * t
        s, c = sin(w), cos(w)
        step = abs(sin(w))
        if char == 'chiikawa':
            # Soft shy mochi waddle
            sc = squash(0.035 * (step - 0.5))
            return P(STAND, **expr_for(char, 'def'), **sc,
                     bz=-0.015 + 0.026 * step, bp=6, br=9.0 * s,
                     head=-4, hr=-5.5 * sin(w - 0.5), hy=4 * s,
                     legLp=30 * s, legRp=-30 * s,
                     armLp=-22 * s, armRp=22 * s, armLr=14 + 6 * c, armRr=-14 - 6 * c,
                     earp=4 * sin(2 * w - 0.7), ts=10 * sin(w - 0.8))
        elif char == 'hachiware':
            # Upbeat eager stroll with cheerful arm swing & wagging blue cat tail
            sc = squash(0.042 * (step - 0.5))
            return P(STAND, **expr_for(char, 'def'), **sc,
                     bz=-0.014 + 0.032 * step, bp=9, br=5.5 * s,
                     head=-5 + 3 * cos(2 * w - 0.6), hr=-3.5 * sin(w - 0.4), hy=5 * s,
                     legLp=38 * s, legRp=-38 * s,
                     armLp=-34 * s, armRp=34 * s, armLr=10, armRr=-10,
                     earp=4 * sin(2 * w - 0.7),
                     ts=18 * sin(w - 0.6), ts2=20 * sin(w - 1.3), tb=-10 + 6 * sin(2 * w - 0.5))
        else:
            # Usagi: springy bouncy carefree hop-walk with floppy ear tips!
            hop = max(0.0, sin(2 * w))
            sc = squash(0.055 * (hop - 0.4))
            return P(STAND, **expr_for(char, 'def'), **sc,
                     bz=-0.018 + 0.052 * hop, bp=10 + 3 * cos(2 * w), br=7.5 * s,
                     head=-6, hr=-4 * sin(w - 0.5),
                     legLp=34 * s, legRp=-34 * s,
                     armLp=-26 * s + 10, armRp=26 * s + 10, armLr=18 + 8 * hop, armRr=-18 - 8 * hop,
                     earp=10 + 10 * sin(2 * w - 0.8), ear2p=14 * sin(2 * w - 1.5),
                     ts=10 * sin(w - 0.8))

    # ---- RUN (EACH CHARACTER'S SIGNATURE RUNNING STYLE!)
    @reg('run')
    def _(t):
        w = TAU * t
        s, c = sin(w), cos(w)
        if char == 'chiikawa':
            # TIMID RAPID WADDLE / PANICKED TODDLE:
            # Fast double-cadence waddle roll, tiny legs pattering furiously, arms flailing UP near cheeks, flustered face!
            w2 = 2 * w
            patter = abs(sin(w))
            sc = squash(0.055 * (patter - 0.45))
            return P(STAND, **expr_for(char, 'run'), **sc,
                     bz=-0.012 + 0.042 * patter,
                     bp=12 + 3 * sin(w2 - 0.5),
                     br=16.5 * s,
                     bx=0.018 * s,
                     head=-6 + 4 * sin(w2 - 0.9),
                     hr=-10.0 * sin(w - 0.6),
                     hy=8 * sin(w - 0.4),
                     legLp=52 * s, legRp=-52 * s,
                     # Arms raised up & flailing timidly near cheeks with overlapping wave!
                     armLp=-72 + 16 * sin(w2), armRp=-72 - 16 * sin(w2),
                     armLr=52 + 14 * sin(w2 - 0.5), armRr=-52 - 14 * sin(w2 - 0.5),
                     earp=10 + 8 * sin(w2 - 0.8),
                     earLt=10 * sin(w - 0.6), earRt=-10 * sin(w - 0.6),
                     ts=16 * sin(w - 0.9))

        elif char == 'hachiware':
            # EAGER EARNEST RHYTHMIC TROT:
            # Determined forward lean, strong alternating arm pump, bouncy athletic stride, streaming wagging cat tail, happy laugh!
            bounce = abs(sin(w))
            sc = squash(0.068 * (bounce - 0.45))
            return P(STAND, **expr_for(char, 'run'), **sc,
                     bz=-0.015 + 0.064 * bounce,
                     bp=21 + 4 * cos(2 * w - 0.4),
                     br=6.5 * s,
                     head=-14 + 5 * sin(2 * w - 0.8),
                     hr=-4.5 * sin(w - 0.5),
                     hy=7 * s,
                     # Crisp opposite-phase leg & arm swing
                     legLp=62 * s, legRp=-62 * s,
                     armLp=-64 * s, armRp=64 * s,
                     armLr=24 + 8 * bounce, armRr=-24 - 8 * bounce,
                     earp=16 + 7 * sin(2 * w - 0.9),
                     # 2-segment cat tail trailing & waving enthusiastically!
                     tb=-28 + 10 * sin(2 * w - 0.7),
                     ts=24 * sin(w - 0.7), ts2=28 * sin(w - 1.4))

        else:
            # USAGI: CHAOTIC SPRINGY BUNNY BOUND / NARUTO-LEAN ZOOM!
            # Big airborne bunny hop arc with juicy squash on landing & stretch at takeoff,
            # steep forward lean, BOTH arms flung wildly backward, long 2-bone bunny ears whipping behind with follow-through,
            # and "YAHA!" shouting face!
            # Smooth continuous hop wave (0 = landing squash, 0.5 = mid-air peak stretch)
            air = 0.5 - 0.5 * cos(w)          # 0 -> 1 -> 0 smoothly
            takeoff = sin(w)                   # + during launch, - during descent
            sq = -0.10 * (1.0 - air) + 0.11 * air
            sc = squash(sq)
            return P(STAND, **expr_for(char, 'run'), **sc,
                     bz=-0.025 + 0.165 * (air ** 0.85),
                     bp=27 + 9 * takeoff,
                     br=7.0 * sin(w + 0.4),
                     head=-18 - 6 * takeoff,
                     hr=-5.0 * sin(w - 0.5),
                     # Staggered rabbit bound legs: tuck forward on landing, kick boldly back at apex!
                     legLp=56 * (air - 0.35) + 14 * s,
                     legRp=56 * (air - 0.35) - 14 * s,
                     # Both arms flung wildly backward like a chaotic anime dash, flapping with follow-through!
                     armLp=66 + 16 * sin(w - 0.6), armRp=66 + 16 * sin(w - 0.9),
                     armLr=44 + 14 * air, armRr=-44 - 14 * air,
                     # 2-bone long bunny ears streaming hard backward with juicy tip lag!
                     earp=36 + 18 * sin(w - 0.7),
                     ear2p=26 + 22 * sin(w - 1.45),
                     earLt=8 * air, earRt=8 * air,
                     ts=14 * sin(w - 0.8))

    # ---- POSTURE TRANSITIONS & LOOPS
    @reg('sit')
    def _(t):
        p = mix(P(STAND, **expr_for(char, 'def')), P(SIT, **expr_for(char, 'def')), ease(t))
        return add(p, bz=-0.022 * bump(t, 0.45, 0.95), head=5 * bump(t, 0.0, 0.75))

    @reg('sit_loop')
    def _(t):
        p = breathe(SIT, t, char, 2, 0.9, 'def')
        w = TAU * t
        p = add(p, hy=9 * sin(w), hr=4 * sin(w + 0.9),
                earp=3 * sin(2 * w), ear2p=5 * sin(2 * w - 0.8),
                ts=10 * sin(w), ts2=12 * sin(w - 0.8))
        p['open'] = blink(t, 0.22, 0.70, w=0.036)
        return p

    @reg('load')
    def _(t):
        # Watching the spinning loading cursor! (Usagi pulls iconic blank stare!)
        mood = 'panic' if char == 'usagi' else 'def'
        p = breathe(SIT, t, char, 1, 0.8, mood)
        w = TAU * t
        return add(p, hy=10 * cos(w), head=-5 * sin(w) - 3, hr=5 * cos(w),
                   earp=5 * sin(w - 0.6), ear2p=8 * sin(w - 1.2), ts=8 * sin(w))

    @reg('lie')
    def _(t):
        return add(mix(P(SIT, **expr_for(char, 'def')), P(LIE, **expr_for(char, 'calm')), ease(t)),
                   head=6 * bump(t, 0.0, 0.8))

    @reg('lie_loop')
    def _(t):
        p = breathe(LIE, t, char, 2, 0.8, 'calm')
        w = TAU * t
        p = add(p, hr=3.5 * sin(w), hy=6 * sin(w + 0.7), earp=4 * sin(w - 0.5), ts=6 * sin(w))
        p['open'] = max(0.10, min(1.0, 0.35 + 0.45 * cos(w))) * blink(t, 0.5, w=0.10)
        return p

    @reg('sleep_in')
    def _(t):
        return mix(P(LIE, **expr_for(char, 'calm'), open=max(0.08, 1.0 - t * 2.0)),
                   P(SLEEP, **expr_for(char, 'sleep')), ease(t))

    @reg('sleep')
    def _(t):
        s = sin(TAU * t)
        p = P(SLEEP, **expr_for(char, 'sleep'))
        sc = squash(0.025 * s)
        p['sx'] *= sc['sx']; p['sy'] *= sc['sy']; p['sz'] *= sc['sz']
        return add(p, bz=0.010 * s, head=-2 * s, earp=6 + 4 * s, ear2p=10 + 6 * sin(TAU * t - 0.6))

    @reg('wake')
    def _(t):
        yawn_p = P(STAND, bz=-0.04, bp=-12, head=-16, armLp=-105, armRp=-105,
                   armLr=32, armRr=-32, earp=14, ear2p=18, **squash(0.08), **expr_for(char, 'yawn'))
        return keys(t,
                    (0.0, P(SLEEP, **expr_for(char, 'sleep'))),
                    (0.24, P(LIE, **expr_for(char, 'drowsy'))),
                    (0.56, yawn_p, out3),
                    (0.76, add(yawn_p, hr=6)),
                    (1.0, P(STAND, **expr_for(char, 'def'))))

    # ---- INTERACTIONS (clicks, scroll, shake, volume, drag)
    def make_tap(s_name):
        q = 1 if s_name == 'L' else -1
        mood = 'joy' if char in ('hachiware', 'usagi') else 'happy'
        up = P(STAND, **expr_for(char, mood), **squash(0.05),
               bp=-8, br=6 * q, hr=-7 * q,
               **{'arm' + s_name + 'p': -112, 'arm' + s_name + 'r': 24 * q})
        hit = P(STAND, **expr_for(char, mood), **squash(-0.07),
                bz=-0.035, bp=11, br=-5 * q, head=4,
                **{'arm' + s_name + 'p': -28, 'arm' + s_name + 'r': -12 * q})
        def fn(t):
            return keys(t, (0.0, P(STAND, **expr_for(char, 'def'))),
                        (0.32, up, out3),
                        (0.52, hit, in2),
                        (0.68, hit),
                        (1.0, P(STAND, **expr_for(char, 'def'))))
        return fn

    reg('tap_l')(make_tap('L'))
    reg('tap_r')(make_tap('R'))

    @reg('both')
    def _(t):
        mood = 'joy' if char != 'chiikawa' else 'happy'
        up = P(STAND, **expr_for(char, mood), **squash(0.08), bz=0.055, bp=-12, head=-8,
               armLp=-118, armRp=-118, armLr=26, armRr=-26, earp=-8, ear2p=-10)
        slam = P(STAND, **expr_for(char, mood), **squash(-0.10), bz=-0.055, bp=16, head=8,
                 armLp=-22, armRp=-22, armLr=-10, armRr=10, earp=18, ear2p=24)
        return keys(t, (0.0, P(STAND, **expr_for(char, 'def'))),
                    (0.36, up, out3),
                    (0.55, slam, in2),
                    (0.70, slam),
                    (1.0, P(STAND, **expr_for(char, 'def'))))

    @reg('roll')
    def _(t):
        # Adorable tumbling somersault roll!
        mood = 'panic' if char == 'usagi' else 'happy'
        return P(STAND, **expr_for(char, mood), **squash(-0.08),
                 bz=0.06, rpz=0.45, spin=360 * t,
                 armLp=-45, armRp=-45, armLr=-18, armRr=18,
                 legLp=-55, legRp=-55, earp=28, ear2p=34)

    @reg('dizzy')
    def _(t):
        tuck = P(STAND, **expr_for(char, 'dizzy'), bz=-0.03, earp=20, ear2p=28,
                 armLp=-65, armRp=-65, armLr=38, armRr=-38)
        if t < 0.34:
            q = t / 0.34
            w = q * TAU * 3
            return add(mix(P(STAND, **expr_for(char, 'def')), tuck, min(1.0, q * 4)),
                       yaw=720 * (q * 0.75 + 0.25 * out3(q)), br=10 * sin(w),
                       legLp=35 * sin(w), legRp=-35 * sin(w))
        wob = lambda a: P(tuck, br=a, bx=a * 0.004, hr=a * 0.85, earp=16 + abs(a))
        flop_p = P(FLOP, **expr_for(char, 'dizzy'), earp=24, ear2p=30)
        p = keys(t, (0.34, wob(12)), (0.40, wob(-15)), (0.46, wob(12)),
                 (0.55, flop_p, in2), (0.59, add(flop_p, rz=0.03, roll=-6)), (0.63, flop_p),
                 (0.86, flop_p), (0.94, P(STAND, **expr_for(char, 'dizzy'), bz=-0.05, **squash(-0.06))),
                 (1.0, P(STAND, **expr_for(char, 'def'))))
        if 0.60 < t < 0.87:
            w = sin(t * 55)
            p = add(p, hr=6 * w, armLp=10 * w, armRp=-10 * w, legLp=10 * w, legRp=-10 * w)
        return p

    @reg('purr')
    def _(t):
        # Happy wiggly dance spin! (Chiikawa happy ^ ^, Hachiware happy ^ ^, Usagi cheeky side-tongue blep!)
        w = TAU * t * 2
        s, c = sin(w), cos(w)
        sc = squash(0.05 * abs(s) - 0.02)
        return P(STAND, **expr_for(char, 'happy'), **sc,
                 bz=0.028 * abs(s), br=9 * s, hr=12 * sin(w - 0.4), head=-6,
                 armLp=-65 + 28 * s, armRp=-65 - 28 * s,
                 armLr=28 + 12 * c, armRr=-28 - 12 * c,
                 legLp=24 * s, legRp=-24 * s,
                 earp=6 + 10 * sin(w - 0.6), ear2p=14 * sin(w - 1.2),
                 ts=18 * sin(w - 0.7), ts2=22 * sin(w - 1.3),
                 yaw=-360 * t)

    @reg('stretch')
    def _(t):
        tall = P(STAND, **expr_for(char, 'yawn' if char != 'usagi' else 'joy'), **squash(0.11),
                 bz=0.04, bp=-10, head=-16,
                 armLp=-130, armRp=-130, armLr=22, armRr=-22,
                 earp=-8, ear2p=-12)
        bow = P(STAND, **expr_for(char, 'happy'), **squash(-0.08),
                bz=-0.05, bp=18, head=-10, armLp=-40, armRp=-40, earp=16, ear2p=20)
        return keys(t, (0.0, P(STAND, **expr_for(char, 'def'))),
                    (0.28, tall, out3), (0.50, add(tall, hr=6)),
                    (0.72, bow), (0.84, bow),
                    (1.0, P(STAND, **expr_for(char, 'def'))))

    @reg('meow')
    def _(t):
        # Cheerful call / "YAHA!" / squeak!
        call = P(STAND, **expr_for(char, 'talk'), **squash(0.07),
                 bz=0.045, bp=-8, head=-12,
                 armLp=-95, armRp=-95, armLr=32, armRr=-32,
                 earp=-6, ear2p=-10)
        p = keys(t, (0.0, P(STAND, **expr_for(char, 'def'))),
                 (0.18, P(STAND, **expr_for(char, 'def'), bz=-0.03, **squash(-0.06))),
                 (0.36, call, out3),
                 (0.68, add(call, hr=5)),
                 (1.0, P(STAND, **expr_for(char, 'def'))))
        return add(p, ts=10 * sin(TAU * 2 * t) * bump(t, 0, 1))

    @reg('grab')
    def _(t):
        w = TAU * t
        mood = 'happy' if char == 'usagi' else 'joy' if char == 'hachiware' else 'def'
        return P(STAND, **expr_for(char, mood), **squash(-0.06),
                 bz=-0.045 + 0.012 * sin(2 * w), bp=18, head=-10,
                 armLp=-64 + 14 * sin(w), armRp=-64 - 14 * sin(w),
                 armLr=-16, armRr=16, hr=5 * sin(w),
                 earp=10 + 6 * sin(w - 0.6), ts=16 * sin(w - 0.7), ts2=18 * sin(w - 1.3))

    # ---- AUTONOMOUS BEHAVIOURS
    @reg('groom')
    def _(t):
        # Cute cheek pat / face wash while sitting!
        w = TAU * 4 * t
        pat = 0.5 + 0.5 * sin(w)
        p = breathe(SIT, t, char, 1, 0.8, 'happy')
        return add(p, head=8 + 6 * pat, hr=10 + 8 * pat, hy=8,
                   armLp=-115 - 12 * pat, armLr=-22 + 12 * pat,
                   armRp=10, earp=6 * pat, ear2p=8 * sin(w - 0.7))

    @reg('scratch')
    def _(t):
        # Cute ear/head scratch while sitting!
        k = sin(TAU * 3 * t)
        p = P(SIT, **expr_for(char, 'happy'), br=-10, head=10, hr=18 + 4 * k, hy=14,
              armLp=-135 + 14 * k, armLr=14 + 8 * k, earLt=16 * k)
        return p

    @reg('yawn')
    def _(t):
        big = P(SIT, **expr_for(char, 'yawn'), **squash(0.05),
                head=-20, armLp=-85, armRp=-85, armLr=22, armRr=-22,
                earp=14, ear2p=18)
        return keys(t, (0.0, P(SIT, **expr_for(char, 'def'))),
                    (0.18, P(SIT, **expr_for(char, 'def'), open=0.4)),
                    (0.44, big, out3), (0.68, add(big, hr=6)),
                    (0.84, P(SIT, **expr_for(char, 'def'), open=0.3)),
                    (1.0, P(SIT, **expr_for(char, 'def'))))

    @reg('loaf')
    def _(t):
        p = breathe(LOAF, t, char, 2, 0.85, 'calm')
        w = TAU * t
        p = add(p, hr=2.5 * sin(w), earp=4 * sin(w - 0.5), ts=4 * sin(w))
        p['open'] = 0.45 * blink(t, 0.5, w=0.14) + 0.04
        return p

    @reg('stalk')
    def _(t):
        # Wiggling butt / crouching excitedly before pounce!
        w = TAU * t
        mood = 'panic' if char == 'chiikawa' else 'def'
        return P(STALK, **expr_for(char, mood),
                 bx=0.016 * sin(w), br=8 * sin(w), hr=-6 * sin(w - 0.4),
                 armLp=-35 + 10 * sin(w), armRp=-35 - 10 * sin(w),
                 earp=14 + 8 * sin(w - 0.6), ear2p=14 * sin(w - 1.2),
                 ts=20 * sin(w - 0.7), ts2=22 * sin(w - 1.3))

    @reg('pounce')
    def _(t):
        mood = 'joy' if char != 'chiikawa' else 'panic'
        fly = P(STAND, **expr_for(char, mood), **squash(0.11),
                bz=0.13, bp=24, head=-16,
                armLp=-105, armRp=-105, armLr=22, armRr=-22,
                legLp=55, legRp=55, earp=30, ear2p=38)
        land = P(STAND, **expr_for(char, mood), **squash(-0.11),
                 bz=-0.065, bp=16, head=-6,
                 armLp=-30, armRp=-30, legLp=-18, legRp=-18, earp=14, ear2p=20)
        return keys(t, (0.0, P(STALK, **expr_for(char, 'def'))),
                    (0.16, P(STALK, **expr_for(char, 'def'), bz=-0.10, **squash(-0.10))),
                    (0.46, fly, out3),
                    (0.70, land, in2), (0.84, land),
                    (1.0, P(STAND, **expr_for(char, 'def'))))

    @reg('leap')
    def _(t):
        mood = 'joy' if char != 'chiikawa' else 'happy'
        crouch = P(STAND, **expr_for(char, 'def'), **squash(-0.11), bz=-0.075, bp=12, armLp=25, armRp=25, earp=16)
        air = P(STAND, **expr_for(char, mood), **squash(0.13),
                bz=0.19, bp=-12, head=-12,
                armLp=-138, armRp=-138, armLr=26, armRr=-26,
                legLp=38, legRp=38, earp=22, ear2p=30)
        land = P(STAND, **expr_for(char, mood), **squash(-0.10), bz=-0.065, bp=8, earp=18, ear2p=24)
        return keys(t, (0.0, P(STAND, **expr_for(char, 'def'))),
                    (0.20, crouch),
                    (0.48, air, out3),
                    (0.60, add(air, armLp=-115, armRp=-145)),
                    (0.80, land, in2),
                    (1.0, P(STAND, **expr_for(char, 'def'))))

    @reg('tail')
    def _(t):
        # Spinning playfully in a circle!
        w = TAU * 4 * t
        mood = 'happy' if char == 'usagi' else 'joy' if char == 'hachiware' else 'panic'
        return P(STAND, **expr_for(char, mood), **squash(0.04 * sin(2 * w)),
                 bz=0.025 * abs(sin(w)), br=-8, hy=32, hr=-8,
                 legLp=38 * sin(w), legRp=-38 * sin(w),
                 armLp=-45 + 22 * sin(w), armRp=-45 - 22 * sin(w),
                 earp=14, ear2p=20, ts=-24 + 8 * sin(w), ts2=-22 + 8 * sin(w - 0.7),
                 yaw=360 * t)

    @reg('belly')
    def _(t):
        # Rolling onto back and kicking stubby feet happily!
        side = P(FLOP, **expr_for(char, 'def'))
        back = P(FLOP, **expr_for(char, 'happy'), roll=126, rz=0.31, rx=-0.34,
                 head=4, hr=-20, armLp=-70, armRp=-70, armLr=35, armRr=-35,
                 legLp=-42, legRp=-42)
        p = keys(t, (0.0, P(STAND, **expr_for(char, 'def'))),
                 (0.10, P(LIE, **expr_for(char, 'calm'))),
                 (0.22, side, in2), (0.32, back), (0.74, back), (0.84, side),
                 (0.93, P(LIE, **expr_for(char, 'calm'))),
                 (1.0, P(STAND, **expr_for(char, 'def'))))
        if 0.32 < t < 0.74:
            w = TAU * (t - 0.32) / 0.42 * 3
            p = add(p, roll=8 * sin(w), hr=8 * sin(w + 0.5),
                    armLp=18 * sin(2 * w), armRp=-18 * sin(2 * w),
                    legLp=22 * sin(2 * w), legRp=-22 * sin(2 * w))
        return p

    @reg('startle')
    def _(t):
        # Big startled hop! (Chiikawa cries/panics, Hachiware worried sweat, Usagi vacant blank eyes!)
        mood = 'cry' if char == 'chiikawa' else 'shock'
        hop = P(STAND, **expr_for(char, mood), **squash(0.13),
                bz=0.17, bp=-8, head=-8,
                armLp=-125, armRp=-125, armLr=45, armRr=-45,
                legLp=24, legRp=24, earp=-16, ear2p=-20)
        stiff = P(STAND, **expr_for(char, mood), **squash(-0.08),
                  bz=-0.04, armLp=-85, armRp=-85, armLr=38, armRr=-38, earp=-10)
        p = keys(t, (0.0, P(STAND, **expr_for(char, 'def'))),
                 (0.15, hop, out3), (0.28, stiff, in2), (0.74, stiff),
                 (1.0, P(STAND, **expr_for(char, 'def'))))
        return add(p, bx=0.010 * sin(t * 95) * bump(t, 0.22, 0.78))

    @reg('sneeze')
    def _(t):
        up = P(STAND, **expr_for(char, 'yawn'), **squash(0.05),
               bz=0.02, bp=-8, head=-14, armLp=-52, armRp=-52, earp=-6, ear2p=-6)
        choo = P(STAND, **expr_for(char, 'sneeze'), **squash(-0.08),
                 bz=-0.045, bp=16, head=16,
                 armLp=34, armRp=34, armLr=32, armRr=-32, earp=18, ear2p=18)
        return keys(t, (0.0, P(STAND, **expr_for(char, 'def'))),
                    (0.24, add(up, head=-6)), (0.46, up),
                    (0.58, choo, out3), (0.72, choo),
                    (0.86, P(STAND, **expr_for(char, 'sneeze'), hr=8)),
                    (1.0, P(STAND, **expr_for(char, 'def'))))

    @reg('stare')
    def _(t):
        # Curious head-tilt stare (Usagi pulls iconic blank stare or pout!)
        mood = 'panic' if char == 'usagi' else 'def'
        p = breathe(SIT, t, char, 1, 0.65, mood)
        tilt = ease(t * 5) - ease((t - 0.75) * 5)
        return add(p, hr=18 * tilt, head=-8 * tilt, earp=6 * tilt, ear2p=10 * tilt)

    # ---- USAGI'S ICONIC "U-UNA-NA-YA-HA" IDLE DANCE (5.67s, synced 1:1 to u_una_na_ya_ha.wav!)
    if char == 'usagi':
        @reg('dance')
        def _(t):
            # Continuous smooth blend envelope (0 -> 1 in first 0.25s, 1 -> 0 in last 0.40s) so entry/exit never hops!
            env = ease(t / 0.05) * ease((1.0 - t) / 0.07)
            sec = t * (136.0 / 24.0)   # 0.0 .. 5.67 seconds

            # Phrase 1 (0.0..1.1s): "U-u-na..." bouncy hip-pops & cheeky alternating arm waves
            # Phrase 2 (1.1..2.6s): "...na-u-na..." rapid energetic Pajama-Party arm thrusts & marching wiggle!
            # Phrase 3 (2.6..4.0s): "...u-una-na..." joyful 360-degree idol spin + double bounce!
            # Phrase 4 (4.0..5.67s): "...YA-HAA!!" crescendo wiggle hops -> big celebratory star-jump finale!
            beat_hz = 2.6 if sec < 1.1 else (3.4 if sec < 4.0 else 4.0)
            w = TAU * sec * beat_hz
            s, c = sin(w), cos(w)
            bounce = abs(sin(w * 0.5))

            # Smooth 360-degree spin during Phrase 3 (2.65s -> 3.55s)
            spin_q = ease((sec - 2.65) / 0.90)
            yaw = 360.0 * spin_q

            # Big "YA-HAA!" celebratory jump finale at 4.45s -> 5.15s
            jump = bump(sec, 4.45, 5.15)
            prep = bump(sec, 4.18, 4.50)

            # Expressive arm choreography: alternating sharp playful thrusts -> spin flare -> both high overhead on "YA-HAA!"
            alt_L = -88.0 + 48.0 * sin(w)
            alt_R = -88.0 - 48.0 * sin(w)
            # Blend smoothly into spin flare and big overhead YA-HAA arms
            spin_flare = bump(sec, 2.55, 3.65)
            armLp = alt_L * (1.0 - jump) + (-136.0) * jump
            armRp = alt_R * (1.0 - jump) + (-136.0) * jump
            armLr = (36.0 + 20.0 * c + 18.0 * spin_flare) * (1.0 - jump) + 34.0 * jump
            armRr = (-36.0 - 20.0 * c - 18.0 * spin_flare) * (1.0 - jump) - 34.0 * jump

            # Juicy squash & stretch: bounce on every beat, deep squash before jump, tall stretch at apex!
            sq = (0.065 * (bounce - 0.45) - 0.11 * prep + 0.13 * jump) * env
            sc = squash(sq)

            bz = (0.048 * bounce - 0.055 * prep + 0.165 * jump) * env
            br = (14.5 * s * (1.0 - 0.5 * jump)) * env
            bx = (0.026 * s * (1.0 - 0.6 * jump)) * env
            bp = (8.0 * c - 14.0 * jump + 12.0 * prep) * env
            hr = (-10.0 * sin(w - 0.55)) * env
            hy = (12.0 * sin(w * 0.5 - 0.3) * (1.0 - spin_flare)) * env
            head_p = (-6.0 * c - 12.0 * jump) * env

            # Marching stubby legs + joyful air kick during jump
            legLp = (38.0 * s * (1.0 - jump) + 36.0 * jump) * env
            legRp = (-38.0 * s * (1.0 - jump) + 36.0 * jump) * env

            # 2-bone floppy bunny ears whipping with juicy follow-through lag!
            earp = (10.0 + 18.0 * sin(w - 0.7) + 18.0 * jump + 16.0 * spin_flare) * env
            ear2p = (14.0 + 24.0 * sin(w - 1.35) + 22.0 * jump + 20.0 * spin_flare) * env
            earLt = (10.0 * sin(w - 0.5)) * env
            earRt = (-10.0 * sin(w - 0.5)) * env

            # Alternate cheekily between "YAHA!" open shout (on energetic peaks / finale) and cheeky side-tongue blep!
            if sec < 0.25 or sec > 5.35:
                mood = 'def'
            elif sec > 4.25 or (1.2 < sec < 2.2 and sin(w * 0.5) > 0.2) or (2.7 < sec < 3.5):
                mood = 'joy'      # Official #2 Top-Right: open "YAHA!" shout!
            else:
                mood = 'happy'    # Official #3 Center: cheeky tilted side-tongue blep!

            return P(STAND, **expr_for(char, mood), **sc,
                     bx=bx, bz=bz, bp=bp, br=br, yaw=yaw,
                     head=head_p, hr=hr, hy=hy,
                     armLp=armLp * env, armRp=armRp * env, armLr=armLr * env, armRr=armRr * env,
                     legLp=legLp, legRp=legRp,
                     earp=earp, ear2p=ear2p, earLt=earLt, earRt=earRt,
                     ts=16.0 * sin(w - 0.8) * env)

    return C

# ------------------------------------------------------------------ pose dict -> rig bone transforms
def rot(p=0.0, y=0.0, r=0.0):
    """degrees in cat/character space: p=nose down (+X), y=turn left/right (+Z), r=roll (+Y)."""
    return (Matrix.Rotation(math.radians(y), 3, 'Z')
            @ Matrix.Rotation(math.radians(r), 3, 'Y')
            @ Matrix.Rotation(math.radians(p), 3, 'X'))

def apply_pose(rig, char, p, eye_bones, mouth_bones, has_ear2=False, tail_count=1):
    G = lambda k: get(p, k)
    R = rot(G('spin'), G('yaw'), G('roll'))
    c = Vector((0, 0, G('rpz')))

    b = {
        'root':  (c - R @ c + Vector((G('rx'), G('ry'), G('rz'))), R, None),
        'body':  (Vector((G('bx'), G('by'), G('bz'))), rot(G('bp'), 0, G('br')), (G('sx'), G('sy'), G('sz'))),
        'hips':  (None, rot(G('hips'), G('hipy')), None),
        'spine': (None, rot(G('spine'), G('spiney')), None),
        'chest': (None, rot(G('chest')), None),
        'neck':  (None, rot(G('neck'), G('hy') * 0.4), None),
        'head':  (None, rot(G('head'), G('hy') * 0.6, G('hr')), None),
    }

    for s, n in ((1, 'L'), (-1, 'R')):
        b['ear.' + n] = (None, rot(-G('earp'), s * G('earp') * 0.15, s * G('ear%st' % n)), None)
        if has_ear2:
            b['ear.' + n + '2'] = (None, rot(-G('ear2p'), 0, s * G('ear%st' % n) * 0.5), None)
        b['arm.' + n] = (
            None,
            rot(G('arm' + n + 'p'), 0, G('arm' + n + 'r')),
            None
        )
        b['leg.' + n] = (
            Vector((0, G('leg' + n + 'y'), G('leg' + n + 'z'))),
            rot(G('leg' + n + 'p'), 0, G('leg' + n + 'r')),
            None
        )

    for i in range(1, tail_count + 1):
        sway = G('ts') if i == 1 else G('ts2')
        bend = G('tb') if i == 1 else G('tb') * 0.4
        b['tail%d' % i] = (None, rot(bend, sway, 0), None)

    # Expression switcher: keep inactive bones at loc=(0,0,0) (locked to head surface!) with tiny scale (0.0001)
    # so blending walk<->run never buries the active face inside the skull!
    hid = (None, None, (0.0001, 0.0001, 0.0001))
    act_eye = 'eyes_' + G('eye')
    act_mouth = 'mouth_' + G('mouth')
    op = max(0.06, float(G('open')))

    for eb in eye_bones:
        if eb == act_eye:
            # Blink vertically only on default eyes!
            sc_z = op if eb == 'eyes_def' else 1.0
            b[eb] = (None, None, (1.0, 1.0, sc_z))
        else:
            b[eb] = hid

    for mb in mouth_bones:
        b[mb] = (None, None, (1.0, 1.0, 1.0)) if mb == act_mouth else hid

    if 'cap1' in rig.pose.bones:
        wrist = Matrix.Identity(3)
        if G('edgeLock'):
            # Align the blade's cutting edge with the tangent of the swing.
            # Cancel shoulder rotation in this frame so it cannot turn the flat into the cut.
            parent = R @ b['body'][1] @ b['spine'][1] @ b['chest'][1] @ b['arm.L'][1]
            rest = rot(r=8.6) @ rot(y=29)
            plane = rot(y=-16,r=18)
            target = plane @ rot(p=G('cutPitch')) @ rot(y=90)
            local = parent.transposed() @ target @ rest.transposed()
            wrist = wrist.to_quaternion().slerp(local.to_quaternion(), G('edgeLock')).to_matrix()
        b['wrist'] = (None, wrist, None)
        for n in ('cap1', 'cap2'):
            b[n] = (None, rot(G(n), G(n+'yaw')), None)

    for name, (loc, r, sc) in b.items():
        if name not in rig.pose.bones:
            continue
        pb = rig.pose.bones[name]
        B = pb.bone.matrix_local.to_3x3()
        pb.location = B.inverted() @ loc if loc else (0, 0, 0)
        q = (B.inverted() @ r @ B).to_quaternion() if r else Matrix.Identity(3).to_quaternion()
        if q.dot(pb.rotation_quaternion) < 0:
            q.negate()
        pb.rotation_quaternion = q
        if sc:
            # Map character-space (sx, sy, sz) into bone-local axes (bones point +Z -> local Y is world +Z!)
            # Compute diagonal scale in bone local frame cleanly
            pb.scale = (sc[0], sc[2], sc[1])
        else:
            pb.scale = (1, 1, 1)
