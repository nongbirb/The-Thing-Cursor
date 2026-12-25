"""Sculpts, rigs, animates, and exports Nyaoha (Sprigatito) for Meow Cursor.
Run inside Blender (or via MCP): builds art/nyaoha.blend and exports assets/nyaoha3d.bin.
Uses exact Cat skeleton so all 32 quadruped animations from art/anims.py apply naturally,
with Nyaoha's high-craft sculpted ears, cheek tufts, razor-sharp 4-petal leaf mask,
glossy multi-layered magenta-pink eyes, 3D layered leaf collar, and plump fluffy leaf tail.
"""
import bpy
import bmesh
import math
import os
import struct
import sys
import zlib
import numpy as np
import openvdb as vdb
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import anims

RATE = 50
KEY_LIGHT = Vector((-0.22, -0.62, 0.75)).normalized()

# Material IDs matching src/Live.cs CatF shader:
# 0=Base(NyaohaMint), 5=White, 6=WarmInk, 10=NyaohaGreen, 11=NyaohaDark, 12=NyaohaMintIn,
# 13=NyaohaEye, 14=NyaohaEyeLo, 15=NyaohaPink, 16=NyaohaMouthDark
MAT_ID = {
    'NyaohaMint':      0,
    'White':           5,
    'WarmInk':         6,
    'NyaohaGreen':     10,
    'NyaohaDark':      11,
    'NyaohaMintIn':    12,
    'NyaohaEye':       13,
    'NyaohaEyeLo':     14,
    'NyaohaPink':      15,
    'NyaohaMouthDark': 16,
}

SHADED_MATS = {'NyaohaMint', 'NyaohaGreen'}

def clear_scene():
    for o in list(bpy.data.objects): bpy.data.objects.remove(o, do_unlink=True)
    for m in list(bpy.data.meshes): bpy.data.meshes.remove(m, do_unlink=True)
    for c in list(bpy.data.curves): bpy.data.curves.remove(c, do_unlink=True)
    for a in list(bpy.data.armatures): bpy.data.armatures.remove(a, do_unlink=True)
    for mat in list(bpy.data.materials): bpy.data.materials.remove(mat, do_unlink=True)
    for act in list(bpy.data.actions): bpy.data.actions.remove(act, do_unlink=True)

def link(o, parent=None):
    bpy.context.collection.objects.link(o)
    if parent is not None: o.parent = parent
    return o

def make_preview_mat(name, rgb):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    em = nt.nodes.new('ShaderNodeEmission')
    em.inputs['Color'].default_value = (*rgb, 1.0)
    nt.links.new(em.outputs['Emission'], out.inputs['Surface'])
    return m

# ------------------------------------------------------------------ SDF & Mesh Helpers
def ell(p, c, r):
    c = np.array(c, dtype=np.float32); r = np.array(r, dtype=np.float32)
    q = (p - c) / r
    k0 = np.linalg.norm(q, axis=-1)
    k1 = np.linalg.norm(q / r, axis=-1)
    return k0 * (k0 - 1.0) / np.maximum(k1, 1e-6)

def capsule(p, a, b, ra, rb, flat=1.0):
    a = np.array(a, dtype=np.float32); b = np.array(b, dtype=np.float32)
    ba = b - a; pa = p - a
    h = np.clip((pa @ ba) / max(float(ba @ ba), 1e-8), 0.0, 1.0)
    d = pa - h[..., None] * ba
    if flat != 1.0:
        d = d * np.array([1.0, 1.0 / flat, 1.0], dtype=np.float32)
    return np.linalg.norm(d, axis=-1) - (ra + (rb - ra) * h)

def smin(a, b, k):
    h = np.maximum(k - np.abs(a - b), 0.0) / k
    return np.minimum(a, b) - h * h * k * 0.25

def make_loft_petal(name, spine_pts, width_pts, thick_pts, mat, segs_u=14, ref_vec=(0, -1, 0), subsurf=1):
    n_s = len(spine_pts)
    bm = bmesh.new()
    rings = []
    ref = Vector(ref_vec).normalized()
    for i in range(n_s):
        p = Vector(spine_pts[i])
        if i == 0: tang = (Vector(spine_pts[1]) - p).normalized()
        elif i == n_s - 1: tang = (p - Vector(spine_pts[i - 1])).normalized()
        else: tang = (Vector(spine_pts[i + 1]) - Vector(spine_pts[i - 1])).normalized()
        side = tang.cross(ref)
        if side.length < 1e-4: side = tang.cross(Vector((1, 0, 0)))
        side.normalize()
        up = side.cross(tang).normalized()
        w = width_pts[i]; th = thick_pts[i]
        ring = [bm.verts.new(p + side * (math.cos(2*math.pi*j/segs_u) * w) + up * (math.sin(2*math.pi*j/segs_u) * th))
                for j in range(segs_u)]
        rings.append(ring)
    for i in range(n_s - 1):
        for j in range(segs_u):
            jn = (j + 1) % segs_u
            bm.faces.new((rings[i][j], rings[i][jn], rings[i + 1][jn], rings[i + 1][j]))
    v0 = bm.verts.new(Vector(spine_pts[0]))
    v1 = bm.verts.new(Vector(spine_pts[-1]))
    for j in range(segs_u):
        jn = (j + 1) % segs_u
        bm.faces.new((v0, rings[0][jn], rings[0][j]))
        bm.faces.new((v1, rings[-1][j], rings[-1][jn]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); me.update()
    obj = link(bpy.data.objects.new(name, me))
    obj.data.materials.append(mat)
    for p in me.polygons: p.use_smooth = True
    if subsurf > 0:
        m = obj.modifiers.new('Subsurf', 'SUBSURF'); m.levels = subsurf; m.render_levels = subsurf
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.modifier_apply(modifier='Subsurf')
    return obj

def quad_sample(p0, p1, p2, steps=14):
    return [((1-t)**2*p0[0] + 2*(1-t)*t*p1[0] + t*t*p2[0], (1-t)**2*p0[1] + 2*(1-t)*t*p1[1] + t*t*p2[1])
            for t in (i / steps for i in range(steps + 1))]

def cubic_sample(p0, p1, p2, p3, steps=14):
    res = []
    for i in range(steps + 1):
        t = i / steps; u = 1.0 - t
        res.append((u**3*p0[0] + 3*u*u*t*p1[0] + 3*u*t*t*p2[0] + t**3*p3[0],
                    u**3*p0[1] + 3*u*u*t*p1[1] + 3*u*t*t*p2[1] + t**3*p3[1]))
    return res

def oval_ring(cx, cz, rx, rz, rot_deg=0.0, segs=28):
    rad = math.radians(rot_deg); ca, sa = math.cos(rad), math.sin(rad)
    return [(cx + math.cos(2*math.pi*i/segs)*rx*ca - math.sin(2*math.pi*i/segs)*rz*sa,
             cz + math.cos(2*math.pi*i/segs)*rx*sa + math.sin(2*math.pi*i/segs)*rz*ca)
            for i in range(segs)]

def build_nyaoha():
    clear_scene()
    M = {
        'NyaohaMint':      make_preview_mat('NyaohaMint',      (0.835, 0.935, 0.755)),
        'NyaohaMintIn':    make_preview_mat('NyaohaMintIn',    (0.765, 0.895, 0.675)),
        'NyaohaGreen':     make_preview_mat('NyaohaGreen',     (0.395, 0.695, 0.235)),
        'NyaohaDark':      make_preview_mat('NyaohaDark',      (0.165, 0.345, 0.105)),
        'NyaohaEye':       make_preview_mat('NyaohaEye',       (0.880, 0.295, 0.545)),
        'NyaohaEyeLo':     make_preview_mat('NyaohaEyeLo',     (0.968, 0.605, 0.755)),
        'NyaohaPink':      make_preview_mat('NyaohaPink',      (0.960, 0.525, 0.655)),
        'NyaohaMouthDark': make_preview_mat('NyaohaMouthDark', (0.585, 0.215, 0.325)),
        'WarmInk':         make_preview_mat('WarmInk',         (0.205, 0.130, 0.095)),
        'White':           make_preview_mat('White',           (1.0, 1.0, 1.0)),
    }

    # Tail spline matching Cat's 6 tail bones (plump upward-curling leaf tail!)
    TAIL = [(0, .31, .34), (0, .41, .42), (0, .48, .53), (0, .50, .64), (0, .47, .75), (0, .41, .84), (0, .33, .90)]
    TAIL_W = [.056, .095, .138, .150, .128, .072, .012]
    TAIL_T = [.054, .088, .126, .136, .116, .064, .010]

    # ------------------------------------------------------------------ 1. Main Body SDF (Head + Blended Cheek Tufts + Torso + Legs)
    def body_parts(p):
        P = {
            'hips':  ell(p, (0,  0.20, 0.305), (0.172, 0.175, 0.168)),
            'spine': ell(p, (0,  0.04, 0.315), (0.160, 0.205, 0.160)),
            'chest': ell(p, (0, -0.12, 0.335), (0.166, 0.165, 0.175)),
            'neck':  capsule(p, (0, -0.13, 0.43), (0, -0.19, 0.55), 0.136, 0.145),
        }
        # Big soft round kitten head + seamlessly blended curved 3-tuft cheek fur!
        hd = ell(p, (0, -0.22, 0.680), (0.286, 0.250, 0.232))
        for s in (-1, 1):
            t1 = smin(capsule(p, (s*0.21, -0.22, 0.650), (s*0.33, -0.215, 0.678), 0.052, 0.036),
                      capsule(p, (s*0.33, -0.215, 0.678), (s*0.415, -0.210, 0.728), 0.036, 0.013), 0.018)
            t2 = smin(capsule(p, (s*0.22, -0.22, 0.610), (s*0.35, -0.215, 0.618), 0.054, 0.036),
                      capsule(p, (s*0.35, -0.215, 0.618), (s*0.435, -0.210, 0.630), 0.036, 0.013), 0.018)
            t3 = smin(capsule(p, (s*0.20, -0.22, 0.573), (s*0.31, -0.215, 0.548), 0.048, 0.032),
                      capsule(p, (s*0.31, -0.215, 0.548), (s*0.380, -0.210, 0.500), 0.032, 0.012), 0.018)
            hd = smin(hd, np.minimum(np.minimum(t1, t2), t3), 0.042)
        P['head'] = hd
        for s, n in ((1, 'L'), (-1, 'R')):
            P['arm.' + n]   = capsule(p, (s * 0.094, -0.135, 0.30), (s * 0.094, -0.148, 0.165), 0.070, 0.058)
            P['fore.' + n]  = capsule(p, (s * 0.094, -0.148, 0.165), (s * 0.094, -0.162, 0.064), 0.058, 0.050)
            P['fpaw.' + n]  = ell(p, (s * 0.094, -0.194, 0.050), (0.055, 0.074, 0.048))
            P['thigh.' + n] = smin(ell(p, (s * 0.102, 0.220, 0.24), (0.080, 0.110, 0.115)),
                                   capsule(p, (s * 0.100, 0.225, 0.20), (s * 0.098, 0.258, 0.125), 0.070, 0.054), 0.045)
            P['shin.' + n]  = capsule(p, (s * 0.098, 0.262, 0.125), (s * 0.096, 0.258, 0.064), 0.055, 0.050)
            P['hpaw.' + n]  = ell(p, (s * 0.096, 0.218, 0.050), (0.056, 0.076, 0.048))
        return P

    def body_sdf(p):
        P = body_parts(p)
        d = smin(smin(P['hips'], P['spine'], 0.085), P['chest'], 0.085)
        d = smin(smin(d, P['neck'], 0.075), P['head'], 0.080)
        out = d
        for n in 'LR':
            fl = smin(smin(P['arm.' + n], P['fore.' + n], 0.035), P['fpaw.' + n], 0.038)
            hl = smin(smin(P['thigh.' + n], P['shin.' + n], 0.035), P['hpaw.' + n], 0.038)
            out = np.minimum(out, smin(d, fl, 0.055))
            out = np.minimum(out, smin(d, hl, 0.055))
        return out

    VOX = 0.0115
    lo, hi = np.array([-0.48, -0.52, -0.02], 'f4'), np.array([0.48, 0.44, 0.96], 'f4')
    nc = np.ceil((hi - lo) / VOX).astype(int)
    grid_p = np.stack(np.meshgrid(*[lo[i] + VOX * np.arange(nc[i], dtype=np.float32) for i in range(3)], indexing='ij'), -1)
    field = body_sdf(grid_p).astype(np.float32)
    vgrid = vdb.FloatGrid(1.0); vgrid.copyFromArray(np.clip(field, -0.05, 0.05))
    pts, quads = vgrid.convertToQuads(0.0)
    pts = pts * VOX + lo; quads = quads[:, ::-1]

    me = bpy.data.meshes.new('NyaohaBody')
    me.from_pydata(pts.tolist(), [], quads.tolist())
    bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free(); me.update()
    body_obj = link(bpy.data.objects.new('NyaohaBody', me))
    body_obj.data.materials.append(M['NyaohaMint'])
    for p in me.polygons: p.use_smooth = True
    sm = body_obj.modifiers.new('Smooth', 'SMOOTH'); sm.factor = 0.5; sm.iterations = 3
    bpy.context.view_layer.objects.active = body_obj
    bpy.ops.object.modifier_apply(modifier='Smooth')
    bpy.context.view_layer.update()

    # ------------------------------------------------------------------ 2. Rig (Exact Cat Skeleton for anims.py!)
    EYE_Z, EYE_X = 0.658, 0.122
    BONES = [
        ('dir',   (0, 0, 0),     (0, 0, .1),    None),
        ('root',  (0, .08, 0),   (0, .08, .1),  'dir'),
        ('body',  (0, .08, .33), (0, .08, .43), 'root'),
        ('hips',  (0, .15, .33), (0, .33, .33), 'body'),
        ('spine', (0, .15, .33), (0, -.02, .34), 'body'),
        ('chest', (0, -.02, .34), (0, -.14, .41), 'spine'),
        ('neck',  (0, -.14, .41), (0, -.20, .55), 'chest'),
        ('head',  (0, -.20, .55), (0, -.24, .80), 'neck'),
    ]
    for s, k in ((1, 'L'), (-1, 'R')):
        BONES += [
            ('ear.' + k,   (s * .160, -.205, .80), (s * .268, -.190, 1.135), 'head'),
            ('arm.' + k,   (s * .094, -.130, .30), (s * .094, -.145, .165),  'chest'),
            ('fore.' + k,  (s * .094, -.145, .165),(s * .094, -.160, .050),  'arm.' + k),
            ('fpaw.' + k,  (s * .094, -.160, .050),(s * .094, -.240, .042),  'fore.' + k),
            ('thigh.' + k, (s * .100,  .245, .27), (s * .098,  .235, .155),  'hips'),
            ('shin.' + k,  (s * .098,  .235, .155),(s * .096,  .270, .050),  'thigh.' + k),
            ('hpaw.' + k,  (s * .096,  .270, .050),(s * .096,  .180, .042),  'shin.' + k),
            ('ik_f.' + k,  (s * .094, -.160, .050),(s * .094, -.240, .042),  'root'),
            ('ik_h.' + k,  (s * .096,  .270, .050),(s * .096,  .180, .042),  'root'),
        ]
    for i in range(6):
        BONES.append(('tail%d' % (i + 1), TAIL[i], TAIL[i + 1], 'tail%d' % i if i else 'hips'))
    FACE = ['eyes', 'pupils', 'eyes_happy', 'eyes_shut', 'eyes_dizzy', 'mouth', 'mouth_open']
    for f in FACE:
        z = 0.565 if f.startswith('mouth') else EYE_Z
        BONES.append((f, (0, -.42, z), (0, -.42, z + .08), 'head'))

    ad = bpy.data.armatures.new('NyaohaRig')
    rig = link(bpy.data.objects.new('NyaohaRig', ad))
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='EDIT')
    for name, h, t, par in BONES:
        b = ad.edit_bones.new(name); b.head, b.tail = h, t
        if par: b.parent = ad.edit_bones[par]
        if name[1:4] == 'paw': b.inherit_scale = 'NONE'
    bpy.ops.object.mode_set(mode='OBJECT')
    for name in ['dir', 'root', 'body', 'ik_f.L', 'ik_f.R', 'ik_h.L', 'ik_h.R']:
        ad.bones[name].use_deform = False
    for name in FACE:
        ad.bones[name].use_deform = True
    for k in 'LR':
        for low, tgt, paw in (('fore.', 'ik_f.', 'fpaw.'), ('shin.', 'ik_h.', 'hpaw.')):
            c = rig.pose.bones[low + k].constraints.new('IK')
            c.target, c.subtarget, c.chain_count = rig, tgt + k, 2
            for b in (rig.pose.bones[low + k], rig.pose.bones[low + k].parent): b.ik_stretch = .25
            c = rig.pose.bones[paw + k].constraints.new('COPY_ROTATION')
            c.target, c.subtarget = rig, tgt + k
    for b in rig.pose.bones: b.rotation_mode = 'QUATERNION'

    # Skin main body cleanly; CRITICAL: lock front face dome 100% to 'head' so mask/eyes NEVER shear/clip while running!
    V = np.array([v.co for v in body_obj.data.vertices], 'f4')
    P = body_parts(V)
    bnames = list(P)
    D = np.stack([P[k] for k in bnames], 1)
    W = np.exp(-(D - D.min(1, keepdims=True)) / 0.011)
    W /= W.sum(1, keepdims=True)
    E = np.array([e.vertices[:] for e in body_obj.data.edges])
    deg = np.bincount(E.ravel(), minlength=len(V))[:, None]
    for _ in range(12):
        S = np.zeros_like(W)
        np.add.at(S, E[:, 0], W[E[:, 1]]); np.add.at(S, E[:, 1], W[E[:, 0]])
        W = 0.5 * W + 0.5 * S / np.maximum(deg, 1)
    # Lock front face dome & cheeks 100% to 'head' bone!
    head_idx = bnames.index('head')
    face_lock = (V[:, 2] > 0.53) & (V[:, 1] < -0.24)
    W[face_lock, :] = 0.0; W[face_lock, head_idx] = 1.0
    W[W < 0.02] = 0.0; W /= W.sum(1, keepdims=True)
    for j, name in enumerate(bnames):
        vg = body_obj.vertex_groups.new(name=name)
        for i in np.nonzero(W[:, j])[0]: vg.add([int(i)], float(W[i, j]), 'REPLACE')
    body_obj.modifiers.new('Rig', 'ARMATURE').object = rig

    all_objs = [body_obj]

    def bind_single(obj, bone_name):
        obj.vertex_groups.new(name=bone_name).add(range(len(obj.data.vertices)), 1.0, 'REPLACE')
        obj.modifiers.new('Rig', 'ARMATURE').object = rig
        all_objs.append(obj)
        return obj

    # ------------------------------------------------------------------ 3. Sculpted Clean 3D Ears (bound to ear.L / ear.R)
    for s, k in ((1, 'L'), (-1, 'R')):
        eb_sp = [(s*.155, -.195, .795), (s*.195, -.190, .920), (s*.242, -.186, 1.050), (s*.268, -.184, 1.135)]
        bind_single(make_loft_petal(f'EarBack_{k}', eb_sp, [.145, .132, .084, .018], [.052, .044, .028, .010],
                                    M['NyaohaMint'], segs_u=14, ref_vec=(0, -1, 0), subsurf=1), 'ear.' + k)
        ef_sp = [(s*.160, -.218, .805), (s*.198, -.214, .925), (s*.244, -.208, 1.052), (s*.268, -.202, 1.135)]
        bind_single(make_loft_petal(f'EarFront_{k}', ef_sp, [.140, .128, .080, .016], [.036, .032, .022, .008],
                                    M['NyaohaGreen'], segs_u=14, ref_vec=(0, -1, 0), subsurf=1), 'ear.' + k)
        # Inner pale-mint ear triangle + crisp dark-green border (cleanly proud of EarFront -> zero speckles!)
        p_a = Vector((s*.115, -.258, .860)); p_b = Vector((s*.236, -.250, .827)); p_c = Vector((s*.246, -.240, 1.048))
        tri_pts = [p_a, p_b, p_c]
        bm_e = bmesh.new()
        vc = bm_e.verts.new((p_a + p_b + p_c) / 3.0 + Vector((0, -0.010, 0)))
        vr = [bm_e.verts.new(p) for p in tri_pts]
        for i in range(3): bm_e.faces.new((vc, vr[i], vr[(i + 1) % 3]))
        bmesh.ops.recalc_face_normals(bm_e, faces=bm_e.faces)
        me_e = bpy.data.meshes.new(f'EarIn_{k}'); bm_e.to_mesh(me_e); bm_e.free(); me_e.update()
        eo = link(bpy.data.objects.new(f'EarIn_{k}', me_e)); eo.data.materials.append(M['NyaohaMintIn'])
        bind_single(eo, 'ear.' + k)
        # Border ribbon as mesh
        ec = bpy.data.curves.new(f'EarBord_{k}', 'CURVE'); ec.dimensions = '3D'
        ec.bevel_depth = 0.0062; ec.bevel_resolution = 3; ec.use_fill_caps = True
        sp = ec.splines.new('POLY'); sp.points.add(2); sp.use_cyclic_u = True
        for i, p in enumerate(tri_pts): sp.points[i].co = (p.x, p.y - 0.008, p.z, 1.0)
        eb_obj = link(bpy.data.objects.new(f'EarBord_{k}', ec)); eb_obj.data.materials.append(M['NyaohaDark'])
        bpy.context.view_layer.objects.active = eb_obj; eb_obj.select_set(True)
        bpy.ops.object.convert(target='MESH'); eb_obj.select_set(False)
        bind_single(eb_obj, 'ear.' + k)

    # ------------------------------------------------------------------ 4. Continuous Smooth 360-deg Draped Botanical Leaf Capelet + Pale-Mint Center Chest Ruff!
    # Built as ONE silky-smooth closed Subsurf bell-skirt draping naturally DOWN over the chest & shoulders
    # (NEVER stiff sticks sticking forward out of the chin!), smoothly weighted to 'neck' (72%) + 'head' (28%)
    # so it flows organically in standing, walking, running, AND sitting without disappearing or jutting out!
    def build_capelet(name, mat, z_top, r_top_x, r_top_y, cy_center, phi_max, segs_u, segs_v, flare_fn, drop_fn, thick_top=0.018, thick_bot=0.008, closed_ring=True):
        bm_c = bmesh.new()
        outer_rings, inner_rings = [], []
        n_u = segs_u if closed_ring else segs_u + 1
        for iv in range(segs_v + 1):
            v = iv / segs_v
            # Smooth S-drape down over the shoulders/chest (gentle bell curve, NEVER flat horizontal!)
            sv = math.sin(v * math.pi * 0.5)
            th = thick_top * (1.0 - v) + thick_bot * v
            ro, ri = [], []
            for iu in range(n_u):
                phi = (2.0 * math.pi * iu / segs_u) if closed_ring else (-phi_max + 2.0 * phi_max * iu / segs_u)
                # phi = 0 is FRONT (-Y), +-pi/2 is SIDES (+-X), pi is BACK (+Y)
                fl = flare_fn(phi)
                dr = drop_fn(phi)
                rx = r_top_x + fl * sv
                ry = r_top_y + fl * sv
                # Smooth downward drape curving gently inward at very tip so it hugs the chest plushly!
                inward = -0.012 * (v ** 3)
                sx_dir = math.sin(phi)
                sy_dir = -math.cos(phi)
                z = z_top - dr * (v ** 1.08)
                x_out = sx_dir * (rx + inward + th * 0.5)
                y_out = cy_center + sy_dir * (ry + inward + th * 0.5)
                x_in  = sx_dir * max(0.02, rx + inward - th * 0.5)
                y_in  = cy_center + sy_dir * max(0.02, ry + inward - th * 0.5)
                ro.append(bm_c.verts.new(Vector((x_out, y_out, z))))
                ri.append(bm_c.verts.new(Vector((x_in,  y_in,  z + th * 0.15))))
            outer_rings.append(ro); inner_rings.append(ri)
        u_pairs = [(i, (i + 1) % n_u) for i in range(segs_u)] if closed_ring else [(i, i + 1) for i in range(segs_u)]
        for iv in range(segs_v):
            for i0, i1 in u_pairs:
                bm_c.faces.new((outer_rings[iv][i0], outer_rings[iv + 1][i0], outer_rings[iv + 1][i1], outer_rings[iv][i1]))
                bm_c.faces.new((inner_rings[iv][i1], inner_rings[iv + 1][i1], inner_rings[iv + 1][i0], inner_rings[iv][i0]))
        # Close top rim and soft scalloped bottom hem
        for i0, i1 in u_pairs:
            bm_c.faces.new((inner_rings[0][i0], outer_rings[0][i0], outer_rings[0][i1], inner_rings[0][i1]))
            bm_c.faces.new((outer_rings[-1][i0], inner_rings[-1][i0], inner_rings[-1][i1], outer_rings[-1][i1]))
        if not closed_ring:
            for iv in range(segs_v):
                bm_c.faces.new((inner_rings[iv][0], inner_rings[iv + 1][0], outer_rings[iv + 1][0], outer_rings[iv][0]))
                bm_c.faces.new((outer_rings[iv][-1], outer_rings[iv + 1][-1], inner_rings[iv + 1][-1], inner_rings[iv][-1]))
        bmesh.ops.recalc_face_normals(bm_c, faces=bm_c.faces)
        me_c = bpy.data.meshes.new(name); bm_c.to_mesh(me_c); bm_c.free(); me_c.update()
        o = link(bpy.data.objects.new(name, me_c)); o.data.materials.append(mat)
        for p in me_c.polygons: p.use_smooth = True
        m_sub = o.modifiers.new('Subsurf', 'SUBSURF'); m_sub.levels = 1; m_sub.render_levels = 1
        bpy.context.view_layer.objects.active = o; bpy.ops.object.modifier_apply(modifier='Subsurf')
        return o

    # Lush 360-deg green leaf capelet: soft wide 5-petal scalloped hem across chest & shoulders, clean short nape rim in back!
    def green_flare(phi):
        front = max(0.0, math.cos(phi))
        side  = abs(math.sin(phi))
        # Subtle petal flare at the 5 soft leaf lobes — hugs chest smoothly (max front y ~ -0.365, well behind muzzle!)
        petal = 0.016 * (0.5 + 0.5 * math.cos(5.0 * phi)) * (0.3 + 0.7 * front)
        return 0.028 + 0.044 * front + 0.030 * side + petal

    def green_drop(phi):
        front = max(0.0, math.cos(phi))
        # 5 lush organic rounded leaf scallops draping softly down the chest & over shoulders (longest center petal ~0.20 drop!)
        petal = 0.064 * (0.5 + 0.5 * math.cos(5.0 * phi)) ** 1.35 * (0.30 + 0.70 * front)
        return 0.062 + 0.105 * (front ** 1.05) + petal

    cape_green = build_capelet(
        'LeafCapelet', M['NyaohaGreen'],
        z_top=0.514, r_top_x=0.148, r_top_y=0.156, cy_center=-0.168,
        phi_max=math.pi, segs_u=48, segs_v=5,
        flare_fn=green_flare, drop_fn=green_drop,
        thick_top=0.020, thick_bot=0.011, closed_ring=True
    )

    # Soft overlapping 3-point pale-mint center chest tuft hugging smoothly on top of the green capelet!
    def mint_flare(phi):
        front = max(0.0, math.cos(phi))
        return 0.052 + 0.036 * front

    def mint_drop(phi):
        # 3 soft pointed center fur scallops across front +-58 deg!
        edge_taper = max(0.0, math.cos(phi * 1.55))
        lobe = 0.036 * (0.5 + 0.5 * math.cos(5.5 * phi))
        return (0.056 + 0.048 * edge_taper + lobe) * (0.35 + 0.65 * edge_taper)

    cape_mint = build_capelet(
        'MintChestTuft', M['NyaohaMint'],
        z_top=0.520, r_top_x=0.156, r_top_y=0.170, cy_center=-0.172,
        phi_max=math.radians(56), segs_u=22, segs_v=4,
        flare_fn=mint_flare, drop_fn=mint_drop,
        thick_top=0.016, thick_bot=0.008, closed_ring=False
    )

    # Smooth organic weighting across neck (58%) + head (42%): drapes proudly down the chest in BOTH sitting AND standing/side view!
    for co in (cape_green, cape_mint):
        vg_n = co.vertex_groups.new(name='neck')
        vg_h = co.vertex_groups.new(name='head')
        for v in co.data.vertices:
            wh = float(np.clip((v.co.z - 0.30) / 0.24, 0.36, 0.50))
            vg_h.add([v.index], wh, 'REPLACE')
            vg_n.add([v.index], 1.0 - wh, 'REPLACE')
        co.modifiers.new('Rig', 'ARMATURE').object = rig
        all_objs.append(co)

    # ------------------------------------------------------------------ 5. Plump Fluffy Leaf Tail (smoothly weighted to tail1..tail6!)
    tail_obj = make_loft_petal('NyaohaTail', TAIL, TAIL_W, TAIL_T, M['NyaohaMint'], segs_u=14, ref_vec=(1, 0, 0), subsurf=1)
    t_vgs = [tail_obj.vertex_groups.new(name=f'tail{i+1}') for i in range(6)]
    t_segs = [(np.array(TAIL[i], 'f4'), np.array(TAIL[i+1], 'f4')) for i in range(6)]
    for v in tail_obj.data.vertices:
        p = np.array(v.co, 'f4')
        dists = []
        for a, b in t_segs:
            ba = b - a; h = float(np.clip(((p - a) @ ba) / max(float(ba @ ba), 1e-8), 0.0, 1.0))
            dists.append(float(np.linalg.norm(p - (a + h * ba))))
        d_arr = np.array(dists, 'f4')
        w_arr = np.exp(-(d_arr - d_arr.min()) / 0.055)
        w_arr /= w_arr.sum()
        for idx_t in range(6):
            if w_arr[idx_t] > 0.02:
                t_vgs[idx_t].add([v.index], float(w_arr[idx_t]), 'REPLACE')
    tail_obj.modifiers.new('Rig', 'ARMATURE').object = rig
    all_objs.append(tail_obj)

    # ------------------------------------------------------------------ 6. Razor-Sharp 4-Petal Leaf Mask & Expressive Face Decals!
    bpy.context.view_layer.update()
    def proj(x, z, offset=0.006):
        hit, loc, norm, _ = body_obj.ray_cast(Vector((x, -1.2, z)), Vector((0, 1, 0)))
        if hit: return loc + (norm * 0.6 + Vector((0, -0.4, 0))).normalized() * offset
        return Vector((x, -0.46, z))

    def build_patch(name, xz_ring, mat_name, bone, offset, rings_in=4, center_xz=None):
        me_p = bpy.data.meshes.new(name); bm_p = bmesh.new(); n = len(xz_ring)
        cx, cz = (sum(p[0] for p in xz_ring)/n, sum(p[1] for p in xz_ring)/n) if center_xz is None else center_xz
        vc = bm_p.verts.new(proj(cx, cz, offset))
        rv = [[bm_p.verts.new(proj(cx + (x - cx)*r/rings_in, cz + (z - cz)*r/rings_in, offset)) for (x, z) in xz_ring]
              for r in range(1, rings_in + 1)]
        for i in range(n): bm_p.faces.new((vc, rv[0][i], rv[0][(i+1)%n]))
        for r in range(rings_in - 1):
            for i in range(n):
                inext = (i + 1) % n
                bm_p.faces.new((rv[r][i], rv[r+1][i], rv[r+1][inext], rv[r][inext]))
        bmesh.ops.recalc_face_normals(bm_p, faces=bm_p.faces)
        bm_p.to_mesh(me_p); bm_p.free(); me_p.update()
        o = link(bpy.data.objects.new(name, me_p)); o.data.materials.append(M[mat_name])
        for p in me_p.polygons: p.use_smooth = True
        return bind_single(o, bone)

    def build_stroke(name, xz_pts, rad, mat_name, bone, offset, closed=False):
        pts3 = [proj(x, z, offset) for (x, z) in xz_pts]
        c = bpy.data.curves.new(name, 'CURVE'); c.dimensions = '3D'
        c.bevel_depth = rad; c.bevel_resolution = 3; c.use_fill_caps = True
        sp = c.splines.new('POLY'); sp.points.add(len(pts3) - 1); sp.use_cyclic_u = closed
        for i, pt in enumerate(pts3): sp.points[i].co = (pt.x, pt.y, pt.z, 1.0)
        o = link(bpy.data.objects.new(name, c)); o.data.materials.append(M[mat_name])
        bpy.context.view_layer.objects.active = o; o.select_set(True)
        bpy.ops.object.convert(target='MESH'); o.select_set(False)
        return bind_single(o, bone)

    # Permanent 4-petal green leaf mask on 'head' (stays intact even when Ditto transforms into Nyaoha!)
    mask_r = (
        cubic_sample((0.0, 0.740), (0.026, 0.773), (0.070, 0.826), (0.128, 0.820), 12) +
        cubic_sample((0.128, 0.820), (0.168, 0.810), (0.178, 0.768), (0.172, 0.730), 8)[1:] +
        cubic_sample((0.172, 0.730), (0.210, 0.733), (0.238, 0.713), (0.242, 0.679), 8)[1:] +
        cubic_sample((0.242, 0.679), (0.234, 0.621), (0.182, 0.579), (0.110, 0.569), 10)[1:] +
        cubic_sample((0.110, 0.569), (0.090, 0.533), (0.048, 0.521), (0.0, 0.521), 8)[1:]
    )
    mask_ring = mask_r + [(-x, z) for (x, z) in reversed(mask_r[1:-1])]
    build_patch('LeafMask', mask_ring, 'NyaohaGreen', 'head', 0.005, rings_in=5, center_xz=(0, 0.652))
    build_stroke('LeafMaskRim', mask_ring, 0.0050, 'NyaohaDark', 'head', 0.0072, closed=True)

    # Default HUGE glossy magenta-pink eyes ('eyes' = rim+white+iris+glow, 'pupils' = pupil+sparkles so eyes look around!)
    for s, k in ((1, 'L'), (-1, 'R')):
        ex = s * EYE_X; tilt = -11.0 * s
        build_patch(f'EyeRim_{k}', oval_ring(ex, EYE_Z, 0.084, 0.096, tilt, 28), 'NyaohaDark', 'eyes', 0.0078, rings_in=2)
        build_patch(f'EyeW_{k}',   oval_ring(ex, EYE_Z, 0.076, 0.088, tilt, 28), 'White',      'eyes', 0.0094, rings_in=2)
        build_patch(f'EyeIr_{k}',  oval_ring(ex - s*.016, EYE_Z - .002, 0.058, 0.076, tilt, 26), 'NyaohaEye',   'eyes', 0.0110, rings_in=2)
        build_patch(f'EyeLo_{k}',  oval_ring(ex - s*.016, EYE_Z - .027, 0.044, 0.037, tilt, 20), 'NyaohaEyeLo', 'eyes', 0.0122, rings_in=1)
        build_patch(f'EyePu_{k}',  oval_ring(ex - s*.018, EYE_Z - .002, 0.029, 0.051, tilt, 22), 'WarmInk', 'pupils', 0.0136, rings_in=1)
        build_patch(f'EyeH1_{k}',  oval_ring(ex - s*.006 - .015, EYE_Z + .031, 0.019, 0.021, 0, 16), 'White', 'pupils', 0.0152, rings_in=1)
        build_patch(f'EyeH2_{k}',  oval_ring(ex - s*.018 + .013, EYE_Z - .029, 0.008, 0.008, 0, 12), 'White', 'pupils', 0.0152, rings_in=1)
        # Happy '^ ^' eyes
        build_stroke(f'EyeHap_{k}', quad_sample((ex - .056, EYE_Z - .012), (ex, EYE_Z + .042), (ex + .056, EYE_Z - .012), 14),
                     0.0094, 'WarmInk', 'eyes_happy', 0.0125)
        # Shut '︶ ︶' sleepy eyes
        build_stroke(f'EyeSh_{k}', quad_sample((ex - .054, EYE_Z + .006), (ex, EYE_Z - .032), (ex + .054, EYE_Z + .006), 14),
                     0.0090, 'WarmInk', 'eyes_shut', 0.0125)
        # Dizzy 'X X' eyes
        build_stroke(f'EyeDz1_{k}', [(ex - .042, EYE_Z + .042), (ex + .042, EYE_Z - .042)], 0.0095, 'WarmInk', 'eyes_dizzy', 0.0125)
        build_stroke(f'EyeDz2_{k}', [(ex - .042, EYE_Z - .042), (ex + .042, EYE_Z + .042)], 0.0095, 'WarmInk', 'eyes_dizzy', 0.0125)

    # Nose + ':3' closed mouth on 'mouth', Nose + open happy pink smile on 'mouth_open'
    # (Both start with 'mouth' so Ditto-Nyaoha cleanly suppresses Nyaoha's nose & mouth!)
    n_ring = [(-0.021, 0.601), (0.021, 0.601), (0.0, 0.581)]
    for mb in ('mouth', 'mouth_open'):
        build_patch(f'Nose_{mb}', n_ring, 'NyaohaPink', mb, 0.0115, rings_in=1)
        build_stroke(f'NoseR_{mb}', n_ring, 0.0038, 'WarmInk', mb, 0.0126, closed=True)
    wl = quad_sample((-0.058, 0.565), (-0.028, 0.543), (0.0, 0.565), 10)
    wr = quad_sample((0.0, 0.565), (0.028, 0.543), (0.058, 0.565), 10)
    build_stroke('MouthW', wl + wr[1:], 0.0070, 'WarmInk', 'mouth', 0.0128)
    m_ring = (quad_sample((-0.050, 0.571), (0.0, 0.565), (0.050, 0.571), 10) +
              quad_sample((0.050, 0.571), (0.0, 0.502), (-0.050, 0.571), 12)[1:-1])
    build_patch('MouthOpenBg', m_ring, 'NyaohaMouthDark', 'mouth_open', 0.010, rings_in=2, center_xz=(0, 0.545))
    t_ring = (quad_sample((-0.034, 0.549), (0.0, 0.557), (0.034, 0.549), 8) +
              quad_sample((0.034, 0.549), (0.0, 0.511), (-0.034, 0.549), 8)[1:-1])
    build_patch('MouthOpenTg', t_ring, 'NyaohaPink', 'mouth_open', 0.0118, rings_in=1, center_xz=(0, 0.533))
    build_stroke('MouthOpenR', m_ring, 0.0050, 'WarmInk', 'mouth_open', 0.0130, closed=True)

    # ------------------------------------------------------------------ 7. Export CAT3 Binary (with safe zero-offset hidden face bones + baked plush shade!)
    bones = [b.name for b in rig.data.bones if any(b.name in o.vertex_groups for o in all_objs)]
    assert len(bones) <= 32, f"Too many bones: {len(bones)}"

    pos, att, idx, wgt, mat_arr, tri, base = [], [], [], [], [], [], 0
    for o in all_objs:
        me_o = o.data; me_o.calc_loop_triangles(); n = len(me_o.vertices)
        p = np.empty(n * 3, 'f4'); me_o.vertices.foreach_get('co', p); pos.append(p.reshape(-1, 3))
        m_name = me_o.materials[0].name.split('.')[0]
        a = np.full((n, 5), -0.05, 'f4')
        if m_name in SHADED_MATS:
            # Bake smooth plush 2-tone cel lighting factor in f0.x, opt-in flag f0.w = 1.0!
            nrms = np.empty(n * 3, 'f4'); me_o.vertices.foreach_get('normal', nrms); nrms = nrms.reshape(-1, 3)
            nd = nrms @ np.array([KEY_LIGHT.x, KEY_LIGHT.y, KEY_LIGHT.z], 'f4')
            # Smooth lower shadow (-1..0) and gentle upper highlight (0..+1)
            sh = np.clip((-nd - 0.10) / 0.28, 0.0, 1.0)
            hi = np.clip((nd - 0.62) / 0.18, 0.0, 1.0)
            a[:, 0] = -sh * 0.15 + hi * 0.075   # brightness delta
            a[:, 3] = 1.0                       # enable plush cel shading in CatF!
        att.append(a)
        gi = [bones.index(g.name) if g.name in bones else 0 for g in o.vertex_groups]
        I, W_o = np.zeros((n, 4), 'u1'), np.zeros((n, 4), 'f4')
        for v in me_o.vertices:
            for j, g in enumerate(sorted(v.groups, key=lambda g: -g.weight)[:4]):
                I[v.index, j] = gi[g.group]; W_o[v.index, j] = g.weight
        sW = np.maximum(W_o.sum(1, keepdims=True), 1e-6)
        idx.append(I); wgt.append(W_o / sW)
        mat_arr.append(np.full((n, 1), MAT_ID[m_name], 'f4'))
        t = np.empty(len(me_o.loop_triangles) * 3, 'i4'); me_o.loop_triangles.foreach_get('vertices', t)
        tri.append(t + base); base += n

    # Save clean .blend (scrubbing FILE_BROWSER paths for privacy!)
    for scr in bpy.data.screens:
        for area in scr.areas:
            for sp in area.spaces:
                if sp.type == 'FILE_BROWSER' and sp.params:
                    sp.params.directory = b'/' * 900; sp.params.directory = b'//'
    blend_out = os.path.join(HERE, 'nyaoha.blend')
    bpy.ops.wm.save_as_mainfile(filepath=blend_out, compress=True)

    # Sample all 32 clips from anims.A, keeping hidden face bones at loc=(0,0,0), scale=0.0001!
    def apply_nyaoha(p):
        bs = anims.bones(p)
        hid_safe = (None, None, (0.0001, 0.0001, 0.0001))
        for k in FACE:
            if k in bs and bs[k][2] is not None and bs[k][2][0] < 0.05:
                bs[k] = hid_safe
        for name, (loc, r, sc) in bs.items():
            pb = rig.pose.bones[name]
            B = pb.bone.matrix_local.to_3x3()
            pb.location = B.inverted() @ loc if loc else (0, 0, 0)
            q = (B.inverted() @ r @ B).to_quaternion() if r else Matrix.Identity(3).to_quaternion()
            if q.dot(pb.rotation_quaternion) < 0: q.negate()
            pb.rotation_quaternion = q
            pb.scale = (sc[0], sc[2], sc[1]) if sc else (1, 1, 1)

    for o in all_objs: o.hide_viewport = True
    rig.pose.bones['dir'].rotation_quaternion = (1, 0, 0, 0)

    out = [b'CAT3', struct.pack('<III', len(bones), base, sum(map(len, tri)))]
    for b in bones:
        m = np.array(rig.data.bones[b].matrix_local.inverted(), 'f4')[:3]
        out.append(struct.pack('<B', len(b)) + b.encode() + m.tobytes())
    f = np.hstack([np.vstack(pos), np.vstack(att), np.vstack(mat_arr), np.vstack(wgt)]).astype('<f4')
    out += [f.tobytes(), np.vstack(idx).tobytes(), np.concatenate(tri).astype('<i4').tobytes()]
    out.append(struct.pack('<I', len(anims.A)))
    bad = 0
    for name, (frames, loop, fn) in anims.A.items():
        sec = frames / anims.FPS[name]; n_s = max(8, round(sec * RATE))
        d = np.empty((n_s, len(bones), 10), '<f4')
        for i in range(n_s):
            apply_nyaoha(fn(i / n_s if loop else i / (n_s - 1)))
            bpy.context.view_layer.update()
            for j, b in enumerate(bones):
                p_b, q_b, s_b = rig.pose.bones[b].matrix.decompose()
                d[i, j] = (*p_b, q_b.x, q_b.y, q_b.z, q_b.w, *s_b)
        bad += int((~np.isfinite(d)).sum())
        out.append(struct.pack('<B', len(name)) + name.encode() + struct.pack('<IBfHB', n_s, loop, sec, frames, anims.FPS[name]) + d.tobytes())

    raw = b''.join(out)
    comp = zlib.compressobj(9, zlib.DEFLATED, -15)
    z = comp.compress(raw) + comp.flush()
    bin_out = os.path.join(ROOT, 'assets', 'nyaoha3d.bin')
    with open(bin_out, 'wb') as fp: fp.write(z)
    return {"char": "nyaoha", "bones": len(bones), "verts": base, "raw_kb": len(raw) >> 10, "bin_kb": len(z) >> 10, "bad": bad}

if __name__ == '__main__':
    res = build_nyaoha()
    print('NYAOHA EXPORT:', res)
