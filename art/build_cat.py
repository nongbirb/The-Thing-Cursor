"""Sculpts and rigs the cat from scratch.  blender -b --factory-startup -P art/build_cat.py
Cat space: faces -Y, +X is the cat's left, Z up, 1 unit ~ standing height."""
import bpy, math, os, sys
import numpy as np
import openvdb as vdb
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
VOX = 0.011

# ---------------------------------------------------------------- shape
def ell(p, c, r):
    q = (p - np.array(c)) / np.array(r)
    k0 = np.linalg.norm(q, axis=-1)
    k1 = np.linalg.norm(q / np.array(r), axis=-1)
    return k0 * (k0 - 1.0) / np.maximum(k1, 1e-6)

def cone(p, a, b, ra, rb, flat=1.0):
    """capsule whose radius goes ra -> rb; flat<1 squashes it along Y"""
    a, b = np.array(a, float), np.array(b, float)
    ba, pa = b - a, p - a
    h = np.clip((pa @ ba) / (ba @ ba), 0, 1)
    d = pa - h[..., None] * ba
    if flat != 1.0:
        d = d * np.array([1, 1 / flat, 1])
    return np.linalg.norm(d, axis=-1) - (ra + (rb - ra) * h)

def smin(a, b, k):
    h = np.maximum(k - np.abs(a - b), 0) / k
    return np.minimum(a, b) - h * h * k * 0.25

TAIL = [(0, .36, .40), (0, .46, .47), (0, .53, .57), (0, .565, .68), (0, .565, .80), (0, .535, .91), (0, .48, 1.01)]
TAIL_R = [.066, .056, .047, .039, .032, .026, .020]
HEAD = (0, -.255, .665)

def parts(p):
    """bone name -> signed distance of the piece it drives"""
    P = {
        'hips':  ell(p, (0, .225, .340), (.185, .185, .190)),
        'spine': ell(p, (0, .05, .345), (.175, .22, .175)),
        'chest': ell(p, (0, -.13, .350), (.178, .165, .200)),
        'neck':  cone(p, (0, -.13, .46), (0, -.21, .58), .165, .175),
        'head':  ell(p, HEAD, (.236, .220, .200)),
    }
    for s, n in ((1, 'L'), (-1, 'R')):
        P['ear.' + n] = cone(p, (s * .120, -.235, .800), (s * .166, -.225, 1.115), .128, .026, .88)
        P['arm.' + n] = cone(p, (s * .090, -.13, .31), (s * .092, -.14, .17), .082, .070)
        P['fore.' + n] = cone(p, (s * .092, -.14, .17), (s * .092, -.155, .07), .068, .060)
        P['fpaw.' + n] = ell(p, (s * .092, -.190, .056), (.064, .090, .056))
        P['thigh.' + n] = smin(ell(p, (s * .100, .235, .25), (.088, .125, .130)),
                               cone(p, (s * .096, .24, .20), (s * .094, .28, .13), .080, .064), .05)
        P['shin.' + n] = cone(p, (s * .094, .285, .13), (s * .092, .28, .07), .064, .060)
        P['hpaw.' + n] = ell(p, (s * .092, .235, .056), (.064, .092, .056))
    for i in range(6):
        P['tail%d' % (i + 1)] = cone(p, TAIL[i], TAIL[i + 1], TAIL_R[i], TAIL_R[i + 1])
    return P

def body(p):
    P = parts(p)
    d = smin(smin(P['hips'], P['spine'], .10), P['chest'], .10)
    ears = [smin(P['head'], P['ear.' + n], .09) for n in 'LR']             # ears grow out of the head
    head = smin(ears[0], ears[1], .15)                                      # rounded dip between them
    d = smin(smin(d, P['neck'], .10), head, .09)
    out = d
    for n in 'LR':
        leg = smin(smin(P['arm.' + n], P['fore.' + n], .04), P['fpaw.' + n], .05)
        out = np.minimum(out, smin(d, leg, .07))
        leg = smin(smin(P['thigh.' + n], P['shin.' + n], .04), P['hpaw.' + n], .05)
        out = np.minimum(out, smin(d, leg, .07))
    t = np.min([P['tail%d' % i] for i in range(1, 7)], axis=0)
    return np.minimum(out, smin(d, t, .09))

lo, hi = np.array([-.36, -.58, -.04]), np.array([.36, .74, 1.24])
n = np.ceil((hi - lo) / VOX).astype(int)
g = np.stack(np.meshgrid(*[lo[i] + VOX * np.arange(n[i]) for i in range(3)], indexing='ij'), -1)
field = body(g).astype(np.float32)
grid = vdb.FloatGrid(1.0)
grid.copyFromArray(np.clip(field, -.05, .05))
pts, quads = grid.convertToQuads(0.0)
pts = pts * VOX + lo
quads = quads[:, ::-1]

# ---------------------------------------------------------------- scene
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

def link(o, parent=None):
    scene.collection.objects.link(o)
    o.parent = parent
    return o

me = bpy.data.meshes.new('CatBody')
me.from_pydata(pts.tolist(), [], quads.tolist())
me.update()
me.shade_smooth()
V = np.array([v.co for v in me.vertices])
N = np.array([v.normal for v in me.vertices])
if ((V - V.mean(0)) * N).sum() < 0:
    me.flip_normals(); N = -N
cat = link(bpy.data.objects.new('Cat', me))

# ---------------------------------------------------------------- rig
BONES = [  # name, head, tail, parent
    ('dir', (0, 0, 0), (0, 0, .1), None),
    ('root', (0, .08, 0), (0, .08, .1), 'dir'),
    ('body', (0, .08, .34), (0, .08, .44), 'root'),
    ('hips', (0, .16, .35), (0, .34, .35), 'body'),
    ('spine', (0, .16, .35), (0, -.02, .36), 'body'),
    ('chest', (0, -.02, .36), (0, -.15, .43), 'spine'),
    ('neck', (0, -.15, .43), (0, -.22, .56), 'chest'),
    ('head', (0, -.22, .56), (0, -.26, .80), 'neck'),
]
for s, k in ((1, 'L'), (-1, 'R')):
    BONES += [
        ('ear.' + k, (s * .145, -.245, .82), (s * .172, -.225, 1.14), 'head'),
        ('arm.' + k, (s * .085, -.11, .31), (s * .085, -.105, .175), 'chest'),
        ('fore.' + k, (s * .085, -.105, .175), (s * .085, -.145, .05), 'arm.' + k),
        ('fpaw.' + k, (s * .085, -.145, .05), (s * .085, -.235, .04), 'fore.' + k),
        ('thigh.' + k, (s * .092, .27, .29), (s * .090, .245, .165), 'hips'),
        ('shin.' + k, (s * .090, .245, .165), (s * .088, .31, .05), 'thigh.' + k),
        ('hpaw.' + k, (s * .088, .31, .05), (s * .088, .20, .04), 'shin.' + k),
        ('ik_f.' + k, (s * .085, -.145, .05), (s * .085, -.235, .04), 'root'),
        ('ik_h.' + k, (s * .088, .31, .05), (s * .088, .20, .04), 'root'),
    ]
for i in range(6):
    BONES.append(('tail%d' % (i + 1), TAIL[i], TAIL[i + 1], 'tail%d' % i if i else 'hips'))
EYE_Z, EYE_X = .668, .104
FACE = ['eyes', 'pupils', 'eyes_happy', 'eyes_shut', 'eyes_dizzy', 'mouth', 'mouth_open']
for f in FACE:
    z = .60 if f.startswith('mouth') else EYE_Z
    BONES.append((f, (0, -.40, z), (0, -.40, z + .08), 'head'))

ad = bpy.data.armatures.new('CatRig')
rig = link(bpy.data.objects.new('CatRig', ad))
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode='EDIT')
for name, h, t, par in BONES:
    b = ad.edit_bones.new(name)
    b.head, b.tail = h, t
    if par: b.parent = ad.edit_bones[par]
    if name[1:4] == 'paw': b.inherit_scale = 'NONE'             # a stretched leg must not swell the paw
bpy.ops.object.mode_set(mode='OBJECT')
ad.display_type = 'STICK'
rig.show_in_front = True
for name in FACE + ['dir', 'root', 'body', 'ik_f.L', 'ik_f.R', 'ik_h.L', 'ik_h.R']:
    ad.bones[name].use_deform = False
for k in 'LR':
    for low, tgt, paw in (('fore.', 'ik_f.', 'fpaw.'), ('shin.', 'ik_h.', 'hpaw.')):
        c = rig.pose.bones[low + k].constraints.new('IK')
        c.target, c.subtarget, c.chain_count = rig, tgt + k, 2
        for b in (rig.pose.bones[low + k], rig.pose.bones[low + k].parent): b.ik_stretch = .25       # short legs may reach a little
        c = rig.pose.bones[paw + k].constraints.new('COPY_ROTATION')
        c.target, c.subtarget = rig, tgt + k
for b in rig.pose.bones:
    b.rotation_mode = 'QUATERNION'

# skin weights: nearest piece, then relaxed over the surface so joints bend softly
P = parts(V)
names = list(P)
D = np.stack([P[k] for k in names], 1)
W = np.exp(-(D - D.min(1, keepdims=True)) / .010)
W /= W.sum(1, keepdims=True)
E = np.array([e.vertices[:] for e in me.edges])
deg = np.bincount(E.ravel(), minlength=len(V))[:, None]
for _ in range(14):
    S = np.zeros_like(W)
    np.add.at(S, E[:, 0], W[E[:, 1]])
    np.add.at(S, E[:, 1], W[E[:, 0]])
    W = .5 * W + .5 * S / deg
W[W < .02] = 0
W /= W.sum(1, keepdims=True)
for j, name in enumerate(names):
    vg = cat.vertex_groups.new(name=name)
    for i in np.nonzero(W[:, j])[0]:
        vg.add([int(i)], float(W[i, j]), 'REPLACE')
cat.modifiers.new('Rig', 'ARMATURE').object = rig

# ---------------------------------------------------------------- coat pattern fields (>0 = inside)
x, y, z = V.T
ax = np.abs(x)
sm = lambda a, b, t: np.clip((t - a) / (b - a), 0, 1)
def blob(c, r): return r - np.linalg.norm(V - np.array(c), axis=1)
wob = .018 * np.sin(9 * x + 14 * z) + .014 * np.sin(21 * y + 8 * x)
own = np.array(names)[D.argmin(1)]
is_ = lambda *k: np.array([any(o.startswith(q) for q in k) for o in own])

stripe = np.full(len(V), -1.0)
trunk = is_('hips', 'spine', 'chest', 'thigh')
s = np.cos(2 * np.pi * (y + .25 * (z - .4) * np.sign(y - .1) + wob * .6) / .165) * .06
stripe = np.where(trunk, np.minimum(np.minimum(s - .041, (z - .36 - .05 * np.sin(17 * y)) * .35), (y + .16) * .5), stripe)
back = np.where(trunk | is_('neck'), .020 - ax, -1)            # spine line
stripe = np.maximum(stripe, np.where((z > .42) & (y > .02), back - .008, -1))
tl = is_('tail')
u = np.zeros(len(V))
for i in range(6):
    a, b = np.array(TAIL[i]), np.array(TAIL[i + 1])
    h = np.clip(((V - a) @ (b - a)) / ((b - a) @ (b - a)), 0, 1)
    dd = np.linalg.norm(V - a - h[:, None] * (b - a), axis=1)
    if i == 0: best = dd; u = h * 1.0
    else:
        m = dd < best; u[m] = i + h[m]; best = np.minimum(best, dd)
stripe = np.where(tl, np.cos(2 * np.pi * u / 1.25) * .05 - .031, stripe)
leg = is_('arm', 'fore', 'shin')
stripe = np.where(leg, np.minimum(.011 - np.abs(z - .15), (ax - .085) - .02), stripe)
hd = is_('head')
fore = np.maximum(.012 - ax, .011 - np.abs(ax - .068 - .10 * (z - .80)))
fore = np.minimum(fore, np.minimum(z - .795 - .25 * np.maximum(.05 - ax, 0), .06 + .5 * (z - .6)))
cheek = np.maximum(.010 - np.abs(z - .655 - .30 * (ax - .2)), .010 - np.abs(z - .600 - .30 * (ax - .2)))
cheek = np.minimum(cheek, np.minimum(ax - .195, .30 + y + .12))
stripe = np.where(hd, np.maximum(fore, cheek), stripe)

patchA = np.maximum.reduce([blob((.20, -.24, .88), .185), blob((-.17, .02, .47), .165), blob((.08, .42, .42), .150)]) + wob
patchB = np.maximum.reduce([blob((-.21, -.20, .90), .150), blob((.17, .20, .42), .160),
                            np.where(tl, (u - 3.2) * .08, -1)]) + wob
patchB = np.minimum(patchB, -patchA + .0)
points = np.maximum.reduce([
    np.where(is_('ear'), .06, -1), blob((0, -.47, .66), .150) * 1.0,
    np.where(is_('arm', 'fore', 'fpaw', 'shin', 'hpaw', 'thigh'), .15 - z, -1),
    np.where(tl, (u - .35) * .08, -1)])
white = np.maximum.reduce([
    np.where(hd | is_('neck'), .115 - np.linalg.norm((V - np.array([0, -.46, .61])) * [1.05, .8, 1.25], axis=1), -1),
    np.where(is_('neck', 'chest', 'spine') & (y < .0), .115 - ax - .5 * np.maximum(z - .5, 0) - 1.2 * np.maximum(y + .16, 0), -1),
    np.where(is_('fore', 'fpaw', 'shin', 'hpaw'), .105 - z + wob * .4, -1),
    np.where(tl, (u - 5.1) * .06, -1)])
white = np.where((N[:, 2] > .3) & (z > .2) & ~tl, -1, white)
# pink inside of the ears
pink = np.full(len(V), -1.0)
for s in (1, -1):
    a, b = np.array([s * .152, .855]), np.array([s * .203, 1.0])
    q = V[:, [0, 2]] - a
    h = np.clip((q @ (b - a)) / ((b - a) @ (b - a)), 0, 1)
    d = (.052 * (1 - h) + .008) - np.linalg.norm(q - h[:, None] * (b - a), axis=1)
    pink = np.maximum(pink, np.where((N[:, 1] < -.25) & (z > 9), d, -1))     # plain ears
for name, f in dict(stripe=stripe, patchA=patchA, patchB=patchB, points=points, white=white, pink=pink).items():
    f = np.clip(f, -.05, .05)
    for _ in range(2):                                          # knock voxel steps off the edges
        S = np.zeros(len(V)); np.add.at(S, E[:, 0], f[E[:, 1]]); np.add.at(S, E[:, 1], f[E[:, 0]])
        f = .5 * f + .5 * S / deg[:, 0]
    me.attributes.new(name, 'FLOAT', 'POINT').data.foreach_set('value', f.astype(np.float32))

# ---------------------------------------------------------------- mask materials
AOVS = dict(M_A=('stripe', 'patchA', 'patchB'), M_B=('points', 'white', 'shade'),
            M_C=('iris', 'dark', 'pink'), M_D=('cat', 'shadow', 'faceline'), M_E=('shine', None, None))
vl = scene.view_layers[0]
for a in AOVS:
    v = vl.aovs.add(); v.name, v.type = a, 'COLOR'

def material(name, preview, const=(), fur=False):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    new, wire = nt.nodes.new, nt.links.new
    out, em = new('ShaderNodeOutputMaterial'), new('ShaderNodeEmission')
    wire(em.outputs[0], out.inputs[0])
    em.inputs[0].default_value = (*preview, 1)
    src = {}
    if fur:
        for ch in ('stripe', 'patchA', 'patchB', 'points', 'white', 'pink'):
            at, mr = new('ShaderNodeAttribute'), new('ShaderNodeMapRange')
            at.attribute_name = ch
            mr.inputs['From Min'].default_value, mr.inputs['From Max'].default_value = -.002, .002
            wire(at.outputs['Fac'], mr.inputs['Value'])
            src[ch] = mr.outputs[0]
        # two-tone shade, lit from the upper left of the screen
        geo, dot, mr = new('ShaderNodeNewGeometry'), new('ShaderNodeVectorMath'), new('ShaderNodeMapRange')
        dot.operation = 'DOT_PRODUCT'
        dot.inputs[1].default_value = Vector((-.50, -.45, .74)).normalized()
        wire(geo.outputs['Normal'], dot.inputs[0])
        mr.inputs['From Min'].default_value, mr.inputs['From Max'].default_value = -.10, -.22
        wire(dot.outputs['Value'], mr.inputs['Value'])
        src['shade'] = mr.outputs[0]
        mix = new('ShaderNodeMix'); mix.data_type = 'RGBA'
        mix.inputs['A'].default_value = (*preview, 1); mix.inputs['B'].default_value = (.55, .16, .03, 1)
        mix.inputs[6].default_value = (*preview, 1); mix.inputs[7].default_value = (.55, .16, .03, 1)
        wire(src['stripe'], mix.inputs[0]); wire(mix.outputs[2], em.inputs[0])
    for a, chans in AOVS.items():
        o, c = new('ShaderNodeOutputAOV'), new('ShaderNodeCombineColor')
        o.aov_name = a
        for i, ch in enumerate(chans):
            if ch in src: wire(src[ch], c.inputs[i])
            else: c.inputs[i].default_value = 1.0 if ch in const else 0.0
        wire(c.outputs[0], o.inputs[0])
    return m

M = {
    'fur': material('Fur', (.90, .36, .08), ('cat',), True),
    'iris': material('Iris', (.95, .70, .10), ('cat', 'iris')),
    'dark': material('Dark', (.02, .015, .015), ('cat', 'dark')),
    'shine': material('Shine', (1, 1, 1), ('cat', 'shine')),
    'pink': material('Pink', (.95, .45, .45), ('cat', 'pink')),
    'line': material('FaceLine', (.05, .03, .02), ('cat', 'faceline')),
    'shadow': material('Shadow', (.6, .6, .6), ('shadow',)),
}
me.materials.append(M['fur'])

# ---------------------------------------------------------------- face, laid onto the head surface
bvh = BVHTree.FromPolygons([tuple(v) for v in V], [tuple(q) for q in quads])
def onto(px, pz, lift):
    hit = bvh.ray_cast(Vector((px, -1, pz)), Vector((0, 1, 0)))[0]
    nrm = bvh.ray_cast(Vector((px, -1, pz)), Vector((0, 1, 0)))[1]
    nrm = nrm if nrm.y < 0 else -nrm
    return hit + (nrm * .5 + Vector((0, -.5, 0))).normalized() * lift

class Decal:
    def __init__(s, name, mat, bone): s.v, s.f, s.a = [], [], (name, mat, bone)
    def disc(s, cx, cz, rx, rz, lift, rings=8, seg=40, tilt=0):
        base = len(s.v); s.v.append(onto(cx, cz, lift))
        for r in range(1, rings + 1):
            for k in range(seg):
                t = 2 * math.pi * k / seg
                u, w = rx * r / rings * math.cos(t), rz * r / rings * math.sin(t)
                s.v.append(onto(cx + u * math.cos(tilt) - w * math.sin(tilt), cz + u * math.sin(tilt) + w * math.cos(tilt), lift))
        for k in range(seg):
            s.f.append((base, base + 1 + k, base + 1 + (k + 1) % seg))
            for r in range(rings - 1):
                a, b = base + 1 + r * seg, base + 1 + (r + 1) * seg
                s.f.append((a + k, b + k, b + (k + 1) % seg, a + (k + 1) % seg))
        return s
    def stroke(s, pts2, w, lift):
        n = len(pts2)
        for i in range(n - 1):
            (x0, z0), (x1, z1) = pts2[i], pts2[i + 1]
            L = math.hypot(x1 - x0, z1 - z0); nx, nz = -(z1 - z0) / L * w, (x1 - x0) / L * w
            b = len(s.v)
            s.v += [onto(x0 + nx, z0 + nz, lift), onto(x0 - nx, z0 - nz, lift), onto(x1 - nx, z1 - nz, lift), onto(x1 + nx, z1 + nz, lift)]
            s.f.append((b, b + 1, b + 2, b + 3))
        for q in (pts2[0], pts2[-1], *pts2[1:-1]):
            s.disc(q[0], q[1], w, w, lift, 1, 10)
        return s
    def build(s):
        name, mat, bone = s.a
        m = bpy.data.meshes.new(name); m.from_pydata([tuple(q) for q in s.v], [], s.f); m.update()
        m.materials.append(M[mat])
        o = link(bpy.data.objects.new(name, m))
        # face bones are plain controls, so drive the decal with its own group
        ad.bones[bone].use_deform = True
        o.vertex_groups.new(name=bone).add(range(len(s.v)), 1, 'REPLACE')
        o.modifiers.new('Rig', 'ARMATURE').object = rig
        return o

arc = lambda cx, cz, r, h, a0=0, a1=1, n=12: [(cx - r + 2 * r * (a0 + (a1 - a0) * i / n), cz + h * math.sin(math.pi * (a0 + (a1 - a0) * i / n))) for i in range(n + 1)]
iris, pupil = Decal('EyeIris', 'iris', 'eyes'), Decal('EyePupil', 'dark', 'pupils')
happy, shut, dizzy = Decal('EyeHappy', 'line', 'eyes_happy'), Decal('EyeShut', 'line', 'eyes_shut'), Decal('EyeDizzy', 'line', 'eyes_dizzy')
for s in (1, -1):
    cx = s * EYE_X
    iris.disc(cx, EYE_Z, .061, .066, .006)
    pupil.disc(cx, EYE_Z, .043, .048, .010)
    happy.stroke(arc(cx, EYE_Z - .015, .055, .048), .0115, .008)
    shut.stroke(arc(cx, EYE_Z - .005, .055, -.034), .0115, .008)
    dizzy.stroke([(cx - .04, EYE_Z + .04), (cx, EYE_Z), (cx + .04, EYE_Z - .04)], .0115, .008)
    dizzy.stroke([(cx - .04, EYE_Z - .04), (cx, EYE_Z), (cx + .04, EYE_Z + .04)], .0115, .008)
gape = Decal('MouthOpen', 'dark', 'mouth_open').disc(0, .555, .040, .036, .008)
tongue = Decal('Tongue', 'pink', 'mouth_open').disc(0, .540, .026, .016, .014, 5, 24)
decals = [d.build() for d in (iris, pupil, happy, shut, dizzy, gape, tongue)]

# ---------------------------------------------------------------- cast shadow: the cat flattened onto the ground
ng = bpy.data.node_groups.new('CastShadow', 'GeometryNodeTree')
ng.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
ng.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
nn, wire = ng.nodes.new, ng.links.new
gi, go, sp, pos, sep, comb = nn('NodeGroupInput'), nn('NodeGroupOutput'), nn('GeometryNodeSetPosition'), nn('GeometryNodeInputPosition'), nn('ShaderNodeSeparateXYZ'), nn('ShaderNodeCombineXYZ')
wire(pos.outputs[0], sep.inputs[0])
for i, k in ((0, .34), (1, .10)):
    ma = nn('ShaderNodeMath'); ma.operation = 'MULTIPLY_ADD'; ma.inputs[1].default_value = k
    wire(sep.outputs[2], ma.inputs[0]); wire(sep.outputs[i], ma.inputs[2])
    sh_ = nn('ShaderNodeMath'); sh_.inputs[1].default_value = i * .30 / math.tan(math.radians(27))
    wire(ma.outputs[0], sh_.inputs[0]); wire(sh_.outputs[0], comb.inputs[i])
comb.inputs[2].default_value = -.30      # well under the floor so it can never cover the cat; sh_ shifts it back on screen
sm_ = nn('GeometryNodeSetMaterial'); sm_.inputs['Material'].default_value = M['shadow']
wire(gi.outputs[0], sp.inputs[0]); wire(comb.outputs[0], sp.inputs['Position']); wire(sp.outputs[0], sm_.inputs[0]); wire(sm_.outputs[0], go.inputs[0])
sh = link(bpy.data.objects.new('CatShadow', me))
if not sh.vertex_groups:
    for g_ in cat.vertex_groups: sh.vertex_groups.new(name=g_.name)
sh.modifiers.new('Rig', 'ARMATURE').object = rig
sh.modifiers.new('Cast', 'NODES').node_group = ng

# ---------------------------------------------------------------- camera
cam = link(bpy.data.objects.new('Camera', bpy.data.cameras.new('Camera')))
scene.camera = cam
cam.data.type = 'ORTHO'
PITCH = math.radians(27)
cam.data.ortho_scale = 2.5
look = Vector((0, 0, .42))
cam.location = look + Vector((0, -math.cos(PITCH), math.sin(PITCH))) * 5
cam.rotation_euler = (math.pi / 2 - PITCH, 0, 0)
r = scene.render
r.engine = 'BLENDER_EEVEE'
r.resolution_x = r.resolution_y = 640
r.film_transparent = True
r.fps = 24
scene.eevee.taa_render_samples = 8
scene.view_settings.view_transform = 'Standard'

import anims
if '--shape-only' not in sys.argv: anims.build(rig)
for scr in bpy.data.screens:                         # the default layout remembers the builder's own folders
    for area in scr.areas:
        for sp in area.spaces:
            if sp.type == 'FILE_BROWSER' and sp.params: sp.params.directory = b'/' * 900; sp.params.directory = b'//'
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, 'meow_cat.blend'), compress=True)
print('BUILT', len(V), 'verts')
