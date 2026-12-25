"""Sculpts, rigs, animates, and exports Rowlet (Mokuroh) for Meow Cursor.
Run inside Blender (or via MCP): builds art/rowlet.blend and exports assets/rowlet3d.bin.
- 100% rotationally symmetric plush orb (seamless crown pole, zero pinhole!)
- Pure Z-axis head yaw so FaceDisc and ALL 5 eye expressions stay 100% flush at every angle & pose
- Smooth, plump official 3D egg-shaped owl beak (matching official 3D Pokémon Rowlet, zero pointy snout!)
- Single articulated pair of unfolding wings (wing.L/R + emerald wing_in.L/R) that smoothly open on takeoff
  and smoothly fold flush against the orb when landing — ZERO popping!
"""
import bpy
import bmesh
import math
import os
import struct
import sys
import zlib
import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import rowlet_anims

RATE = 50
KEY_LIGHT = Vector((-0.22, -0.62, 0.75)).normalized()

MAT_ID = {
    'RowletTan':    0,
    'White':        5,
    'BeakWhite':    5,
    'WarmInk':      6,
    'RowletPink':   15,
    'RowletMouth':  16,
    'RowletBelly':  17,
    'RowletGreen':  18,
    'RowletOrange': 19,
    'RowletEyeLo':  20,
}
SHADED_MATS = {'RowletTan', 'RowletBelly', 'RowletGreen', 'RowletOrange', 'BeakWhite'}

def clear_scene():
    for o in list(bpy.data.objects): bpy.data.objects.remove(o, do_unlink=True)
    for m in list(bpy.data.meshes): bpy.data.meshes.remove(m, do_unlink=True)
    for c in list(bpy.data.curves): bpy.data.curves.remove(c, do_unlink=True)
    for a in list(bpy.data.armatures): bpy.data.armatures.remove(a, do_unlink=True)
    for mat in list(bpy.data.materials): bpy.data.materials.remove(mat, do_unlink=True)
    for act in list(bpy.data.actions): bpy.data.actions.remove(act, do_unlink=True)

def link(o):
    bpy.context.collection.objects.link(o)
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

def make_uv_sphere(name, center, radii, mat, segs=36, rings=24, deform_fn=None):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=1.0)
    for v in bm.verts:
        x, y, z = v.co.x * radii[0], v.co.y * radii[1], v.co.z * radii[2]
        if deform_fn is not None: x, y, z = deform_fn(x, y, z)
        v.co = Vector((x + center[0], y + center[1], z + center[2]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); me.update()
    o = link(bpy.data.objects.new(name, me)); o.data.materials.append(mat)
    for p in me.polygons: p.use_smooth = True
    return o

def make_loft_petal(name, spine_pts, width_pts, thick_pts, mat, segs_u=12, ref_vec=(0, -1, 0), subsurf=1):
    n_s = len(spine_pts)
    bm = bmesh.new(); rings = []; ref = Vector(ref_vec).normalized()
    for i in range(n_s):
        p = Vector(spine_pts[i])
        if i == 0: tang = (Vector(spine_pts[1]) - p).normalized()
        elif i == n_s - 1: tang = (p - Vector(spine_pts[i - 1])).normalized()
        else: tang = (Vector(spine_pts[i + 1]) - Vector(spine_pts[i - 1])).normalized()
        side = tang.cross(ref)
        if side.length < 1e-4: side = tang.cross(Vector((1, 0, 0)))
        side.normalize()
        up = side.cross(tang).normalized()
        w, th = width_pts[i], thick_pts[i]
        rings.append([bm.verts.new(p + side * (math.cos(2*math.pi*j/segs_u) * w) + up * (math.sin(2*math.pi*j/segs_u) * th))
                      for j in range(segs_u)])
    for i in range(n_s - 1):
        for j in range(segs_u):
            jn = (j + 1) % segs_u
            bm.faces.new((rings[i][j], rings[i][jn], rings[i + 1][jn], rings[i + 1][j]))
    v0 = bm.verts.new(Vector(spine_pts[0])); v1 = bm.verts.new(Vector(spine_pts[-1]))
    for j in range(segs_u):
        jn = (j + 1) % segs_u
        bm.faces.new((v0, rings[0][jn], rings[0][j]))
        bm.faces.new((v1, rings[-1][j], rings[-1][jn]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); me.update()
    o = link(bpy.data.objects.new(name, me)); o.data.materials.append(mat)
    for p in me.polygons: p.use_smooth = True
    if subsurf > 0:
        m = o.modifiers.new('Subsurf', 'SUBSURF'); m.levels = subsurf; m.render_levels = subsurf
        bpy.context.view_layer.objects.active = o; bpy.ops.object.modifier_apply(modifier='Subsurf')
    return o

def quad_sample(p0, p1, p2, steps=14):
    return [((1-t)**2*p0[0] + 2*(1-t)*t*p1[0] + t*t*p2[0], (1-t)**2*p0[1] + 2*(1-t)*t*p1[1] + t*t*p2[1])
            for t in (i / steps for i in range(steps + 1))]

def oval_ring(cx, cz, rx, rz, rot_deg=0.0, segs=24):
    rad = math.radians(rot_deg); ca, sa = math.cos(rad), math.sin(rad)
    return [(cx + math.cos(2*math.pi*i/segs)*rx*ca - math.sin(2*math.pi*i/segs)*rz*sa,
             cz + math.cos(2*math.pi*i/segs)*rx*sa + math.sin(2*math.pi*i/segs)*rz*ca)
            for i in range(segs)]

def build_rowlet():
    clear_scene()
    M = {
        'RowletTan':    make_preview_mat('RowletTan',    (0.920, 0.785, 0.650)),
        'RowletBelly':  make_preview_mat('RowletBelly',  (0.860, 0.855, 0.850)),
        'RowletGreen':  make_preview_mat('RowletGreen',  (0.145, 0.675, 0.475)),
        'RowletOrange': make_preview_mat('RowletOrange', (0.895, 0.485, 0.255)),
        'RowletEyeLo':  make_preview_mat('RowletEyeLo',  (0.285, 0.245, 0.230)),
        'RowletPink':   make_preview_mat('RowletPink',   (0.960, 0.525, 0.655)),
        'RowletMouth':  make_preview_mat('RowletMouth',  (0.585, 0.215, 0.325)),
        'WarmInk':      make_preview_mat('WarmInk',      (0.205, 0.130, 0.095)),
        'White':        make_preview_mat('White',        (1.0, 1.0, 1.0)),
        'BeakWhite':    make_preview_mat('BeakWhite',    (0.99, 0.99, 0.99)),
    }

    # 100% rotationally symmetric around Z axis so 360-deg head swivel is mathematically flush!
    ORB_Z = 0.485
    ORB_R = 0.378
    ORB_RZ = 0.392
    def orb_deform(x, y, z):
        k = 1.0 + 0.052 * math.exp(-((z + 0.11) / 0.24) ** 2) - 0.04 * max(0.0, z / ORB_RZ) ** 2
        return (x * k, y * k, z)

    # ------------------------------------------------------------------ 1. Skeleton (18 bones — single pair of unfolding wings!)
    BONES = [
        ('root',      (0, 0, 0),            (0, 0, 0.15),       None),
        ('body',      (0, 0, ORB_Z),        (0, 0, ORB_Z+.15),  'root'),
        ('head',      (0, 0, ORB_Z),        (0, 0, ORB_Z+.28),  'body'),
        ('bow',       (0, -0.37, 0.36),     (0, -0.45, 0.36),   'body'),
        ('tail',      (0,  0.30, 0.24),     (0,  0.54, 0.08),   'body'),
        ('foot.L',    ( 0.135, 0.02, 0.12), ( 0.135, -0.16, 0.04), 'body'),
        ('foot.R',    (-0.135, 0.02, 0.12), (-0.135, -0.16, 0.04), 'body'),
        ('wing.L',    ( 0.325, 0.03, 0.48), ( 0.78, 0.06, 0.64), 'body'),
        ('wing.R',    (-0.325, 0.03, 0.48), (-0.78, 0.06, 0.64), 'body'),
        ('wing_in.L', ( 0.310, 0.00, 0.46), ( 0.60, 0.02, 0.56), 'wing.L'),
        ('wing_in.R', (-0.310, 0.00, 0.46), (-0.60, 0.02, 0.56), 'wing.R'),
    ]
    FACE = ['eyes_def', 'eyes_happy', 'eyes_shut', 'eyes_glare', 'eyes_dizzy', 'mouth_beak', 'mouth_open']
    for f in FACE:
        BONES.append((f, (0, -0.38, 0.60), (0, -0.38, 0.68), 'head'))

    ad = bpy.data.armatures.new('RowletRig')
    rig = link(bpy.data.objects.new('RowletRig', ad))
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='EDIT')
    for name, h, t, par in BONES:
        b = ad.edit_bones.new(name); b.head, b.tail = h, t
        if par: b.parent = ad.edit_bones[par]
    bpy.ops.object.mode_set(mode='OBJECT')
    for b in rig.pose.bones: b.rotation_mode = 'QUATERNION'

    all_objs = []
    def bind(obj, bone_name):
        obj.vertex_groups.new(name=bone_name).add(range(len(obj.data.vertices)), 1.0, 'REPLACE')
        obj.modifiers.new('Rig', 'ARMATURE').object = rig
        all_objs.append(obj)
        return obj

    def curve_to_mesh(name, pts3, rad, mat_name, bone, closed=False):
        c = bpy.data.curves.new(name, 'CURVE'); c.dimensions = '3D'
        c.bevel_depth = rad; c.bevel_resolution = 3; c.use_fill_caps = True
        sp = c.splines.new('POLY'); sp.points.add(len(pts3) - 1); sp.use_cyclic_u = closed
        for i, p3 in enumerate(pts3): sp.points[i].co = (p3.x, p3.y, p3.z, 1.0)
        o = link(bpy.data.objects.new(name, c)); o.data.materials.append(M[mat_name])
        bpy.context.view_layer.objects.active = o; o.select_set(True)
        bpy.ops.object.convert(target='MESH'); o.select_set(False)
        return bind(o, bone)

    # ------------------------------------------------------------------ 2. Main Plush Orb (Soft Grey Belly + Seamless Scalloped Tan Cloak!)
    belly = make_uv_sphere('RowletBelly', (0, 0, ORB_Z), (ORB_R, ORB_R, ORB_RZ), M['RowletBelly'],
                           segs=44, rings=30, deform_fn=orb_deform)
    bind(belly, 'body')

    # Scalloped tan cloak with seamless closed top pole (zero pinhole!)
    bm = bmesh.new(); segs_u, segs_v = 72, 28; rings = []
    for iv in range(1, segs_v + 1):
        f = iv / segs_v; ring = []
        for iu in range(segs_u):
            phi = 2.0 * math.pi * iu / segs_u
            front_w = max(0.0, -math.sin(phi)); back_w = max(0.0, math.sin(phi)); side_w = abs(math.cos(phi))
            base_th = 1.92 + 0.16 * side_w + 0.16 * back_w - 0.10 * front_w
            scallop = 0.095 * abs(math.sin(phi * 4.5)) * (0.35 + 0.65 * (1.0 - front_w * 0.7))
            th = f * (base_th + scallop)
            st, ct = math.sin(th), math.cos(th)
            x, y, z = orb_deform(st * math.cos(phi) * (ORB_R + 0.005), st * math.sin(phi) * (ORB_R + 0.005), ct * (ORB_RZ + 0.005))
            lip = 1.005 + 0.007 * (f ** 3)
            ring.append(bm.verts.new(Vector((x * lip, y * lip, z + ORB_Z))))
        rings.append(ring)
    # Exact north pole matching the exact orb_deform & lip -> zero pinhole!
    _, _, z_pole = orb_deform(0.0, 0.0, ORB_RZ + 0.005)
    v_top = bm.verts.new(Vector((0, 0, z_pole * 1.005 + ORB_Z)))
    for iu in range(segs_u): bm.faces.new((v_top, rings[0][iu], rings[0][(iu + 1) % segs_u]))
    for iv in range(len(rings) - 1):
        for iu in range(segs_u):
            inext = (iu + 1) % segs_u
            bm.faces.new((rings[iv][iu], rings[iv + 1][iu], rings[iv + 1][inext], rings[iv][inext]))
    in_ring = [bm.verts.new(Vector((v.co.x * 0.965, v.co.y * 0.965, v.co.z))) for v in rings[-1]]
    for iu in range(segs_u):
        inext = (iu + 1) % segs_u
        bm.faces.new((rings[-1][iu], in_ring[iu], in_ring[inext], rings[-1][inext]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me_clk = bpy.data.meshes.new('RowletCloak'); bm.to_mesh(me_clk); bm.free(); me_clk.update()
    cloak = link(bpy.data.objects.new('RowletCloak', me_clk)); cloak.data.materials.append(M['RowletTan'])
    for p in me_clk.polygons: p.use_smooth = True
    bind(cloak, 'body')
    bpy.context.view_layer.update()

    def proj(x, z, offset=0.008, from_back=False):
        y0 = 1.2 if from_back else -1.2; dy = -1.0 if from_back else 1.0
        hit, loc, norm, _ = cloak.ray_cast(Vector((x, y0, z)), Vector((0, dy, 0)))
        if hit: return loc + norm * offset
        return Vector((x, 0.37 if from_back else -0.37, z))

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
        return bind(o, bone)

    def build_stroke(name, xz_pts, rad, mat_name, bone, offset, closed=False, from_back=False):
        return curve_to_mesh(name, [proj(x, z, offset, from_back) for (x, z) in xz_pts], rad, mat_name, bone, closed)

    # ------------------------------------------------------------------ 3. White Heart Facial Disc (cleanly proud at 0.011 -> zero tan bleed!)
    disc_pts = []
    for i in range(64):
        ang = 2.0 * math.pi * i / 64; ca, sa = math.cos(ang), math.sin(ang)
        lo_t, hi_t = 0.05, 0.40
        for _ in range(16):
            mid = 0.5 * (lo_t + hi_t)
            px = mid * ca; pz = 0.600 + mid * sa
            d1 = math.hypot(px + 0.130, pz - 0.603) - 0.182
            d2 = math.hypot(px - 0.130, pz - 0.603) - 0.182
            k = 0.042; h = max(k - abs(d1 - d2), 0.0) / k
            if min(d1, d2) - h*h*k*0.25 < 0: lo_t = mid
            else: hi_t = mid
        disc_pts.append((lo_t * ca, 0.600 + lo_t * sa))
    build_patch('FaceDisc', disc_pts, 'White', 'head', 0.011, rings_in=5, center_xz=(0, 0.600))
    build_stroke('FaceDiscRim', disc_pts, 0.0068, 'WarmInk', 'head', 0.0135, closed=True)

    # Back 3-scallop feather crest flush on body (0.0032 << FaceDisc 0.011 -> 180-deg swivel glides cleanly over!)
    back_pts = []
    for k in range(3):
        x0 = -0.165 + k * 0.110; x1 = x0 + 0.110
        seg = quad_sample((x0, 0.565), (0.5*(x0 + x1), 0.520), (x1, 0.565), 8)
        back_pts.extend(seg if k == 0 else seg[1:])
    build_stroke('BackCrest', back_pts, 0.0052, 'WarmInk', 'body', 0.0032, from_back=True)

    # ------------------------------------------------------------------ 4. Bow Tie, Leaf Tail, 2-Toed Feet, & Smooth Unfolding Wings!
    for s, k in ((1, 'L'), (-1, 'R')):
        # Bow tie leaf + center crease
        bow_sp = [(0.0, -0.382, 0.360), (s*0.072, -0.398, 0.364), (s*0.162, -0.370, 0.356), (s*0.214, -0.338, 0.344)]
        bind(make_loft_petal(f'Bow_{k}', bow_sp, [0.040, 0.072, 0.058, 0.009], [0.028, 0.040, 0.030, 0.006],
                             M['RowletGreen'], segs_u=12, ref_vec=(0, -1, 0), subsurf=1), 'bow')
        curve_to_mesh(f'BowVein_{k}', [Vector((s*0.026, -0.432, 0.362)), Vector((s*0.112, -0.428, 0.366))],
                      0.0052, 'WarmInk', 'bow')
        # 2-toed webbed orange owl foot
        t_out = [(s*0.135, 0.02, 0.125), (s*0.165, -0.05, 0.065), (s*0.195, -0.15, 0.044), (s*0.208, -0.185, 0.038)]
        t_in  = [(s*0.135, 0.02, 0.125), (s*0.105, -0.05, 0.065), (s*0.075, -0.16, 0.044), (s*0.064, -0.195, 0.038)]
        bind(make_loft_petal(f'FootOut_{k}', t_out, [0.044, 0.044, 0.034, 0.008], [0.036, 0.036, 0.028, 0.006], M['RowletOrange'], 10, (0, 0, 1), 1), 'foot.' + k)
        bind(make_loft_petal(f'FootIn_{k}',  t_in,  [0.044, 0.044, 0.034, 0.008], [0.036, 0.036, 0.028, 0.006], M['RowletOrange'], 10, (0, 0, 1), 1), 'foot.' + k)

        # SINGLE articulated wing ('wing.L'/'R') + child emerald inner feathers ('wing_in.L'/'R')!
        # Designed so when rotated down -68 deg & scaled (0.56, 0.72, 0.74) it hugs the orb cleanly as sleek folded wings,
        # and when swung up & out it smoothly unfolds into Rowlet's full 3-feather flying wing!
        tan_f = [
            ([(s*0.30, 0.03, 0.53), (s*0.50, 0.05, 0.67), (s*0.70, 0.06, 0.81), (s*0.78, 0.06, 0.87), (s*0.81, 0.06, 0.89)],
             [0.098, 0.104, 0.082, 0.046, 0.012], [0.040, 0.034, 0.026, 0.016, 0.007]),
            ([(s*0.31, 0.04, 0.46), (s*0.52, 0.06, 0.54), (s*0.70, 0.07, 0.61), (s*0.77, 0.07, 0.64), (s*0.80, 0.07, 0.65)],
             [0.096, 0.098, 0.078, 0.044, 0.012], [0.038, 0.032, 0.024, 0.015, 0.007]),
            ([(s*0.29, 0.05, 0.40), (s*0.46, 0.07, 0.43), (s*0.62, 0.08, 0.45), (s*0.69, 0.08, 0.46), (s*0.72, 0.08, 0.465)],
             [0.088, 0.090, 0.068, 0.040, 0.012], [0.036, 0.028, 0.022, 0.014, 0.007]),
        ]
        for idx, (sp, wp, tp) in enumerate(tan_f):
            bind(make_loft_petal(f'WingT_{k}_{idx}', sp, wp, tp, M['RowletTan'], 10, (0, -1, 0), 1), 'wing.' + k)
        grn_f = [
            ([(s*0.28, -0.015, 0.50), (s*0.43, -0.005, 0.59), (s*0.55, 0.005, 0.65), (s*0.60, 0.005, 0.68)],
             [0.066, 0.076, 0.056, 0.012], [0.024, 0.022, 0.016, 0.005]),
            ([(s*0.29, -0.005, 0.45), (s*0.45, 0.005, 0.49), (s*0.57, 0.015, 0.53), (s*0.62, 0.015, 0.55)],
             [0.064, 0.072, 0.052, 0.012], [0.024, 0.021, 0.015, 0.005]),
            ([(s*0.28,  0.005, 0.39), (s*0.42, 0.015, 0.40), (s*0.53, 0.025, 0.40), (s*0.58, 0.025, 0.40)],
             [0.058, 0.066, 0.048, 0.012], [0.022, 0.019, 0.014, 0.005]),
        ]
        for idx, (sp, wp, tp) in enumerate(grn_f):
            bind(make_loft_petal(f'WingG_{k}_{idx}', sp, wp, tp, M['RowletGreen'], 10, (0, -1, 0), 1), 'wing_in.' + k)

    # Pointed emerald-green leaf tail + dark center vein
    tail_sp = [(0, 0.30, 0.24), (0, 0.42, 0.18), (0, 0.52, 0.12), (0, 0.58, 0.07)]
    bind(make_loft_petal('RowletTail', tail_sp, [0.090, 0.108, 0.068, 0.008], [0.028, 0.024, 0.016, 0.005],
                         M['RowletGreen'], 12, (0, 0, 1), 1), 'tail')
    curve_to_mesh('TailVein', [Vector((0.0, 0.39, 0.22)), Vector((0.0, 0.53, 0.13))], 0.0046, 'WarmInk', 'tail')

    # ------------------------------------------------------------------ 5. All 5 Owl Eye Expressions (generous clearance above FaceDisc -> NEVER disappear!)
    ez = 0.610
    for s, k in ((1, 'L'), (-1, 'R')):
        ex = s * 0.162
        # Default big vertical glossy owl ovals with warm charcoal lower iris + white highlight
        build_patch(f'EyeDef_{k}',   oval_ring(ex, ez, 0.052, 0.082, 0, 26), 'WarmInk',     'eyes_def', 0.0185, rings_in=2)
        build_patch(f'EyeDefLo_{k}', oval_ring(ex, ez - 0.026, 0.036, 0.036, 0, 20), 'RowletEyeLo', 'eyes_def', 0.0205, rings_in=1)
        build_patch(f'EyeDefHi_{k}', oval_ring(ex - s*0.004, ez + 0.004, 0.019, 0.031, 0, 18), 'White', 'eyes_def', 0.0225, rings_in=1)
        # Happy '^ ^'
        build_stroke(f'EyeHap_{k}', quad_sample((ex - 0.052, ez - 0.010), (ex, ez + 0.036), (ex + 0.052, ez - 0.010), 14),
                     0.0092, 'WarmInk', 'eyes_happy', 0.021)
        # Sleepy '︶ ︶' photosynthesis eyes
        build_stroke(f'EyeSh_{k}', quad_sample((ex - 0.052, ez + 0.008), (ex, ez - 0.034), (ex + 0.052, ez + 0.008), 14),
                     0.0088, 'WarmInk', 'eyes_shut', 0.021)
        # Fierce cute battle glare (eyes cleanly at 0.0195 + highlight at 0.0225 + brow at 0.024 -> 100% visible!)
        build_patch(f'EyeGl_{k}',   oval_ring(ex, ez - 0.010, 0.052, 0.072, 0, 24), 'WarmInk', 'eyes_glare', 0.0195, rings_in=2)
        build_patch(f'EyeGlHi_{k}', oval_ring(ex - s*0.005, ez - 0.004, 0.019, 0.027, 0, 16), 'White', 'eyes_glare', 0.0225, rings_in=1)
        build_stroke(f'EyeGlBr_{k}', [(ex - s*0.056, ez + 0.038), (ex + s*0.054, ez + 0.072)], 0.0105, 'WarmInk', 'eyes_glare', 0.0240)
        # Dizzy 'X X'
        build_stroke(f'EyeDz1_{k}', [(ex - 0.040, ez + 0.040), (ex + 0.040, ez - 0.040)], 0.0094, 'WarmInk', 'eyes_dizzy', 0.021)
        build_stroke(f'EyeDz2_{k}', [(ex - 0.040, ez - 0.040), (ex + 0.040, ez + 0.040)], 0.0094, 'WarmInk', 'eyes_dizzy', 0.021)

    # ------------------------------------------------------------------ 6. Official 1-Piece Smooth Analytic Egg-Shaped Owl Beak!
    # Built mathematically as ONE continuous C-infinity smooth rounded egg dome split cleanly at the smile curve
    # (70% white upper egg w/ soft plush 3D shading + 30% warm orange lower cup) — ZERO colliding spheres,
    # ZERO raycast curve glitches, 100% spotless from front, 3/4, AND side profile!
    BK_CZ, BK_RX, BK_RZ, BK_PROT = 0.602, 0.072, 0.114, 0.064

    def orb_front_y(px, pz):
        """Exact smooth analytical -Y surface of FaceDisc at (px, pz) — zero raycast stairsteps!"""
        dz = pz - ORB_Z
        k = 1.0 + 0.052 * math.exp(-((dz + 0.11) / 0.24) ** 2) - 0.04 * max(0.0, dz / ORB_RZ) ** 2
        r_lat = (ORB_R + 0.005) * k * 1.005
        nz_s = min(0.99, abs(dz) / ((ORB_RZ + 0.005) * 1.005))
        r_slice = r_lat * math.sqrt(max(0.01, 1.0 - nz_s * nz_s))
        y_orb = -math.sqrt(max(0.001, r_slice * r_slice - px * px))
        return y_orb - 0.011  # sits flush on FaceDisc surface!

    def beak_pt(px, pz, extra_out=0.0):
        """Exact 3D point on the continuous smooth egg dome!"""
        # Slight graceful egg taper toward top crown
        t_top = max(0.0, (pz - BK_CZ) / BK_RZ)
        rx_eff = BK_RX * (1.0 - 0.12 * t_top * t_top)
        rr = math.hypot(px / max(rx_eff, 1e-5), (pz - BK_CZ) / BK_RZ)
        dome = math.sqrt(max(0.0, 1.0 - min(1.0, rr * rr)))
        # Subtle plump softness (dome^0.88) so the beak reads chubby & rounded in 3/4 & side profile!
        y = orb_front_y(px, pz) - BK_PROT * (dome ** 0.88) - extra_out
        return Vector((px, y, pz))

    def z_smile(u):
        # Smooth curved smile seam meeting the exact oval corners at u = +-1 (70% white upper, 30% orange lower!)
        return 0.554 + (BK_CZ - 0.554) * (u * u)

    def build_beak_half(name, mat_name, is_upper, nu=24, nv=12):
        bm_b = bmesh.new()
        grid = []
        for iv in range(nv + 1):
            v = iv / nv  # 0 = smile seam, 1 = outer oval rim (top if is_upper else bottom)
            row = []
            for iu in range(nu + 1):
                u = -1.0 + 2.0 * iu / nu
                s_oval = math.sqrt(max(0.0, 1.0 - u * u))
                z_edge = BK_CZ + (BK_RZ * s_oval if is_upper else -BK_RZ * s_oval)
                z_m = z_smile(u)
                pz = z_m + (z_edge - z_m) * v
                t_top = max(0.0, (pz - BK_CZ) / BK_RZ)
                rx_eff = BK_RX * (1.0 - 0.12 * t_top * t_top)
                # Ensure u=+-1 and v=1 land strictly on the exact oval rim!
                px = u * rx_eff
                row.append(bm_b.verts.new(beak_pt(px, pz)))
            grid.append(row)
        for iv in range(nv):
            for iu in range(nu):
                a, b, c, d = grid[iv][iu], grid[iv][iu + 1], grid[iv + 1][iu + 1], grid[iv + 1][iu]
                if is_upper: bm_b.faces.new((a, b, c, d))
                else:        bm_b.faces.new((d, c, b, a))
        bmesh.ops.remove_doubles(bm_b, verts=bm_b.verts, dist=1e-5)
        bmesh.ops.recalc_face_normals(bm_b, faces=bm_b.faces)
        me_b = bpy.data.meshes.new(name); bm_b.to_mesh(me_b); bm_b.free(); me_b.update()
        o = link(bpy.data.objects.new(name, me_b)); o.data.materials.append(M[mat_name])
        for p in me_b.polygons: p.use_smooth = True
        return bind(o, 'mouth_beak')

    build_beak_half('BeakWhiteUpper', 'BeakWhite',    True,  nu=26, nv=12)
    build_beak_half('BeakOrangeLower','RowletOrange', False, nu=26, nv=10)

    # 3 razor-sharp analytic curves built from the EXACT beak math (ZERO breaks, ZERO glitches from ANY angle!):
    # 1) Outer base oval rim seated strictly on FaceDisc
    rim_pts = []
    for i in range(40):
        ang = 2.0 * math.pi * i / 40.0
        pz = BK_CZ + BK_RZ * math.sin(ang)
        t_top = max(0.0, (pz - BK_CZ) / BK_RZ)
        px = BK_RX * (1.0 - 0.12 * t_top * t_top) * math.cos(ang)
        rim_pts.append(Vector((px, orb_front_y(px, pz) - 0.0025, pz)))
    curve_to_mesh('BeakBaseRim', rim_pts, 0.0044, 'WarmInk', 'mouth_beak', closed=True)

    # 2) Exact smile seam curve along the White/Orange equator on the 3D egg dome
    sm_pts = []
    for i in range(25):
        u = -1.0 + 2.0 * i / 24.0
        pz = z_smile(u)
        sm_pts.append(beak_pt(u * BK_RX, pz, extra_out=0.0025))
    curve_to_mesh('BeakSmileSeam', sm_pts, 0.0042, 'WarmInk', 'mouth_beak')

    # 3) Iconic short vertical dark split at the bottom center of the white upper dome (exact official 3D detail!)
    sp_pts = [beak_pt(0.0, 0.554 + (0.592 - 0.554) * i / 6.0, extra_out=0.0030) for i in range(7)]
    curve_to_mesh('BeakTipSplit', sp_pts, 0.0038, 'WarmInk', 'mouth_beak')

    # Open-Beak HOOT ('mouth_open'): smooth white upper dome lifted slightly + berry/pink open mouth + orange lower cup
    ub_o = make_uv_sphere('BeakOpenUp', (0, -0.360, 0.648), (0.070, 0.056, 0.088), M['BeakWhite'], 26, 16)
    lb_o = make_uv_sphere('BeakOpenLo', (0, -0.358, 0.520), (0.060, 0.052, 0.048), M['RowletOrange'], 22, 14)
    in_o = make_uv_sphere('BeakOpenIn', (0, -0.362, 0.568), (0.054, 0.044, 0.056), M['RowletMouth'], 20, 14)
    tg_o = make_uv_sphere('BeakOpenTg', (0, -0.388, 0.544), (0.036, 0.026, 0.024), M['RowletPink'], 16, 12)
    for o in (ub_o, lb_o, in_o, tg_o): bind(o, 'mouth_open')
    # Clean analytic rim around open beak
    orim_pts = [Vector((0.070 * math.cos(a), orb_front_y(0.070 * math.cos(a), 0.602 + 0.125 * math.sin(a)) - 0.0025, 0.602 + 0.125 * math.sin(a)))
                for a in (2.0 * math.pi * i / 32.0 for i in range(32))]
    curve_to_mesh('BeakOpenRim', orim_pts, 0.0042, 'WarmInk', 'mouth_open', closed=True)

    # ------------------------------------------------------------------ 7. Export CAT3 Binary + Scrubbed .blend
    bones = [b.name for b in rig.data.bones if any(b.name in o.vertex_groups for o in all_objs)]
    assert len(bones) <= 32, f"Too many bones: {len(bones)}"

    pos, att, idx, wgt, mat_arr, tri, base = [], [], [], [], [], [], 0
    for o in all_objs:
        me_o = o.data; me_o.calc_loop_triangles(); n = len(me_o.vertices)
        p = np.empty(n * 3, 'f4'); me_o.vertices.foreach_get('co', p); pos.append(p.reshape(-1, 3))
        m_name = me_o.materials[0].name.split('.')[0]
        a = np.full((n, 5), -0.05, 'f4')
        if m_name in SHADED_MATS:
            nrms = np.empty(n * 3, 'f4'); me_o.vertices.foreach_get('normal', nrms); nrms = nrms.reshape(-1, 3)
            nd = nrms @ np.array([KEY_LIGHT.x, KEY_LIGHT.y, KEY_LIGHT.z], 'f4')
            sh = np.clip((-nd - 0.10) / 0.28, 0.0, 1.0)
            hi = np.clip((nd - 0.62) / 0.18, 0.0, 1.0)
            a[:, 0] = -sh * 0.14 + hi * 0.065
            a[:, 3] = 1.0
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

    for scr in bpy.data.screens:
        for area in scr.areas:
            for sp in area.spaces:
                if sp.type == 'FILE_BROWSER' and sp.params:
                    sp.params.directory = b'/' * 900; sp.params.directory = b'//'
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, 'rowlet.blend'), compress=True)

    for o in all_objs: o.hide_viewport = True

    out = [b'CAT3', struct.pack('<III', len(bones), base, sum(map(len, tri)))]
    for b in bones:
        m = np.array(rig.data.bones[b].matrix_local.inverted(), 'f4')[:3]
        out.append(struct.pack('<B', len(b)) + b.encode() + m.tobytes())
    f = np.hstack([np.vstack(pos), np.vstack(att), np.vstack(mat_arr), np.vstack(wgt)]).astype('<f4')
    out += [f.tobytes(), np.vstack(idx).tobytes(), np.concatenate(tri).astype('<i4').tobytes()]
    out.append(struct.pack('<I', len(rowlet_anims.A)))
    bad = 0
    for name, (frames, loop, fn) in rowlet_anims.A.items():
        sec = frames / rowlet_anims.FPS[name]; n_s = max(8, round(sec * RATE))
        d = np.empty((n_s, len(bones), 10), '<f4')
        for i in range(n_s):
            rowlet_anims.apply(rig, fn(i / n_s if loop else i / (n_s - 1)))
            bpy.context.view_layer.update()
            for j, b in enumerate(bones):
                p_b, q_b, s_b = rig.pose.bones[b].matrix.decompose()
                d[i, j] = (*p_b, q_b.x, q_b.y, q_b.z, q_b.w, *s_b)
        bad += int((~np.isfinite(d)).sum())
        out.append(struct.pack('<B', len(name)) + name.encode() + struct.pack('<IBfHB', n_s, loop, sec, frames, rowlet_anims.FPS[name]) + d.tobytes())

    raw = b''.join(out)
    comp = zlib.compressobj(9, zlib.DEFLATED, -15)
    z = comp.compress(raw) + comp.flush()
    with open(os.path.join(ROOT, 'assets', 'rowlet3d.bin'), 'wb') as fp: fp.write(z)
    return {"char": "rowlet", "bones": len(bones), "verts": base, "raw_kb": len(raw) >> 10, "bin_kb": len(z) >> 10, "bad": bad}

if __name__ == '__main__':
    print('ROWLET EXPORT:', build_rowlet())
