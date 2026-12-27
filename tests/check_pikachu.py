"""Check the exported Pikachu mesh, steps, prop and sleep pose."""
import io, struct, zlib
from collections import Counter
from pathlib import Path
import numpy as np

stream = io.BytesIO(zlib.decompress(Path('assets/pikachu3d.bin').read_bytes(), -15))

def unpack(fmt):
    return struct.unpack('<'+fmt, stream.read(struct.calcsize('<'+fmt)))

def string():
    return stream.read(unpack('B')[0]).decode()

def floats(n):
    return np.frombuffer(stream.read(n*4), '<f4')

def rotation(q):
    x,y,z,w=q
    m=np.array([[0,-z,y],[z,0,-x],[-y,x,0]])
    return np.eye(3)+2*w*m+2*m@m

assert stream.read(4)==b'CAT3'
nb,nv,ni=unpack('III')
bones={string():floats(12).reshape(3,4) for _ in range(nb)}
vertices=floats(nv*13).reshape(nv,13)
groups=np.frombuffer(stream.read(nv*4),'u1').reshape(nv,4)
triangles=np.frombuffer(stream.read(ni*4),'<u4').reshape(-1,3)
clips={}
for _ in range(unpack('I')[0]):
    key=string()
    n,loop,duration,frames,fps=unpack('IBfHB')
    data=floats(n*nb*10).reshape(n,nb,10)
    assert np.isfinite(data).all(),key
    clips[key]=data

def path(clip,key):
    idx=list(bones).index(key)
    pts=vertices[groups[:,0]==idx,:3]
    local=pts@bones[key][:,:3].T+bones[key][:,3]
    return np.array([(local*f[7:])@rotation(f[3:7]).T+f[:3] for f in clips[clip][:,idx]])

feet=np.array([path('pikadance','leg.'+side) for side in 'LR'])
soles=feet[:,:,:,2].min(axis=2)
print('Step height range',soles.min(),soles.max(),'support',soles.min(axis=0).max())

assert np.abs(soles.min(axis=0)).max()<.002
assert np.all((soles.max(axis=1)>.04)&(soles.max(axis=1)<.07))
assert abs(np.diff(soles,axis=1)).max()<.02
assert np.max(np.ptp(feet[:,:,:,1].mean(axis=2),axis=1))<.05
for name in ('pikadance','pokeball'):
    for key in ('hips','chest','spine','head'):
        assert np.allclose(clips[name][:,list(bones).index(key),7:],1,atol=1e-5)
body=vertices[:,8]==47
for i,bone in enumerate(bones):
    if bone.startswith(('leg.','arm.','elbow','toe','pad','curl')):
        assert not np.any((groups[body]==i)&(vertices[body,9:]>0))
print('Both dances retain torso volume and independent limbs')

# Weld the colour boundary virtually. Every edge must then have two incident faces.
tail=groups[:,0]==list(bones).index('tail1')
edges=Counter()
for tri in triangles[tail[triangles].all(axis=1)]:
    pts=[tuple(vertices[j,:3]) for j in tri]
    for j in range(3):
        edges[tuple(sorted((pts[j],pts[j-1])))]+=1
assert edges and set(edges.values())=={2}
brown,yellow=[set(map(tuple,vertices[tail&(vertices[:,8]==m),:3])) for m in (43,44)]
assert len(brown & yellow)==4
print('Tail is closed across the shared two-colour seam')

ball=path('pokeball','ball')[25:-25,:,2].mean(axis=1)
assert .04<np.ptp(ball)<.07
for name in ('sleep','lie_loop','sleep_in'):
    for key in ('curlL','curlR','padL','padR','mouth_sleep','eyes_shut'):
        assert np.allclose(clips[name][:,list(bones).index(key),7:],1,atol=1e-5)
print('Ball bounces and the resting poses keep all four paws and the sleepy face')

# The first 25 rings trace each limb, with the remaining five closing the tip.
# Compare centreline lengths instead of projected widths at one yaw.
for side in 'LR':
    for key in ('elbow'+side,'curl'+side,'pad'+side):
        rings=vertices[groups[:,0]==list(bones).index(key),:3].reshape(-1,16,3)
        length=np.linalg.norm(np.diff(rings[:25].mean(axis=1),axis=0),axis=1).sum()
        low,high=(.22,.26) if key.startswith('elbow') else (.15,.19)
        assert low<length<high,(key,length)
        print(key,'centreline length',round(float(length),4))

# Wiggle keeps a fixed face, including white highlights, while the hips move.
wiggle=clips['stalk']
for key in ('chest','neck','head','eyes_def','eyes_shut','mouth_def','mouth_o','mouth_sleep'):
    samples=wiggle[:,list(bones).index(key)]
    assert np.allclose(samples,samples[0],atol=1e-6),key
assert np.allclose(wiggle[:,list(bones).index('eyes_def'),7:],1,atol=1e-6)
assert np.ptp(wiggle[:,list(bones).index('hips'),0])>.08
print('Wiggle has a rigid face, open eyes and active hips')
