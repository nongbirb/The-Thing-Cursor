"""blender -b art/meow_cat.blend -P art/export3d.py -- OUT.bin
Her body, bones and every movement, for drawing her live. Movements are sampled from anims.py far finer than any screen refresh needs."""
import bpy, os, sys, struct, zlib
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import anims
RATE = 50                                                             # samples a second; the app blends between them
rig = bpy.data.objects['CatRig']; cat = bpy.data.objects['Cat']
MAT = {'Fur': 0, 'Iris': 1, 'Dark': 2, 'Pink': 3, 'FaceLine': 4}
FUR = ('stripe', 'patchA', 'patchB', 'points', 'white')
objs = [cat] + [bpy.data.objects[n] for n in ('EyeIris', 'EyePupil', 'EyeHappy', 'EyeShut', 'EyeDizzy', 'MouthOpen', 'Tongue')]
bones = [b.name for b in rig.data.bones if any(b.name in o.vertex_groups for o in objs)]
pos, att, idx, wgt, mat, tri, base = [], [], [], [], [], [], 0
for o in objs:
    me = o.data; me.calc_loop_triangles(); n = len(me.vertices)
    p = np.empty(n * 3, 'f4'); me.vertices.foreach_get('co', p); pos.append(p.reshape(-1, 3))
    a = np.full((n, 5), -.05, 'f4')
    if o is cat:
        for i, k in enumerate(FUR): v = np.empty(n, 'f4'); me.attributes[k].data.foreach_get('value', v); a[:, i] = v
    att.append(a); gi = [bones.index(g.name) if g.name in bones else 0 for g in o.vertex_groups]
    I, W = np.zeros((n, 4), 'u1'), np.zeros((n, 4), 'f4')
    for v in me.vertices:
        for j, g in enumerate(sorted(v.groups, key=lambda g: -g.weight)[:4]): I[v.index, j] = gi[g.group]; W[v.index, j] = g.weight
    idx.append(I); wgt.append(W / W.sum(1, keepdims=True)); mat.append(np.full((n, 1), MAT[me.materials[0].name.split('.')[0]], 'f4'))
    t = np.empty(len(me.loop_triangles) * 3, 'i4'); me.loop_triangles.foreach_get('vertices', t); tri.append(t + base); base += n
out = [b'CAT3', struct.pack('<III', len(bones), base, sum(map(len, tri)))]
for b in bones:
    m = np.array(rig.data.bones[b].matrix_local.inverted(), 'f4')[:3]; out.append(struct.pack('<B', len(b)) + b.encode() + m.tobytes())
f = np.hstack([np.vstack(pos), np.vstack(att), np.vstack(mat), np.vstack(wgt)]).astype('<f4'); out += [f.tobytes(), np.vstack(idx).tobytes(), np.concatenate(tri).astype('<i4').tobytes()]
for o in bpy.data.objects:
    if o.type == 'MESH': o.hide_viewport = True                        # only the skeleton is needed from here on
rig.animation_data.action = None; rig.pose.bones['dir'].rotation_quaternion = (1, 0, 0, 0)
out.append(struct.pack('<I', len(anims.A))); bad = 0
for name, (frames, loop, fn) in anims.A.items():
    sec = frames / anims.FPS[name]; n = max(8, round(sec * RATE)); d = np.empty((n, len(bones), 10), '<f4')
    for i in range(n):
        anims.apply(rig, fn(i / n if loop else i / (n - 1))); bpy.context.view_layer.update()
        for j, b in enumerate(bones):
            p, q, s = rig.pose.bones[b].matrix.decompose(); d[i, j] = (*p, q.x, q.y, q.z, q.w, *s)
    bad += int((~np.isfinite(d)).sum()); out.append(struct.pack('<B', len(name)) + name.encode() + struct.pack('<IBfHB', n, loop, sec, frames, anims.FPS[name]) + d.tobytes())
raw = b''.join(out); c = zlib.compressobj(9, zlib.DEFLATED, -15); z = c.compress(raw) + c.flush()
open(sys.argv[sys.argv.index('--') + 1], 'wb').write(z)
print('EXPORT', len(bones), 'bones', base, 'verts', len(raw) >> 10, 'KB raw', len(z) >> 10, 'KB packed; bad numbers', bad)
