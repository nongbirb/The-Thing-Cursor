"""Validate feet on the exported Shin rig using NumPy, from project root."""
import io, struct, zlib
from pathlib import Path
import numpy as np

stream = io.BytesIO(zlib.decompress(Path('assets/shin3d.bin').read_bytes(), -15))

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
stream.seek(ni*4,1)
clips={}
for _ in range(unpack('I')[0]):
    key=string()
    n,loop,duration,frames,fps=unpack('IBfHB')
    data=floats(n*nb*10).reshape(n,nb,10)
    assert np.isfinite(data).all(),key
    clips[key]=data

for clip in ('walk','run','hipdance'):
    feet=[]
    for key in ('footR','footL'):
        idx=list(bones).index(key)
        points=vertices[groups[:,0]==idx,:3]
        local=points@bones[key][:,:3].T+bones[key][:,3]
        path=[]
        for pose in clips[clip][:,idx]:
            world=(local*pose[7:])@rotation(pose[3:7]).T+pose[:3]
            path.append(world[:,2].min())
        feet.append(path)
    if clip=='hipdance':
        print('dance sole height range',np.min(feet),np.max(feet))
        assert np.max(np.abs(feet))<.009
        continue
    # Right leg recovers in the first half of the cycle, left in the second.
    # An early toe strike can leave the minimum clearance looking correct.
    phase=np.arange(len(feet[0]))/len(feet[0])
    diff=np.array(feet[0])-feet[1]
    for side in (1,-1):
        swing=side*np.sin(2*np.pi*phase)>.5
        assert np.all(side*diff[swing]>.009), (clip,side,diff)
    low=np.min(feet,axis=0)
    print(clip,len(low),'samples, lowest and highest sole clearance',round(low.min(),4),round(low.max(),4))
    assert low.min()>-.012
    assert (low.max()<.012 if clip=='walk' else .045<low.max()<.09)
    assert all(min(f)<.006 and max(f)>.015 for f in feet)
print(len(clips),'clips;',nb,'deforming bones')


# The relaxed eyelids and small open mouth replace all daytime features.
assert nb <= 32
for clip, frame in [('lie',slice(None)), ('lie_loop',slice(None)), ('sleep',slice(None)), ('sleep_in',slice(None)), ('wake',0)]:
    for name in ('eyesSleep','mouthSleep','eyes','eyesSmile','eyesDetail','eyesX','mouthO'):
        scale=clips[clip][frame,list(bones).index(name),7:]
        assert np.all(scale>.99 if name.endswith('Sleep') else scale<.001), (clip,name)

# Evaluate the hem in chest space, excluding the body's bob and tilt.
def hem_height(clip):
    chest=clips[clip][:,list(bones).index('chest')]
    hem=clips[clip][:,list(bones).index('hem')]
    up=bones['chest'][:3,2]  # Rest-world +Z in local bone coordinates
    return np.array([up@rotation(c[3:7]).T@(h[:3]-c[:3]) for h,c in zip(hem,chest)])

rise=hem_height('sit_loop')-hem_height('idle')[0]
assert np.all((rise>.08)&(rise<.10)),rise
assert np.all(np.diff(hem_height('sit'))>=-1e-5)
assert np.all(np.diff(hem_height('lie'))<=1e-5)
assert np.allclose(vertices[:,9:13].sum(axis=1),1,atol=1e-5)
print('sleep expressions, seated hem and skin weights passed')

for name,frames in clips.items():
    opened=frames[:,list(bones).index('mouthO'),7]
    sleeping=frames[:,list(bones).index('mouthSleep'),7]
    # CAT3 stores world scales. The tucked head carries the whole face with it.
    parent=frames[:,list(bones).index('head'),7]
    if name=='hipdance':
        assert parent.min()>.40 and np.allclose(opened,parent,atol=.001)
    else:
        assert np.allclose(parent,1,atol=.001)
    assert np.allclose((opened+sleeping)/parent,1.0001,atol=.001),name
    cross=frames[:,list(bones).index('eyesX'),7]
    assert np.all(cross>.99 if name=='dizzy' else cross<.001),name
assert 'mouth' not in bones
print('open mouth and dizzy eyes passed')
# Verify the two V3 ear lofts against the selected 75% study, including their anchors.
ear_start=np.array([.366+.75*(.327-.366),-.112+.75*(-.146+.112),.8745+.75*(.778-.8745)])
for side in (-1,1):
    hits=np.where(np.all(np.isclose(vertices[:,:3],ear_start*[side,1,1],atol=1e-6),axis=1))[0]
    assert len(hits)==32
    ear=vertices[hits[0]:hits[0]+256,:3]
    assert np.isclose(np.ptp(ear[:,2]),.75*(.971-.778))
    assert np.isclose(np.max(side*ear[:,0]),.366+.75*(.416-.366))
print('ear study B passed on both sides')

# The transition must match even when the roll runs backwards.
entry, seam = clips['tuck'][-1], clips['roll'][0]
assert np.allclose(entry[:, :3], seam[:, :3], atol=1e-5)
assert np.allclose(entry[:, 7:], seam[:, 7:], atol=1e-5)
assert np.allclose(abs((entry[:, 3:7]*seam[:, 3:7]).sum(axis=1)), 1, atol=1e-5)
print('Shin tuck and roll seam match')
