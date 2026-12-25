"""Sculpts, rigs, animates, and exports Ditto (Pokopia style) for Meow Cursor.
Run inside Blender (or via MCP): builds art/ditto.blend and exports assets/ditto3d.bin.
Exact Pokopia marshmallow-jelly silhouette with soft 2-tone cel lighting, articulated crown & wave arms,
and both classic '• ‿ •' smile and Pokopia's wide coral-pink happy smile with dark-plum corners!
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
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import ditto_anims

RATE = 50
KEY_LIGHT = Vector((-0.22, -0.62, 0.75)).normalized()

# Material IDs matching src/Live.cs CatF shader:
# 0=Base(DittoPurple), 6=WarmInk, 21=DittoMouth(coral-pink), 22=DittoCorner(dark plum)
MAT_ID = {
    'DittoPurple': 0,
    'WarmInk':     6,
    'DittoMouth':  21,
    'DittoCorner': 22,
}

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

def ell(p, c, r):
    c = np.array(c, dtype=np.float32); r = np.array(r, dtype=np.float32)
    q = (p - c) / r
    k0 = np.linalg.norm(q, axis=-1)
    k1 = np.linalg.norm(q / r, axis=-1)
    return k0 * (k0 - 1.0) / np.maximum(k1, 1e-6)

def capsule(p, a, b, ra, rb):
    a = np.array(a, dtype=np.float32); b = np.array(b, dtype=np.float32)
    ba = b - a; pa = p - a
    h = np.clip((pa @ ba) / max(float(ba @ ba), 1e-8), 0.0, 1.0)
    return np.linalg.norm(pa - h[..., None] * ba, axis=-1) - (ra + (rb - ra) * h)

def smin(a, b, k):
    h = np.maximum(k - np.abs(a - b), 0.0) / k
    return np.minimum(a, b) - h * h * k * 0.25

def quad_sample(p0, p1, p2, steps=16):
    return [((1-t)**2*p0[0] + 2*(1-t)*t*p1[0] + t*t*p2[0], (1-t)**2*p0[1] + 2*(1-t)*t*p1[1] + t*t*p2[1])
            for t in (i / steps for i in range(steps + 1))]

def oval_ring(cx, cz, rx, rz, segs=22):
    return [(cx + math.cos(2*math.pi*i/segs)*rx, cz + math.sin(2*math.pi*i/segs)*rz) for i in range(segs)]

def build_ditto():
    clear_scene()
    M = {
        'DittoPurple': make_preview_mat('DittoPurple', (0.715, 0.555, 0.895)),
        'DittoMouth':  make_preview_mat('DittoMouth',  (0.945, 0.515, 0.465)),
        'DittoCorner': make_preview_mat('DittoCorner', (0.365, 0.155, 0.205)),
        'WarmInk':     make_preview_mat('WarmInk',     (0.205, 0.130, 0.095)),
    }

    # ------------------------------------------------------------------ 1. Smooth Pokopia Marshmallow-Jelly SDF
    def ditto_parts(p):
        base  = ell(p, (0.0, 0.0, 0.25), (0.42, 0.30, 0.27))
        hip_l = ell(p, (-0.35, 0.0, 0.16), (0.170, 0.168, 0.145))
        hip_r = ell(p, ( 0.36, 0.0, 0.16), (0.180, 0.168, 0.145))
        mid   = ell(p, (0.0, 0.0, 0.48), (0.35, 0.27, 0.26))
        ear_l = capsule(p, (-0.24, 0.0, 0.49), (-0.37, 0.0, 0.75), 0.125, 0.088)
        cr_c  = ell(p, (-0.07, 0.0, 0.72), (0.145, 0.145, 0.170))
        cr_r  = ell(p, ( 0.13, 0.0, 0.67), (0.135, 0.135, 0.140))
        arm_r = capsule(p, (0.24, 0.0, 0.50), (0.44, 0.0, 0.53), 0.120, 0.088)
        return {
            'body':  smin(base, np.minimum(hip_l, hip_r), 0.10),
            'head':  mid,
            'crown': smin(cr_c, cr_r, 0.09),
            'arm.R': ear_l,   # -X is character's right (screen-left when facing -Y, raised Pokopia wave arm!)
            'arm.L': arm_r,   # +X is character's left (screen-right)
        }

    def ditto_sdf(p):
        P = ditto_parts(p)
        d = smin(P['body'], P['head'], 0.15)
        d = smin(d, smin(P['arm.R'], P['crown'], 0.09), 0.10)
        d = smin(d, P['arm.L'], 0.095)
        floor_d = -(p[..., 2] - 0.025)
        k = 0.045
        h = np.maximum(k - np.abs(d - floor_d), 0.0) / k
        return np.maximum(d, floor_d) + h * h * k * 0.25

    VOX = 0.0105
    lo, hi = np.array([-0.60, -0.42, -0.02], 'f4'), np.array([0.60, 0.42, 0.96], 'f4')
    nc = np.ceil((hi - lo) / VOX).astype(int)
    grid_p = np.stack(np.meshgrid(*[lo[i] + VOX * np.arange(nc[i], dtype=np.float32) for i in range(3)], indexing='ij'), -1)
    field = ditto_sdf(grid_p).astype(np.float32)
    vgrid = vdb.FloatGrid(1.0); vgrid.copyFromArray(np.clip(field, -0.05, 0.05))
    pts, quads = vgrid.convertToQuads(0.0)
    pts = pts * VOX + lo; quads = quads[:, ::-1]

    me = bpy.data.meshes.new('DittoBody')
    me.from_pydata(pts.tolist(), [], quads.tolist())
    bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free(); me.update()
    body_obj = link(bpy.data.objects.new('DittoBody', me))
    body_obj.data.materials.append(M['DittoPurple'])
    for p in me.polygons: p.use_smooth = True
    sm = body_obj.modifiers.new('Smooth', 'SMOOTH'); sm.factor = 0.5; sm.iterations = 4
    bpy.context.view_layer.objects.active = body_obj
    bpy.ops.object.modifier_apply(modifier='Smooth')
    bpy.context.view_layer.update()

    # ------------------------------------------------------------------ 2. Skeleton (12 bones!)
    BONES = [
        ('root',  (0, 0, 0),        (0, 0, 0.14),     None),
        ('body',  (0, 0, 0.22),     (0, 0, 0.38),     'root'),
        ('head',  (0, 0, 0.38),     (0, 0, 0.64),     'body'),
        ('crown', (0, 0, 0.64),     (0, 0, 0.84),     'head'),
        ('arm.L', ( 0.24, 0, 0.50), ( 0.44, 0, 0.53), 'head'),
        ('arm.R', (-0.24, 0, 0.49), (-0.37, 0, 0.75), 'head'),
    ]
    FACE = ['eyes_def', 'eyes_happy', 'eyes_shut', 'eyes_dizzy', 'mouth_def', 'mouth_happy']
    for f in FACE:
        BONES.append((f, (0, -0.32, 0.55), (0, -0.32, 0.63), 'head'))

    ad = bpy.data.armatures.new('DittoRig')
    rig = link(bpy.data.objects.new('DittoRig', ad))
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='EDIT')
    for name, h, t, par in BONES:
        b = ad.edit_bones.new(name); b.head, b.tail = h, t
        if par: b.parent = ad.edit_bones[par]
    bpy.ops.object.mode_set(mode='OBJECT')
    for b in rig.pose.bones: b.rotation_mode = 'QUATERNION'

    # Soft organic jelly weights, locking front face region 100% to 'head' so face decals never shear!
    V = np.array([v.co for v in body_obj.data.vertices], 'f4')
    P = ditto_parts(V)
    bnames = list(P)
    D = np.stack([P[k] for k in bnames], 1)
    W = np.exp(-(D - D.min(1, keepdims=True)) / 0.045)
    W /= W.sum(1, keepdims=True)
    E = np.array([e.vertices[:] for e in body_obj.data.edges])
    deg = np.bincount(E.ravel(), minlength=len(V))[:, None]
    for _ in range(16):
        S = np.zeros_like(W)
        np.add.at(S, E[:, 0], W[E[:, 1]]); np.add.at(S, E[:, 1], W[E[:, 0]])
        W = 0.5 * W + 0.5 * S / np.maximum(deg, 1)
    head_idx = bnames.index('head')
    face_lock = (V[:, 1] < -0.15) & (V[:, 2] > 0.36) & (V[:, 2] < 0.66) & (np.abs(V[:, 0]) < 0.24)
    W[face_lock, :] = 0.0; W[face_lock, head_idx] = 1.0
    W[W < 0.02] = 0.0; W /= W.sum(1, keepdims=True)
    for j, name in enumerate(bnames):
        vg = body_obj.vertex_groups.new(name=name)
        for i in np.nonzero(W[:, j])[0]: vg.add([int(i)], float(W[i, j]), 'REPLACE')
    body_obj.modifiers.new('Rig', 'ARMATURE').object = rig

    all_objs = [body_obj]
    def bind(obj, bone_name):
        obj.vertex_groups.new(name=bone_name).add(range(len(obj.data.vertices)), 1.0, 'REPLACE')
        obj.modifiers.new('Rig', 'ARMATURE').object = rig
        all_objs.append(obj)
        return obj

    def proj(x, z, offset=0.008):
        hit, loc, norm, _ = body_obj.ray_cast(Vector((x, -1.2, z)), Vector((0, 1, 0)))
        if hit: return loc + norm * offset
        return Vector((x, -0.30, z))

    def build_patch(name, xz_ring, mat_name, bone, offset, rings_in=2, center_xz=None):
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

    def build_stroke(name, xz_pts, rad, mat_name, bone, offset, closed=False):
        pts3 = [proj(x, z, offset) for (x, z) in xz_pts]
        c = bpy.data.curves.new(name, 'CURVE'); c.dimensions = '3D'
        c.bevel_depth = rad; c.bevel_resolution = 3; c.use_fill_caps = True
        sp = c.splines.new('POLY'); sp.points.add(len(pts3) - 1); sp.use_cyclic_u = closed
        for i, pt in enumerate(pts3): sp.points[i].co = (pt.x, pt.y, pt.z, 1.0)
        o = link(bpy.data.objects.new(name, c)); o.data.materials.append(M[mat_name])
        bpy.context.view_layer.objects.active = o; o.select_set(True)
        bpy.ops.object.convert(target='MESH'); o.select_set(False)
        return bind(o, bone)

    # ------------------------------------------------------------------ 3. Iconic Pokopia Ditto Face Expressions!
    ez, mz, ex_off, mw = 0.590, 0.505, 0.124, 0.166
    for s, k in ((1, 'L'), (-1, 'R')):
        ex = s * ex_off
        # Default tiny crisp dark dot eyes
        build_patch(f'EyeDef_{k}', oval_ring(ex, ez, 0.0175, 0.0185, 20), 'WarmInk', 'eyes_def', 0.010, rings_in=1)
        # Happy '^ ^'
        build_stroke(f'EyeHap_{k}', quad_sample((ex - 0.028, ez - 0.008), (ex, ez + 0.022), (ex + 0.028, ez - 0.008), 10),
                     0.0072, 'WarmInk', 'eyes_happy', 0.010)
        # Shut '— —'
        build_stroke(f'EyeSh_{k}', [(ex - 0.028, ez), (ex + 0.028, ez)], 0.0072, 'WarmInk', 'eyes_shut', 0.010)
        # Dizzy 'X X'
        build_stroke(f'EyeDz1_{k}', [(ex - 0.024, ez + 0.024), (ex + 0.024, ez - 0.024)], 0.0075, 'WarmInk', 'eyes_dizzy', 0.010)
        build_stroke(f'EyeDz2_{k}', [(ex - 0.024, ez - 0.024), (ex + 0.024, ez + 0.024)], 0.0075, 'WarmInk', 'eyes_dizzy', 0.010)

    # Default simple curved smile
    build_stroke('MouthDef', quad_sample((-mw, mz + 0.012), (0.0, mz - 0.020), (mw, mz + 0.012), 18),
                 0.0070, 'WarmInk', 'mouth_def', 0.010)

    # Pokopia Happy Wide Coral-Pink Open Smile with dark-plum inner mouth corners!
    top_c = quad_sample((-mw, mz + 0.010), (0.0, mz - 0.006), (mw, mz + 0.010), 16)
    bot_c = quad_sample((mw, mz + 0.010), (0.0, mz - 0.044), (-mw, mz + 0.010), 16)
    m_ring = top_c + bot_c[1:-1]
    build_patch('MouthHapBg', m_ring, 'DittoCorner', 'mouth_happy', 0.009, rings_in=2, center_xz=(0, mz - 0.012))
    t_top = quad_sample((-mw * 0.74, mz + 0.004), (0.0, mz - 0.008), (mw * 0.74, mz + 0.004), 12)
    t_bot = quad_sample((mw * 0.74, mz + 0.004), (0.0, mz - 0.042), (-mw * 0.74, mz + 0.004), 12)
    build_patch('MouthHapIn', t_top + t_bot[1:-1], 'DittoMouth', 'mouth_happy', 0.0112, rings_in=2, center_xz=(0, mz - 0.014))
    build_stroke('MouthHapRim', m_ring, 0.0040, 'WarmInk', 'mouth_happy', 0.0125, closed=True)

    # ------------------------------------------------------------------ 4. Export CAT3 Binary + Scrubbed .blend
    bones = [b.name for b in rig.data.bones if any(b.name in o.vertex_groups for o in all_objs)]
    assert len(bones) <= 32, f"Too many bones: {len(bones)}"

    pos, att, idx, wgt, mat_arr, tri, base = [], [], [], [], [], [], 0
    for o in all_objs:
        me_o = o.data; me_o.calc_loop_triangles(); n = len(me_o.vertices)
        p = np.empty(n * 3, 'f4'); me_o.vertices.foreach_get('co', p); pos.append(p.reshape(-1, 3))
        m_name = me_o.materials[0].name.split('.')[0]
        a = np.full((n, 5), -0.05, 'f4')
        if m_name == 'DittoPurple':
            nrms = np.empty(n * 3, 'f4'); me_o.vertices.foreach_get('normal', nrms); nrms = nrms.reshape(-1, 3)
            nd = nrms @ np.array([KEY_LIGHT.x, KEY_LIGHT.y, KEY_LIGHT.z], 'f4')
            sh = np.clip((-nd - 0.10) / 0.28, 0.0, 1.0)
            hi = np.clip((nd - 0.62) / 0.18, 0.0, 1.0)
            a[:, 0] = -sh * 0.16 + hi * 0.095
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
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, 'ditto.blend'), compress=True)

    for o in all_objs: o.hide_viewport = True

    out = [b'CAT3', struct.pack('<III', len(bones), base, sum(map(len, tri)))]
    for b in bones:
        m = np.array(rig.data.bones[b].matrix_local.inverted(), 'f4')[:3]
        out.append(struct.pack('<B', len(b)) + b.encode() + m.tobytes())
    f = np.hstack([np.vstack(pos), np.vstack(att), np.vstack(mat_arr), np.vstack(wgt)]).astype('<f4')
    out += [f.tobytes(), np.vstack(idx).tobytes(), np.concatenate(tri).astype('<i4').tobytes()]
    out.append(struct.pack('<I', len(ditto_anims.A)))
    bad = 0
    for name, (frames, loop, fn) in ditto_anims.A.items():
        sec = frames / ditto_anims.FPS[name]; n_s = max(8, round(sec * RATE))
        d = np.empty((n_s, len(bones), 10), '<f4')
        for i in range(n_s):
            ditto_anims.apply(rig, fn(i / n_s if loop else i / (n_s - 1)))
            bpy.context.view_layer.update()
            for j, b in enumerate(bones):
                p_b, q_b, s_b = rig.pose.bones[b].matrix.decompose()
                d[i, j] = (*p_b, q_b.x, q_b.y, q_b.z, q_b.w, *s_b)
        bad += int((~np.isfinite(d)).sum())
        out.append(struct.pack('<B', len(name)) + name.encode() + struct.pack('<IBfHB', n_s, loop, sec, frames, ditto_anims.FPS[name]) + d.tobytes())

    raw = b''.join(out)
    comp = zlib.compressobj(9, zlib.DEFLATED, -15)
    z = comp.compress(raw) + comp.flush()
    with open(os.path.join(ROOT, 'assets', 'ditto3d.bin'), 'wb') as fp: fp.write(z)
    return {"char": "ditto", "bones": len(bones), "verts": base, "raw_kb": len(raw) >> 10, "bin_kb": len(z) >> 10, "bad": bad}

if __name__ == '__main__':
    print('DITTO EXPORT:', build_ditto())
