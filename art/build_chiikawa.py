"""Sculpts, rigs, animates, and exports Chiikawa, Hachiware, and Usagi for Meow Cursor.
Outputs:
  assets/chiikawa3d.bin, assets/hachiware3d.bin, assets/usagi3d.bin (CAT3 format, 50 Hz)
  art/chiikawa.blend, art/hachiware.blend, art/usagi.blend

Character space (matching art/build_cat.py & src/Live.cs):
  faces -Y, +X is character's left (screen right), +Z up, floor at Z=0.
"""
import bpy
import bmesh
import math
import os
import sys
import struct
import zlib
import numpy as np
import openvdb as vdb
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import chiikawa_anims as CA

VOX = 0.015
RATE = 50

# Material indices matching src/Live.cs CatF shader:
# 0=Fur, 5=PureWhite, 6=WarmInk, 7=BlushPink, 8=TonguePink, 9=TearBlue
MAT_ID = {'Fur': 0, 'White': 5, 'Ink': 6, 'Blush': 7, 'Tongue': 8, 'Tear': 9}
FUR_ATTRS = ('stripe', 'patchA', 'patchB', 'points', 'white')

# ------------------------------------------------------------------ scene cleanup (safe for MCP & CLI)
def clear_scene():
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for m in list(bpy.data.meshes):
        bpy.data.meshes.remove(m, do_unlink=True)
    for a in list(bpy.data.armatures):
        bpy.data.armatures.remove(a, do_unlink=True)
    for act in list(bpy.data.actions):
        bpy.data.actions.remove(act, do_unlink=True)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat, do_unlink=True)

# ------------------------------------------------------------------ SDF primitives
def ell(p, c, r):
    c = np.array(c, dtype=np.float32)
    r = np.array(r, dtype=np.float32)
    q = (p - c) / r
    k0 = np.linalg.norm(q, axis=-1)
    k1 = np.linalg.norm(q / r, axis=-1)
    return k0 * (k0 - 1.0) / np.maximum(k1, 1e-6)

def capsule(p, a, b, ra, rb):
    a = np.array(a, dtype=np.float32)
    b = np.array(b, dtype=np.float32)
    ba = b - a
    pa = p - a
    h = np.clip((pa @ ba) / max(float(ba @ ba), 1e-8), 0.0, 1.0)
    d = pa - h[..., None] * ba
    return np.linalg.norm(d, axis=-1) - (ra + (rb - ra) * h)

def smin(a, b, k):
    h = np.maximum(k - np.abs(a - b), 0.0) / k
    return np.minimum(a, b) - h * h * k * 0.25

# ------------------------------------------------------------------ Character part SDFs (for sculpting AND skinning!)
def char_parts(char, p):
    # Scale slightly tuned so visual height matches Meow Cursor's Body.Standing (~1.17) cleanly!
    P = {}
    if char == 'usagi':
        # Wide plump mochi head matching media_1798191017444_c163cae8.jpg
        P['head']  = ell(p, (0.0, 0.0, 0.595), (0.405, 0.335, 0.318))
        P['neck']  = ell(p, (0.0, 0.005, 0.455), (0.340, 0.300, 0.160))
        P['chest'] = ell(p, (0.0, 0.015, 0.365), (0.330, 0.290, 0.210))
        P['spine'] = ell(p, (0.0, 0.020, 0.285), (0.320, 0.285, 0.195))
        P['hips']  = ell(p, (0.0, 0.020, 0.215), (0.290, 0.265, 0.165))
        # Close-set 2-segment plush bunny ears for dynamic floppy follow-through!
        for s, k in ((1, 'L'), (-1, 'R')):
            P['ear.' + k]       = capsule(p, (s * 0.078, 0.02, 0.855), (s * 0.083, 0.02, 1.065), 0.075, 0.068)
            P['ear.' + k + '2'] = capsule(p, (s * 0.083, 0.02, 1.065), (s * 0.088, 0.02, 1.240), 0.068, 0.060)
    else:
        P['head']  = ell(p, (0.0, 0.0, 0.605), (0.388, 0.340, 0.326))
        P['neck']  = ell(p, (0.0, 0.005, 0.460), (0.335, 0.300, 0.160))
        P['chest'] = ell(p, (0.0, 0.015, 0.365), (0.325, 0.290, 0.210))
        P['spine'] = ell(p, (0.0, 0.020, 0.285), (0.315, 0.285, 0.195))
        P['hips']  = ell(p, (0.0, 0.020, 0.215), (0.285, 0.265, 0.165))
        for s, k in ((1, 'L'), (-1, 'R')):
            if char == 'chiikawa':
                P['ear.' + k] = ell(p, (s * 0.240, 0.02, 0.892), (0.088, 0.075, 0.086))
            else:  # hachiware pointed cat ears
                P['ear.' + k] = capsule(p, (s * 0.200, 0.02, 0.825), (s * 0.288, 0.03, 1.032), 0.112, 0.028)

    # Stubby mochi arms & legs (resting squarely on Z = 0!)
    ax_s = 0.285 if char == 'usagi' else 0.272
    for s, k in ((1, 'L'), (-1, 'R')):
        P['arm.' + k] = capsule(p, (s * ax_s, -0.02, 0.395), (s * (ax_s + 0.112), -0.09, 0.312), 0.064, 0.050)
        P['leg.' + k] = capsule(p, (s * 0.125, 0.00, 0.145), (s * 0.132, -0.02, 0.052), 0.068, 0.052)

    if char == 'hachiware':
        P['tail1'] = capsule(p, (0.0, 0.26, 0.205), (0.06, 0.38, 0.240), 0.052, 0.048)
        P['tail2'] = capsule(p, (0.06, 0.38, 0.240), (0.11, 0.45, 0.315), 0.048, 0.042)
        P['tail3'] = capsule(p, (0.11, 0.45, 0.315), (0.14, 0.46, 0.405), 0.042, 0.036)
    else:
        P['tail1'] = ell(p, (0.0, 0.31, 0.205), (0.085, 0.085, 0.080))
    if char=='momonga':
        del P['tail1']
        for sign,side in ((1,'L'),(-1,'R')):
            # Sweep the rim out from the skull, then curl the crown inward.
            base=capsule(p,(sign*.212,.012,.864),(sign*.259,.015,.962),.083,.098)
            hook=capsule(p,(sign*.258,.015,.964),(sign*.195,-.004,1.031),.096,.078)
            P['ear.'+side]=smin(base,hook,.026)
            fan=ell(p,(sign*.362,-.022,.556),(.146,.155,.135))
            for j in range(3):
                fan=smin(fan,ell(p,(sign*(.431-.023*j),-.034,.626-.067*j),(.081,.113,.055)),.016)
            P['head']=smin(P['head'],fan,.036)
            for j in (-1,0,1):
                key='arm.'+side
                P[key]=smin(P[key],ell(p,(sign*(.405+.019*j),-.099,.279+.014*j),(.017,.032,.026)),.009)
    if char=='pikachu':
        del P['tail1']
        P['chest']=ell(p,(0,.01,.375),(.357,.313,.282))
        P['hips']=ell(p,(0,.012,.239),(.338,.293,.19))
        for s,k in ((1,'L'),(-1,'R')):
            del P['leg.'+k], P['arm.'+k]
            P['ear.'+k]=capsule(p,(s*.207,.015,.817),(s*.372,.012,1.044),.092,.009)
    return P

def body_sdf(char, p):
    P = char_parts(char, p)
    trunk = smin(smin(P['head'], P['chest'], 0.14), P['hips'], 0.13)
    d = trunk
    if char == 'usagi':
        # Continuous surface independent of the two articulated bone segments.
        ears = np.minimum(*(capsule(p, (s*.078,.02,.855), (s*.088,.02,1.24), .075,.060) for s in (-1,1)))
        d = smin(d, ears, 0.032)
    else:
        ears = np.minimum(P['ear.L'], P['ear.R'])
        d = smin(d, ears, 0.052)
    if char=='pikachu': return d  # Separate paws leave the torso weights intact.
    arms = np.minimum(P['arm.L'], P['arm.R'])
    legs = np.minimum(P['leg.L'], P['leg.R'])
    d = smin(d, arms, 0.045)
    d = smin(d, legs, 0.042)
    if char == 'hachiware':
        tl = smin(smin(P['tail1'], P['tail2'], 0.035), P['tail3'], 0.035)
    else:
        if char=='momonga': return d
        tl = P['tail1']
    return smin(d, tl, 0.042)

# ------------------------------------------------------------------ 2D curve samplers & Decal builder (projected onto head BVH)
def quad_sample(p0, p1, p2, steps=10):
    pts = []
    for i in range(steps + 1):
        t = i / steps
        u = 1.0 - t
        pts.append((u*u*p0[0] + 2*u*t*p1[0] + t*t*p2[0], u*u*p0[1] + 2*u*t*p1[1] + t*t*p2[1]))
    return pts

def bezier_sample(p0, p1, p2, p3, steps=16):
    pts = []
    for i in range(steps + 1):
        t = i / steps
        u = 1.0 - t
        x = u**3*p0[0] + 3*u**2*t*p1[0] + 3*u*t**2*p2[0] + t**3*p3[0]
        z = u**3*p0[1] + 3*u**2*t*p1[1] + 3*u*t**2*p2[1] + t**3*p3[1]
        pts.append((x, z))
    return pts

class DecalBuilder:
    """Packs multiple flat projected discs, polygons, and rounded strokes into one mesh per (material, bone)."""
    def __init__(self, bvh, name, mat_name, bone_name):
        self.bvh = bvh
        self.name = name
        self.mat_name = mat_name
        self.bone_name = bone_name
        self.v = []
        self.f = []

    def onto(self, px, pz, lift):
        hit, nrm, _, _ = self.bvh.ray_cast(Vector((px, -1.0, pz)), Vector((0, 1, 0)))
        if hit is None:
            return Vector((px, -0.34 - lift, pz))
        if nrm.y > 0:
            nrm = -nrm
        return hit + (nrm * 0.65 + Vector((0, -0.35, 0))).normalized() * lift

    def oval(self, cx, cz, rx, rz, lift, seg=24, rot_deg=0):
        base = len(self.v)
        self.v.append(self.onto(cx, cz, lift))
        rad = math.radians(rot_deg)
        ca, sa = math.cos(rad), math.sin(rad)
        for k in range(seg):
            a = 2 * math.pi * k / seg
            dx, dz = math.cos(a) * rx, math.sin(a) * rz
            self.v.append(self.onto(cx + dx * ca - dz * sa, cz + dx * sa + dz * ca, lift))
        for k in range(seg):
            self.f.append((base, base + 1 + k, base + 1 + (k + 1) % seg))
        return self

    def poly(self, xz_ring, lift):
        cx = sum(p[0] for p in xz_ring) / len(xz_ring)
        cz = sum(p[1] for p in xz_ring) / len(xz_ring)
        base = len(self.v)
        self.v.append(self.onto(cx, cz, lift))
        for x, z in xz_ring:
            self.v.append(self.onto(x, z, lift))
        n = len(xz_ring)
        for k in range(n):
            self.f.append((base, base + 1 + k, base + 1 + (k + 1) % n))
        return self

    def stroke(self, pts2, w, lift):
        n = len(pts2)
        for i in range(n - 1):
            (x0, z0), (x1, z1) = pts2[i], pts2[i + 1]
            L = math.hypot(x1 - x0, z1 - z0)
            if L < 1e-6:
                continue
            nx, nz = -(z1 - z0) / L * w, (x1 - x0) / L * w
            b = len(self.v)
            self.v += [
                self.onto(x0 + nx, z0 + nz, lift),
                self.onto(x0 - nx, z0 - nz, lift),
                self.onto(x1 - nx, z1 - nz, lift),
                self.onto(x1 + nx, z1 + nz, lift),
            ]
            self.f.append((b, b + 1, b + 2, b + 3))
        # Round joints & caps
        for q in (pts2[0], pts2[-1], *pts2[1:-1]):
            self.oval(q[0], q[1], w, w, lift, seg=10)
        return self

    def star4(self, cx, cz, r_out, r_in, lift):
        ring = []
        for i in range(8):
            a = i * math.pi / 4
            r = r_out if i % 2 == 0 else r_in
            ring.append((cx + math.cos(a) * r, cz + math.sin(a) * r))
        return self.poly(ring, lift)

    def build(self, mats, rig, ad):
        if not self.v:
            return None
        me = bpy.data.meshes.new(self.name)
        me.from_pydata([tuple(q) for q in self.v], [], self.f)
        # Ensure normals face outward (-Y)
        bm = bmesh.new()
        bm.from_mesh(me)
        for face in bm.faces:
            if face.normal.y > 0:
                face.normal_flip()
        bm.to_mesh(me)
        bm.free()
        me.update()
        me.materials.append(mats[self.mat_name])
        obj = bpy.data.objects.new(self.name, me)
        bpy.context.collection.objects.link(obj)
        ad.bones[self.bone_name].use_deform = True
        obj.vertex_groups.new(name=self.bone_name).add(range(len(self.v)), 1.0, 'REPLACE')
        obj.modifiers.new('Rig', 'ARMATURE').object = rig
        return obj

# ------------------------------------------------------------------ Build all face decals for each character!
def build_face_decals(char, bvh, mats, rig, ad):
    """Builds exact approved Nagano expressions for Chiikawa, Hachiware, and ALL 5 Official Usagi expressions!"""
    buckets = {}
    def D(bone, mat):
        key = (bone, mat)
        if key not in buckets:
            buckets[key] = DecalBuilder(bvh, f"{char}_{bone}_{mat}", mat, bone)
        return buckets[key]

    def add_sweat(bone, cx, cz, scale, lift=0.011):
        def ring(s):
            pts = []
            for i in range(18):
                a = 2 * math.pi * i / 18
                x = math.sin(a) * (0.55 - 0.30 * math.cos(a)) * s
                z = math.cos(a) * 0.95 * s
                pts.append((cx + x, cz + z))
            return pts
        D(bone, 'Ink').poly(ring(scale * 1.32), lift)
        D(bone, 'Tear').poly(ring(scale * 0.92), lift + 0.003)
        D(bone, 'White').oval(cx - scale * 0.16, cz - scale * 0.18, scale * 0.18, scale * 0.25, lift + 0.005, seg=12)

    def add_nagano_eye(bone, ex, ez, rx=0.052, rz=0.054):
        D(bone, 'Ink').oval(ex, ez, rx, rz, 0.013)
        D(bone, 'White').oval(ex - 0.003, ez + rz * 0.24, rx * 0.40, rz * 0.27, 0.017, seg=18)
        c_pts = quad_sample((ex - rx * 0.35, ez - rz * 0.45), (ex, ez - rz * 0.64), (ex + rx * 0.35, ez - rz * 0.45), 10)
        D(bone, 'White').stroke(c_pts, rx * 0.080, 0.0175)

    def add_w_lip(bone, z, w=0.042, lift=0.0185):
        left = quad_sample((-w, z - 0.005), (-w * 0.43, z - 0.026), (0.0, z + 0.004), 10)
        right = quad_sample((0.0, z + 0.004), (w * 0.43, z - 0.026), (w, z - 0.005), 10)
        D(bone, 'Ink').stroke(left + right[1:], 0.0102, lift)
        D(bone, 'Ink').stroke([(0.0, z + 0.002), (0.0, z + 0.015)], 0.0094, lift)

    def add_chin(bone, z_chin, lift=0.017):
        c_pts = quad_sample((-0.016, z_chin + 0.008), (0.0, z_chin), (0.016, z_chin + 0.008), 8)
        D(bone, 'Ink').stroke(c_pts, 0.0084, lift)

    def u_ring(z, sx, sz, drop=0.032):
        pts = []
        for i in range(17):
            a = math.pi + math.pi * (i / 16.0)
            pts.append((math.cos(a) * sx, z - drop + math.sin(a) * sz))
        pts.append((sx * 1.02, z - 0.010))
        pts.append((-sx * 1.02, z - 0.010))
        return pts

    # Permanent blush cheeks (attached directly to 'head'!)
    if char == 'usagi':
        ez, mz, ex_off = 0.614, 0.554, 0.128
        bx, bz = 0.250, 0.554
        # 3-hatch pink blushes matching all 5 official Usagi figures!
        for s in (-1, 1):
            cx = s * bx
            D('head', 'Blush').oval(cx, bz, 0.073, 0.043, 0.006)
            for k in (-1, 0, 1):
                hx = cx + k * 0.026
                D('head', 'Ink').stroke([(hx - 0.009, bz - 0.020), (hx + 0.009, bz + 0.020)], 0.0064, 0.010)
            # Signature giant sweeping curved eyebrows permanently on head!
            pts = bezier_sample(
                (s * 0.072, ez + 0.190),
                (s * 0.182, ez + 0.214),
                (s * 0.280, ez + 0.152),
                (s * 0.288, ez + 0.026),
                steps=18
            )
            D('head', 'Ink').stroke(pts, 0.0095, 0.012)

        # ---- ALL 5 OFFICIAL USAGI EXPRESSIONS (matched 1:1 to media_1798191017444_c163cae8.jpg) ----
        # Eyes: def (normal glossy), blank (pure white hollow circle), teary (watery + asymmetric white tears), shut (sleep)
        for s in (-1, 1):
            ex = s * ex_off
            # eyes_def
            add_nagano_eye('eyes_def', ex, ez, rx=0.050, rz=0.046)
            # eyes_blank (Bottom-Left: pure white hollow circle, bold warm-brown ring!)
            D('eyes_blank', 'Ink').oval(ex, ez, 0.048, 0.046, 0.013)
            D('eyes_blank', 'White').oval(ex, ez, 0.029, 0.028, 0.017, seg=20)
            # eyes_teary (Bottom-Right: glossy eye + white lower pool + short screen-left drop / long screen-right stream!)
            D('eyes_teary', 'Ink').oval(ex, ez, 0.054, 0.050, 0.013)
            D('eyes_teary', 'White').oval(ex - 0.004, ez + 0.012, 0.019, 0.012, 0.017, seg=16)
            D('eyes_teary', 'White').oval(ex, ez - 0.019, 0.036, 0.013, 0.0165, seg=18)
            if s == -1:  # screen-left (-X): short plump white teardrop
                t_pts = [(-0.024, 0.004), (-0.028, -0.022), (-0.018, -0.044), (0.0, -0.050),
                         (0.018, -0.044), (0.024, -0.020), (0.016, 0.004)]
                D('eyes_teary', 'Ink').poly([(ex + x * 1.25, ez - 0.042 + z * 1.18) for x, z in t_pts], 0.015)
                D('eyes_teary', 'White').poly([(ex + x * 0.80, ez - 0.044 + z * 0.86) for x, z in t_pts], 0.018)
            else:        # screen-right (+X): iconic long dangling white tear stream!
                drip = [(-0.024, 0.005), (-0.016, -0.032), (-0.014, -0.075), (-0.026, -0.125),
                        (-0.020, -0.155), (0.002, -0.162), (0.022, -0.150), (0.024, -0.118),
                        (0.014, -0.070), (0.022, -0.028), (0.028, 0.005)]
                tx, ty = ex + 0.012, ez - 0.042
                D('eyes_teary', 'Ink').poly([(tx + x * 1.32, ty + z * 1.06) for x, z in drip], 0.015)
                D('eyes_teary', 'White').poly([(tx + x * 0.72, ty + z * 0.94 - 0.004) for x, z in drip], 0.018)
            # eyes_shut (sleep)
            epts = quad_sample((ex - 0.046, ez + 0.005), (ex, ez - 0.024), (ex + 0.046, ez + 0.005), 10)
            D('eyes_shut', 'Ink').stroke(epts, 0.0105, 0.016)

        # Mouths: pout (Top-Left & Bottom-Left), yaha (Top-Right & Bottom-Right), blep (Center!)
        # 1. mouth_pout
        add_w_lip('mouth_pout', mz, w=0.046)
        hook = bezier_sample((-0.012, mz - 0.022), (-0.024, mz - 0.044), (0.004, mz - 0.056), (0.020, mz - 0.044), 12)
        D('mouth_pout', 'Ink').stroke(hook, 0.0088, 0.0175)
        # 2. mouth_yaha
        zm = mz + 0.006
        D('mouth_yaha', 'Ink').poly(u_ring(zm, 0.040, 0.064, drop=0.036), 0.013)
        D('mouth_yaha', 'Tongue').oval(0.0, zm - 0.064, 0.022, 0.029, 0.016, seg=18)
        add_w_lip('mouth_yaha', zm, w=0.046)
        add_chin('mouth_yaha', zm - 0.132)
        # 3. mouth_blep (Center: plump tilted pink tongue down-and-screen-right (+X)!)
        bx_t, bz_t = 0.022, mz - 0.052
        D('mouth_blep', 'Ink').oval(bx_t, bz_t, 0.046, 0.054, 0.0135, rot_deg=28)
        D('mouth_blep', 'Tongue').oval(bx_t, bz_t, 0.032, 0.040, 0.0160, rot_deg=28)
        D('mouth_blep', 'Ink').stroke([(0.009, mz - 0.020), (0.022, mz - 0.044)], 0.0058, 0.0175)
        add_w_lip('mouth_blep', mz, w=0.046)

    elif char == 'chiikawa':
        ez, mz, ex_off = 0.625, 0.556, 0.128
        bx, bz = 0.236, 0.562
        # Permanent 4-hatch pink blushes on head
        for s in (-1, 1):
            cx = s * bx
            D('head', 'Blush').oval(cx, bz, 0.078, 0.046, 0.008)
            for k in (-1.5, -0.5, 0.5, 1.5):
                hx = cx + k * 0.024
                D('head', 'Ink').stroke([(hx - 0.010, bz - 0.021), (hx + 0.010, bz + 0.021)], 0.0064, 0.012)

        # Eyes: def, happy, cry (Ref #1 trembling), teary (Ref #2 crying U-drops), panic, shut
        for s in (-1, 1):
            ex = s * ex_off
            # def
            add_nagano_eye('eyes_def', ex, ez)
            D('eyes_def', 'Ink').stroke(quad_sample((ex - s * 0.036, ez + 0.118), (ex, ez + 0.116), (ex + s * 0.038, ez + 0.098), 10), 0.0092, 0.016)
            # happy (^ ^)
            D('eyes_happy', 'Ink').stroke(quad_sample((ex - 0.048, ez - 0.008), (ex, ez + 0.032), (ex + 0.048, ez - 0.008), 12), 0.0115, 0.016)
            D('eyes_happy', 'Ink').stroke(quad_sample((ex - s * 0.034, ez + 0.110), (ex, ez + 0.114), (ex + s * 0.034, ez + 0.096), 10), 0.0092, 0.016)

            # cry — EXACT Ref #1 (media_1798192628964_f086a8c6.jpg):
            # Glossy big dark eyes + big white upper oval + white bottom crescent + WAVY WHITE overflowing tear puddle outlined in brown
            # + wiggly trembling brows (~  ||  ~)!
            add_nagano_eye('eyes_cry', ex, ez, rx=0.055, rz=0.057)
            # Wavy overflowing white tear puddle hanging directly off lower edge of eye!
            wavy_drip = [
                (-0.046,  0.002), (-0.048, -0.024), (-0.028, -0.022), (-0.014, -0.054),
                ( 0.002, -0.058), ( 0.018, -0.050), ( 0.028, -0.022), ( 0.046, -0.022), ( 0.046, 0.002)
            ]
            # Flip horizontally for symmetry & shift slightly outward like ref!
            wx = ex + s * 0.004
            wy = ez - 0.046
            D('eyes_cry', 'Ink').poly([(wx + s * x * 1.15, wy + z * 1.15) for x, z in wavy_drip], 0.014)
            D('eyes_cry', 'White').poly([(wx + s * x * 0.85, wy + z * 0.84 + 0.003) for x, z in wavy_drip], 0.0165)
            # Wiggly trembling eyebrow (~)
            wb = [(ex - s * 0.046, ez + 0.118), (ex - s * 0.022, ez + 0.104),
                  (ex + s * 0.006, ez + 0.124), (ex + s * 0.036, ez + 0.112)]
            D('eyes_cry', 'Ink').stroke(wb, 0.0076, 0.016)

            # teary — EXACT Ref #2 (media_1798192635220_cb047936.jpg):
            # Big extra-glossy watery Nagano eyes (huge white upper oval + bold wavy white lower rim)
            # + plump WHITE U-shaped teardrop hanging cleanly below each eye (outlined in brown) + soft worried brows!
            D('eyes_teary', 'Ink').oval(ex, ez, 0.058, 0.059, 0.013)
            D('eyes_teary', 'White').oval(ex, ez + 0.014, 0.030, 0.022, 0.017, seg=18)
            # Wavy shimmering white puddle inside lower eye rim
            D('eyes_teary', 'White').oval(ex, ez - 0.026, 0.036, 0.012, 0.017, seg=16)
            # Plump U-shaped white teardrop outlined in warm brown hanging right beneath eye!
            u_drop = [(-0.024, 0.006), (-0.028, -0.024), (-0.018, -0.052), (0.0, -0.058),
                      (0.018, -0.052), (0.028, -0.024), (0.024, 0.006)]
            tx_c = ex + s * 0.008
            ty_c = ez - 0.054
            D('eyes_teary', 'Ink').poly([(tx_c + x * 1.24, ty_c + z * 1.14) for x, z in u_drop], 0.0145)
            D('eyes_teary', 'White').poly([(tx_c + x * 0.76, ty_c + z * 0.85 + 0.003) for x, z in u_drop], 0.017)
            # Soft worried flat-tilted brows (exact Ref #2!)
            D('eyes_teary', 'Ink').stroke([(ex - s * 0.032, ez + 0.112), (ex + s * 0.032, ez + 0.104)], 0.0086, 0.016)

            # panic (pinpoint eyes + worried brows + cold sweat drop on right temple)
            D('eyes_panic', 'Ink').oval(ex, ez, 0.024, 0.026, 0.014, seg=16)
            D('eyes_panic', 'Ink').stroke(quad_sample((ex - s * 0.038, ez + 0.124), (ex, ez + 0.110), (ex + s * 0.036, ez + 0.086), 10), 0.0092, 0.016)
            # shut (sleep)
            D('eyes_shut', 'Ink').stroke(quad_sample((ex - 0.046, ez + 0.005), (ex, ez - 0.024), (ex + 0.046, ez + 0.005), 10), 0.0105, 0.016)
            D('eyes_shut', 'Ink').stroke(quad_sample((ex - s * 0.034, ez + 0.108), (ex, ez + 0.106), (ex + s * 0.034, ez + 0.092), 8), 0.0088, 0.016)

        # Two tiny vertical furrow dashes (| |) between Chiikawa's trembling brows (exact Ref #1!)
        D('eyes_cry', 'Ink').stroke([(-0.020, ez + 0.098), (-0.024, ez + 0.126)], 0.0068, 0.016)
        D('eyes_cry', 'Ink').stroke([( 0.020, ez + 0.098), ( 0.024, ez + 0.126)], 0.0068, 0.016)
        add_sweat('eyes_panic', 0.240, 0.725, 0.042, 0.015)

        # Mouths: def (official clean open U smile), closed (Ref #2 tight w + chin), cry (Ref #1 trembling pinched w frown), gasp
        D('mouth_def', 'Ink').poly(u_ring(mz, 0.039, 0.049, drop=0.030), 0.013)
        D('mouth_def', 'White').poly(u_ring(mz, 0.025, 0.035, drop=0.030), 0.0155)
        add_w_lip('mouth_def', mz, w=0.041)
        add_chin('mouth_def', mz - 0.103)

        add_w_lip('mouth_closed', mz, w=0.040)
        add_chin('mouth_closed', mz - 0.051)

        # mouth_cry — EXACT Ref #1 (media_1798192628964_f086a8c6.jpg): pinched trembling 'w' frown with quiver ticks underneath!
        left_f  = quad_sample((-0.046, mz - 0.014), (-0.022, mz - 0.028), (0.0, mz + 0.002), 10)
        right_f = quad_sample((0.0, mz + 0.002), (0.022, mz - 0.028), (0.046, mz - 0.014), 10)
        D('mouth_cry', 'Ink').stroke(left_f + right_f[1:], 0.0102, 0.0185)
        D('mouth_cry', 'Ink').stroke([(0.0, mz + 0.002), (0.0, mz + 0.016)], 0.0094, 0.0185)
        # Pinched quiver corners turning downward like Ref #1 + tiny chin quiver marks
        D('mouth_cry', 'Ink').stroke([(-0.026, mz - 0.022), (-0.036, mz - 0.038)], 0.0072, 0.0175)
        D('mouth_cry', 'Ink').stroke([( 0.026, mz - 0.022), ( 0.036, mz - 0.038)], 0.0072, 0.0175)
        D('mouth_cry', 'Ink').stroke([(-0.016, mz - 0.034), (-0.022, mz - 0.044)], 0.0055, 0.017)
        D('mouth_cry', 'Ink').stroke([( 0.000, mz - 0.038), ( 0.000, mz - 0.048)], 0.0055, 0.017)
        D('mouth_cry', 'Ink').stroke([( 0.016, mz - 0.034), ( 0.022, mz - 0.044)], 0.0055, 0.017)

        D('mouth_gasp', 'Ink').oval(0.0, mz - 0.016, 0.028, 0.032, 0.014, seg=18)
        D('mouth_gasp', 'Tongue').oval(0.0, mz - 0.016, 0.016, 0.020, 0.017, seg=16)

    else:  # hachiware
        ez, mz, ex_off = 0.625, 0.556, 0.128
        bx, bz = 0.236, 0.562
        for s in (-1, 1):
            cx = s * bx
            D('head', 'Blush').oval(cx, bz, 0.078, 0.046, 0.008)
            for k in (-1.5, -0.5, 0.5, 1.5):
                hx = cx + k * 0.024
                D('head', 'Ink').stroke([(hx - 0.010, bz - 0.021), (hx + 0.010, bz + 0.021)], 0.0064, 0.012)

        # Eyes: def, sparkle, happy, worried, shut (with tiny official dot-dash brows under the inked blue bangs!)
        for s in (-1, 1):
            ex = s * ex_off
            bx_h = s * 0.124
            # def
            add_nagano_eye('eyes_def', ex, ez)
            D('eyes_def', 'Ink').stroke([(bx_h - s * 0.012, ez + 0.114), (bx_h + s * 0.012, ez + 0.106)], 0.0092, 0.016)
            # sparkle (awed 4-point star!)
            D('eyes_sparkle', 'Ink').oval(ex, ez, 0.054, 0.058, 0.013)
            D('eyes_sparkle', 'White').star4(ex - 0.004, ez + 0.012, 0.034, 0.011, 0.018)
            D('eyes_sparkle', 'White').stroke(quad_sample((ex - 0.024, ez - 0.026), (ex, ez - 0.038), (ex + 0.024, ez - 0.026), 8), 0.0052, 0.018)
            D('eyes_sparkle', 'Ink').stroke([(bx_h - s * 0.012, ez + 0.118), (bx_h + s * 0.012, ez + 0.110)], 0.0092, 0.016)
            # happy (^ ^)
            D('eyes_happy', 'Ink').stroke(quad_sample((ex - 0.048, ez - 0.008), (ex, ez + 0.032), (ex + 0.048, ez - 0.008), 12), 0.0115, 0.016)
            D('eyes_happy', 'Ink').stroke([(bx_h - s * 0.012, ez + 0.118), (bx_h + s * 0.012, ez + 0.110)], 0.0092, 0.016)
            # worried ("Nanto ka nare!")
            D('eyes_worried', 'Ink').oval(ex, ez, 0.050, 0.054, 0.013)
            D('eyes_worried', 'Tear').oval(ex, ez - 0.020, 0.034, 0.020, 0.016, seg=16)
            D('eyes_worried', 'White').oval(ex, ez + 0.015, 0.022, 0.015, 0.018, seg=14)
            D('eyes_worried', 'Ink').stroke([(bx_h - s * 0.020, ez + 0.122), (bx_h + s * 0.018, ez + 0.098)], 0.0092, 0.016)
            # shut (sleep)
            D('eyes_shut', 'Ink').stroke(quad_sample((ex - 0.046, ez + 0.005), (ex, ez - 0.024), (ex + 0.046, ez + 0.005), 10), 0.0105, 0.016)
            D('eyes_shut', 'Ink').stroke([(bx_h - s * 0.012, ez + 0.110), (bx_h + s * 0.012, ez + 0.104)], 0.0088, 0.016)
        add_sweat('eyes_worried', 0.242, 0.710, 0.040, 0.015)

        # Mouths: def (official happy smile + pink tongue + tiny white fangs!), closed, wobble
        D('mouth_def', 'Ink').poly(u_ring(mz, 0.039, 0.050, drop=0.030), 0.013)
        D('mouth_def', 'Tongue').oval(0.0, mz - 0.048, 0.020, 0.020, 0.0155, seg=16)
        D('mouth_def', 'White').oval(-0.017, mz - 0.022, 0.0058, 0.0058, 0.0165, seg=10)
        D('mouth_def', 'White').oval( 0.017, mz - 0.022, 0.0058, 0.0058, 0.0165, seg=10)
        add_w_lip('mouth_def', mz, w=0.041)
        add_chin('mouth_def', mz - 0.103)

        add_w_lip('mouth_closed', mz, w=0.038)
        add_chin('mouth_closed', mz - 0.051)

        wpts = [(-0.038, mz - 0.016), (-0.019, mz - 0.004), (0.0, mz - 0.016), (0.019, mz - 0.004), (0.038, mz - 0.016)]
        D('mouth_wobble', 'Ink').stroke(wpts, 0.0095, 0.016)

    built = []
    for db in buckets.values():
        o = db.build(mats, rig, ad)
        if o is not None:
            built.append(o)
    return built

# ------------------------------------------------------------------ Build + Rig + Export one character
def build_and_export(char, green=False):
    from green import outfit, colors
    name = 'usagiGreen' if green else char
    if green:
        MAT_ID.update({key: i for i,key in enumerate(colors, 24)})
    if char=='momonga':
        import momonga as mo
        MAT_ID.update(Sky=38,Cloud=39,Plum=40)
    if char=='pikachu':
        import pikachu as pk
        MAT_ID.update(Fur=47,Paw=48,Coal=41,Berry=42,Cocoa=43,Lemon=44,Drop=46)
    clear_scene()
    scene = bpy.context.scene

    # 1. Sculpt body via SDF + OpenVDB
    hi_z = 1.38 if char == 'usagi' else 1.16
    lo = np.array([-0.54, -0.44, -0.05], dtype=np.float32)
    hi = np.array([ 0.54,  0.56,  hi_z], dtype=np.float32)
    n = np.ceil((hi - lo) / VOX).astype(int)
    g = np.stack(np.meshgrid(*[lo[i] + VOX * np.arange(n[i], dtype=np.float32) for i in range(3)], indexing='ij'), -1)
    field = body_sdf(char, g).astype(np.float32)
    grid = vdb.FloatGrid(1.0)
    grid.copyFromArray(np.clip(field, -0.06, 0.06))
    pts, tris, quads = grid.convertToPolygons(0.0)
    verts = [tuple(lo + p * VOX) for p in pts]
    faces = [tuple(int(i) for i in f) for f in list(tris) + list(quads)]

    me = bpy.data.meshes.new(char + '_Body')
    me.from_pydata(verts, [], faces)
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    me.update()
    me.shade_smooth()

    body = bpy.data.objects.new('Cat', me)
    scene.collection.objects.link(body)
    sm = body.modifiers.new('Smooth', 'SMOOTH')
    sm.factor = 0.5
    sm.iterations = 4
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.modifier_apply(modifier='Smooth')
    bpy.context.view_layer.update()

    # Keep feet resting cleanly on Z = 0
    min_z = min(v.co.z for v in me.vertices)
    if abs(min_z) > 1e-4:
        for v in me.vertices:
            v.co.z -= min_z
        me.update()

    V = np.array([v.co[:] for v in me.vertices], dtype=np.float32)
    E = np.array([e.vertices[:] for e in me.edges], dtype=np.int32)
    deg = np.maximum(1, np.bincount(E.ravel(), minlength=len(V)))[:, None]

    # 2. Fur pattern fields (exact CAT3 attribute names: stripe, patchA, patchB, points, white; >0 = inside!)
    P = char_parts(char, V)
    zero = np.full(len(V), -0.05, dtype=np.float32)
    patchA = zero.copy()
    patchB = zero.copy()
    if char == 'hachiware':
        x, y, z = V.T
        # Exact 360-degree continuous curved hairline matching official 3D figure (front M-part, gentle side wave, curved back center dip!):
        front_peak = 0.115 * np.exp(-((np.abs(x) / 0.115) ** 1.4))
        back_peak  = 0.088 * np.exp(-((np.abs(x) / 0.135) ** 1.5))
        t_back = np.clip((y + 0.06) / 0.12, 0.0, 1.0)
        t_back = t_back * t_back * (3.0 - 2.0 * t_back)
        side_wave = 0.022 * np.exp(-((y / 0.16) ** 2))
        bang_z = 0.768 + front_peak * (1.0 - t_back) + back_peak * t_back + side_wave
        diff = z - bang_z
        # Tail blue strictly restricted to actual tail geometry (ZERO blue patch on white lower back above tail!)
        tl_d = np.minimum(np.minimum(P['tail1'], P['tail2']), P['tail3'])
        tr_d = smin(P['hips'], P['spine'], 0.13)
        tail_blue = np.where((z < 0.48) & (y > 0.22), tr_d - tl_d - 0.008, -1.0)
        patchA = np.maximum(diff, tail_blue)
        # Thin, crisp, unbroken warm-brown hairline wrapping ALL 360 degrees around front, sides, and curved back!
        patchB = np.where(z > 0.56, 0.0090 - np.abs(diff), -0.05)
    elif char == 'usagi':
        x, y, z = V.T
        dl = np.sqrt(((x + 0.084) / 0.036) ** 2 + ((z - 1.055) / 0.150) ** 2)
        dr = np.sqrt(((x - 0.084) / 0.036) ** 2 + ((z - 1.055) / 0.150) ** 2)
        patchA = np.where(y < 0.025, (1.0 - np.minimum(dl, dr)) * 0.05, -0.05)

    for attr_name, arr in dict(stripe=zero, patchA=patchA, patchB=patchB, points=zero, white=zero).items():
        f = np.clip(arr, -0.05, 0.05).astype(np.float32)
        if attr_name == 'patchA':
            for _ in range(2):
                S = np.zeros(len(V), dtype=np.float32)
                np.add.at(S, E[:, 0], f[E[:, 1]])
                np.add.at(S, E[:, 1], f[E[:, 0]])
                f = 0.5 * f + 0.5 * S / deg[:, 0]
        elif attr_name == 'patchB':
            # Single gentle pass keeps the hairline crisp & thin without smearing it!
            S = np.zeros(len(V), dtype=np.float32)
            np.add.at(S, E[:, 0], f[E[:, 1]])
            np.add.at(S, E[:, 1], f[E[:, 0]])
            f = 0.7 * f + 0.3 * S / deg[:, 0]
        me.attributes.new(attr_name, 'FLOAT', 'POINT').data.foreach_set('value', f)

    # 3. Materials
    mats = {}
    for mname in MAT_ID:
        m = bpy.data.materials.new(mname)
        mats[mname] = m
    me.materials.append(mats['Fur'])

    # 4. Armature / Rig
    has_ear2 = (char == 'usagi')
    tail_count = 3 if char == 'hachiware' else 1
    if char == 'chiikawa':
        eye_bones = ['eyes_def', 'eyes_happy', 'eyes_cry', 'eyes_teary', 'eyes_panic', 'eyes_shut']
        mouth_bones = ['mouth_def', 'mouth_closed', 'mouth_cry', 'mouth_gasp']
    elif char == 'hachiware':
        eye_bones = ['eyes_def', 'eyes_sparkle', 'eyes_happy', 'eyes_worried', 'eyes_shut']
        mouth_bones = ['mouth_def', 'mouth_closed', 'mouth_wobble']
    else:
        eye_bones = ['eyes_def', 'eyes_blank', 'eyes_teary', 'eyes_shut']
        mouth_bones = ['mouth_pout', 'mouth_yaha', 'mouth_blep']

    if char=='momonga':
        eye_bones=['eyes_def','eyes_shut','eyes_peace','eyes_teary']
        mouth_bones=['mouth_def','mouth_yell','mouth_o','mouth_peace','mouth_sob']
    BONES = [
        ('dir',   (0, 0, 0.0),    (0, 0, 0.10),  None),
        ('root',  (0, 0, 0.0),    (0, 0, 0.12),  'dir'),
        ('body',  (0, 0, 0.28),   (0, 0, 0.44),  'root'),
        ('hips',  (0, 0.02, 0.20),(0, 0.02, 0.30),'body'),
        ('spine', (0, 0.02, 0.27),(0, 0.01, 0.37),'body'),
        ('chest', (0, 0.01, 0.36),(0, 0.0, 0.46), 'spine'),
        ('neck',  (0, 0.0, 0.46), (0, 0.0, 0.55), 'chest'),
        ('head',  (0, 0.0, 0.55), (0, 0.0, 0.82), 'neck'),
    ]
    for s, k in ((1, 'L'), (-1, 'R')):
        if char == 'usagi':
            BONES.append(('ear.' + k,       (s * 0.078, 0.02, 0.85), (s * 0.083, 0.02, 1.06), 'head'))
            BONES.append(('ear.' + k + '2', (s * 0.083, 0.02, 1.06), (s * 0.088, 0.02, 1.24), 'ear.' + k))
        elif char in ('chiikawa','momonga'):
            BONES.append(('ear.' + k, (s * 0.22, 0.02, 0.84), (s * 0.25, 0.02, 0.96), 'head'))
        else:
            BONES.append(('ear.' + k, (s * 0.20, 0.02, 0.82), (s * 0.29, 0.03, 1.04), 'head'))
        ax_s = 0.28 if char == 'usagi' else 0.27
        BONES.append(('arm.' + k, (s * ax_s, -0.02, 0.39), (s * (ax_s + 0.12), -0.09, 0.31), 'chest'))
        BONES.append(('leg.' + k, (s * 0.125, 0.0, 0.15),  (s * 0.132, -0.02, 0.04), 'hips'))

    if char=='momonga':
        for sign,side in ((1,'L'),(-1,'R')):
            BONES.append(('fist'+side,(sign*.30,-.12,.39),(sign*.30,-.12,.49),'chest'))
            BONES.append(('paw'+side,(sign*.32,-.12,.39),(sign*.32,-.12,.49),'chest'))
        for i in range(6):
            BONES.append(('tail'+str(i+1),mo.joint(i),mo.joint(i+1),'hips' if not i else 'tail'+str(i)))
    elif char == 'hachiware':
        BONES.append(('tail1', (0.0, 0.25, 0.20),  (0.06, 0.38, 0.24), 'hips'))
        BONES.append(('tail2', (0.06, 0.38, 0.24), (0.11, 0.45, 0.32), 'tail1'))
        BONES.append(('tail3', (0.11, 0.45, 0.32), (0.14, 0.46, 0.41), 'tail2'))
    else:
        BONES.append(('tail1', (0.0, 0.27, 0.20), (0.0, 0.38, 0.22), 'hips'))

    if green:
        BONES.extend([('wrist',(.433,-.147,.337),(.433,-.147,.47),'arm.L'),
                      ('cap1',(0,.24,.72),(0,.47,.68),'head'),
                      ('cap2',(0,.47,.68),(0,.70,.64),'cap1')])
    if char=='pikachu':
        eye_bones=['eyes_def','eyes_shut']
        mouth_bones=['mouth_def','mouth_sleep','mouth_o']
        BONES.append(('ball',(0,0,.5),(0,0,.6),'root'))
        for s,k in ((1,'L'),(-1,'R')):
            BONES.append(('curl'+k,(s*.23,-.10,.40),(s*.23,-.10,.48),'chest'))
            BONES.append(('pad'+k,(s*.15,-.08,.17),(s*.15,-.08,.25),'hips'))
            BONES.append(('toe'+k,(s*.16,0,.145),(s*.16,0,.21),'hips'))
            BONES.append(('elbow'+k,(s*.27,-.02,.39),(s*.27,-.02,.46),'chest'))
    for eb in eye_bones:
        BONES.append((eb, (0, -0.34, 0.62), (0, -0.34, 0.70), 'head'))
    for mb in mouth_bones:
        BONES.append((mb, (0, -0.34, 0.55), (0, -0.34, 0.63), 'head'))

    ad = bpy.data.armatures.new('CatRig')
    rig = bpy.data.objects.new('CatRig', ad)
    scene.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='EDIT')
    for bname, bh, bt, bpar in BONES:
        eb = ad.edit_bones.new(bname)
        eb.head, eb.tail = bh, bt
        if bpar:
            eb.parent = ad.edit_bones[bpar]
    bpy.ops.object.mode_set(mode='OBJECT')
    for pb in rig.pose.bones:
        pb.rotation_mode = 'QUATERNION'
    for n_nd in ['dir', 'root', 'body'] + eye_bones + mouth_bones:
        ad.bones[n_nd].use_deform = False

    # 5. Smooth relaxed geodesic skin weights (matching art/build_cat.py!)
    pnames = list(P.keys())
    D = np.stack([P[k] for k in pnames], 1)
    W = np.exp(-(D - D.min(1, keepdims=True)) / 0.012)
    W /= W.sum(1, keepdims=True)
    for _ in range(14):
        S = np.zeros_like(W)
        np.add.at(S, E[:, 0], W[E[:, 1]])
        np.add.at(S, E[:, 1], W[E[:, 0]])
        W = 0.5 * W + 0.5 * S / deg
    # Lock the front face dome cleanly to 'head' so running/leaning head counter-pitch NEVER shears cheek skin over eyes or mouth!
    head_idx = pnames.index('head')
    vx, vy, vz = V.T
    face_lock = np.clip((-vy - 0.02) / 0.14, 0.0, 1.0) * np.clip((vz - 0.40) / 0.10, 0.0, 1.0) * np.clip((0.86 - vz) / 0.08, 0.0, 1.0)
    face_lock = face_lock * face_lock * (3.0 - 2.0 * face_lock)
    W *= (1.0 - face_lock[:, None])
    W[:, head_idx] += face_lock
    if char == 'usagi':
        for sign, side in ((1, 'L'), (-1, 'R')):
            mask = (vz > .955) & (vx*sign > 0)
            t = np.clip((vz[mask] - .955)/.21, 0, 1)
            t = t*t*(3-2*t)
            W[mask] = 0
            W[mask, pnames.index('ear.'+side)] = 1-t
            W[mask, pnames.index('ear.'+side+'2')] = t
    W[W < 0.02] = 0.0
    W /= W.sum(1, keepdims=True)
    for j, pname in enumerate(pnames):
        vg = body.vertex_groups.new(name=pname)
        for i in np.nonzero(W[:, j])[0]:
            vg.add([int(i)], float(W[i, j]), 'REPLACE')
    body.modifiers.new('Rig', 'ARMATURE').object = rig

    # 6. Project crisp face & expression decals onto body surface
    me.calc_loop_triangles()
    bvh = BVHTree.FromPolygons([tuple(v) for v in V], [tuple(t.vertices) for t in me.loop_triangles])
    decals = pk.details(bvh,mats,rig,ad) if char=='pikachu' else mo.details(bvh,mats,rig,ad) if char=='momonga' else build_face_decals(char, bvh, mats, rig, ad)

    # 7. Export directly to CAT3 binary format (exact compatibility with src/Live.cs!)
    objs = [body] + decals + (outfit(rig, mats) if green else [])
    clips = pk.clips() if char=='pikachu' else mo.clips() if char=='momonga' else CA.make_clips(char)
    if green:
        clips['slash'] = (21, False, clips['tap_l'][2])

    def apply(cname,t_norm):
        fn=clips[cname][2]
        pose = fn(t_norm)
        if green:
            from green import animate
            animate(pose, cname, t_norm)
        CA.apply_pose(rig, char, pose, eye_bones, mouth_bones, has_ear2=has_ear2, tail_count=tail_count)

        if char=='pikachu': pk.follow(rig,cname,t_norm,pose)
        if char=='momonga': mo.follow(rig,cname,t_norm,pose)

    return export_model(name, rig, objs, clips, apply, MAT_ID, body)


def export_model(name, rig, objs, clips, apply, materials, body=None):
    """Write the same CAT3 stream from a rig and a normalized pose callback."""
    bones = [b.name for b in rig.data.bones if any(b.name in o.vertex_groups for o in objs)]
    assert len(bones) <= 32, f"{name} has {len(bones)} bones (> 32 shader limit!)"

    pos, att, idx, wgt, mat_arr, tri, base_v = [], [], [], [], [], [], 0
    for o in objs:
        m_o = o.data
        m_o.calc_loop_triangles()
        nv = len(m_o.vertices)
        p_arr = np.empty(nv * 3, 'f4')
        m_o.vertices.foreach_get('co', p_arr)
        pos.append(p_arr.reshape(-1, 3))
        a_arr = np.full((nv, 5), -0.05, 'f4')
        if o is body:
            for i_f, kf in enumerate(FUR_ATTRS):
                va = np.empty(nv, 'f4')
                m_o.attributes[kf].data.foreach_get('value', va)
                a_arr[:, i_f] = va
        if name=='pikachu' and m_o.materials[0].name=='Paw':
            normals=np.empty(nv*3,'f4')
            m_o.vertices.foreach_get('normal',normals)
            a_arr[:,:3]=normals.reshape(nv,3)
        att.append(a_arr)
        gi = [bones.index(g.name) if g.name in bones else 0 for g in o.vertex_groups]
        I = np.zeros((nv, 4), 'u1')
        W_o = np.zeros((nv, 4), 'f4')
        for v in m_o.vertices:
            for j, grp in enumerate(sorted(v.groups, key=lambda g: -g.weight)[:4]):
                I[v.index, j] = gi[grp.group]
                W_o[v.index, j] = grp.weight
        w_sum = np.maximum(W_o.sum(1, keepdims=True), 1e-6)
        idx.append(I)
        wgt.append(W_o / w_sum)
        mat_arr.append(np.full((nv, 1), materials[m_o.materials[0].name.split('.')[0]], 'f4'))
        t_arr = np.empty(len(m_o.loop_triangles) * 3, 'i4')
        m_o.loop_triangles.foreach_get('vertices', t_arr)
        tri.append(t_arr + base_v)
        base_v += nv

    out = [b'CAT3', struct.pack('<III', len(bones), base_v, sum(map(len, tri)))]
    for bn in bones:
        inv_m = np.array(rig.data.bones[bn].matrix_local.inverted(), 'f4')[:3]
        out.append(struct.pack('<B', len(bn)) + bn.encode() + inv_m.tobytes())
    f_blob = np.hstack([np.vstack(pos), np.vstack(att), np.vstack(mat_arr), np.vstack(wgt)]).astype('<f4')
    out += [f_blob.tobytes(), np.vstack(idx).tobytes(), np.concatenate(tri).astype('<i4').tobytes()]

    # Hide meshes during animation sampling for maximum speed
    for o in objs:
        o.hide_viewport = True

    out.append(struct.pack('<I', len(clips)))
    bad = 0
    for cname, (frames, loop, fn) in clips.items():
        fps = 30 if cname == 'slash' else CA.FPS.get(cname,24)
        sec = frames / fps
        nsamp = max(8, round(sec * RATE))
        d = np.empty((nsamp, len(bones), 10), '<f4')
        for i in range(nsamp):
            t_norm = i / nsamp if loop else i / (nsamp - 1)
            apply(cname,t_norm)
            bpy.context.view_layer.update()
            for j, bn in enumerate(bones):
                p_b, q_b, s_b = rig.pose.bones[bn].matrix.decompose()
                d[i, j] = (p_b.x, p_b.y, p_b.z, q_b.x, q_b.y, q_b.z, q_b.w, s_b.x, s_b.y, s_b.z)
        bad += int((~np.isfinite(d)).sum())
        out.append(struct.pack('<B', len(cname)) + cname.encode() + struct.pack('<IBfHB', nsamp, loop, sec, frames, fps) + d.tobytes())

    for o in objs:
        o.hide_viewport = False
    apply('idle',0.0)
    bpy.context.view_layer.update()

    raw = b''.join(out)
    comp = zlib.compressobj(9, zlib.DEFLATED, -15)
    z = comp.compress(raw) + comp.flush()
    bin_path = os.path.join(ROOT, 'assets', f'{name}3d.bin')
    with open(bin_path, 'wb') as fp:
        fp.write(z)

    if name=='pikachu':
        import pikachu
        pikachu.bake(rig,apply,clips)
    if name=='momonga':
        import momonga
        momonga.bake(rig,apply,clips)

    # Scrub any file-browser personal paths before saving .blend!
    for scr in bpy.data.screens:
        for area in scr.areas:
            for sp in area.spaces:
                if sp.type == 'FILE_BROWSER' and sp.params:
                    sp.params.directory = b'/' * 900
                    sp.params.directory = b'//'
    blend_path = os.path.join(HERE, f'{name}.blend')
    bpy.ops.wm.save_as_mainfile(filepath=blend_path, compress=True)
    summary = f"EXPORT {name}: {len(bones)} bones, {base_v} verts, {len(raw)>>10} KB raw, {len(z)>>10} KB packed, bad={bad}"
    print(summary)
    return summary

def build_all():
    return [build_and_export(c) for c in ('chiikawa', 'hachiware', 'usagi')]

if __name__ == '__main__':
    if '--pikachu' in sys.argv:
        build_and_export('pikachu')
    elif '--momonga' in sys.argv:
        build_and_export('momonga')
    elif '--green' in sys.argv:
        build_and_export('usagi', True)
    elif '--usagi' in sys.argv:
        build_and_export('usagi')
        build_and_export('usagi', True)
    else:
        build_all()
        build_and_export('usagi', True)
