"""blender -b art/meow_cat.blend -P art/render.py -- OUT [--only walk,run] [--dirs 0,1] [--shard i/n] [--step k]
Writes one multilayer EXR of masks per frame. Direction 0 faces the viewer, then turns 45 degrees at a time to screen right."""
import bpy, os, sys, math, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import anims
ap = argparse.ArgumentParser()
ap.add_argument('out'); ap.add_argument('--only'); ap.add_argument('--dirs', default='0,1,2,3,4,5,6,7')
ap.add_argument('--shard', default='0/1'); ap.add_argument('--step', type=int, default=1); ap.add_argument('--res', type=int, default=640)
ap.add_argument('--live', action='store_true', help='pose from anims.py directly instead of the baked actions')
a = ap.parse_args(sys.argv[sys.argv.index('--') + 1:])
S = bpy.context.scene
S.render.resolution_x = S.render.resolution_y = a.res
bpy.data.objects['Camera'].data.ortho_scale = a.res / 256
S.view_layers[0].use_pass_z = True
if hasattr(S.render.image_settings, 'media_type'): S.render.image_settings.media_type = 'MULTI_LAYER_IMAGE'
S.render.image_settings.file_format = 'OPEN_EXR_MULTILAYER'
S.render.image_settings.color_depth = '32'
S.render.image_settings.exr_codec = 'ZIPS'
rig = bpy.data.objects['CatRig']
i, n = map(int, a.shard.split('/'))
jobs = [(k, d, f) for k in (a.only.split(',') if a.only else anims.A) for d in map(int, a.dirs.split(',')) for f in range(0, anims.A[k][0], a.step)]
jobs = jobs[len(jobs) * i // n: len(jobs) * (i + 1) // n]
cur = None
for k, d, f in jobs:
    p = os.path.join(os.path.abspath(a.out), '%s_%d_%02d.exr' % (k, d, f))
    if os.path.exists(p): continue
    if a.live:
        if rig.animation_data: rig.animation_data.action = None
        n_, loop, fn = anims.A[k]; anims.apply(rig, fn(f / n_ if loop else f / (n_ - 1)))
    elif cur != k:
        rig.animation_data.action = act = bpy.data.actions[k]
        rig.animation_data.action_slot = act.slots[0]
        cur = k
    pb = rig.pose.bones['dir']
    pb.rotation_mode = 'XYZ'; pb.rotation_euler = (0, math.radians(45 * d), 0)      # bone points up, so its Y is the turn axis
    S.frame_set(f)
    S.render.filepath = p
    bpy.ops.render.render(write_still=True)
print('RENDERED', len(jobs))
