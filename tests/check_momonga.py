"""Validate the exported Momonga rig using NumPy, from project root."""
import io, struct, zlib
from pathlib import Path
import numpy as np

stream = io.BytesIO(zlib.decompress(Path('assets/momonga3d.bin').read_bytes(), -15))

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


assert 'shout' not in clips
def active(clip,bone):
    return clips[clip][:,list(bones).index(bone),7]>.5
assert active('run','mouth_def').all()
assert active('startle','mouth_yell').any() and active('startle','eyes_def').all()
assert 'mouth_ee' not in bones and active('iyada','eyes_def').all()
assert not active('iyada','mouth_yell').any()
assert active('iyada','mouth_def').all()
eyes=list(bones).index('eyes_def')
assert ((groups[:,0]==eyes)&(vertices[:,8]==5)).any()
for joint in ('head','eyes_def','mouth_def'):
    track=clips['iyada'][:,list(bones).index(joint),3:7]
    assert np.min(abs(track@track[0]))>.99999,joint
assert active('cry','eyes_teary').any() and active('cry','mouth_sob').any()
assert active('please','eyes_peace').any() and active('please','mouth_peace').any()
for side in 'LR':
    assert active('cry','fist'+side).any() and not active('cry','paw'+side).any()
    assert active('please','paw'+side).any()
    assert not active('idle','paw'+side).any()
assert nb<=32 and all('tail'+str(i) in bones for i in range(1,7))
assert np.allclose(vertices[:,9:].sum(axis=1),1,atol=.0001)
tail=vertices[:,8]==38
ids=groups[tail]
pts=np.c_[vertices[tail,:3],np.ones(tail.sum())]
weights=vertices[tail,9:]
for name,data in clips.items():
    paths=np.zeros((len(data),len(pts),3))
    for i in range(1,7):
        b='tail'+str(i)
        j=list(bones).index(b)
        w=np.sum(weights*(ids==j),axis=1)
        mask=w>0
        local=pts[mask]@bones[b].T
        mats=np.array([rotation(p[3:7])*p[7:] for p in data[:,j]])
        world=local@mats.transpose(0,2,1)+data[:,None,j,:3]
        paths[:,mask]+=world*w[mask,None]
    radius=np.linalg.norm(paths[:,:,:2],axis=2)
    top=.891*paths[:,:,2]+.454*radius
    bottom=.891*paths[:,:,2]-.454*radius
    if top.max()>1.56 or bottom.min()<-.72 or radius.max()>1.44 or name in ['walk','run','iyada','startle','please']:
        print(name,np.round([top.max(),bottom.min(),radius.max(),paths[:,:,2].min()],3))
    assert top.max()<1.56 and bottom.min()>-.72 and radius.max()<1.44,name
    if name in ('walk','run','iyada'):
        span=np.ptp(paths[:,-1,0])
        print('tip swing', round(span,3))
        assert span>(.21 if name=='run' else .04)
print(len(clips), 'clips')
