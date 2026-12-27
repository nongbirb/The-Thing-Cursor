"""Check the actual exported wrist, blade edge alignment and impact height.
Run from the project root with Python and NumPy after rebuilding Usagi Green.
"""
import numpy as np, struct, zlib, io
from pathlib import Path
f=io.BytesIO(zlib.decompress(Path('assets/usagiGreen3d.bin').read_bytes(),-15))
def read(fmt):
 return struct.unpack('<'+fmt,f.read(struct.calcsize('<'+fmt)))
def name():
 return f.read(read('B')[0]).decode()
def floats(n):
 return np.frombuffer(f.read(n*4),'<f4')
assert f.read(4)==b'CAT3'
nb,nv,ni=read('III')
bones={name():floats(12).reshape(3,4) for _ in range(nb)}
f.seek(nv*56+ni*4,1)
for _ in range(read('I')[0]):
 clip=name()
 n,loop,sec,frames,fps=read('IBfHB')
 pose=floats(n*nb*10).reshape(n,nb,10)
 if clip=='slash':break
assert clip=='slash' and not loop
def rotation(q):
 x,y,z,w=q
 m=np.array([[0,-z,y],[z,0,-x],[-y,x,0]])
 return np.eye(3)+2*w*m+2*m@m
inv=bones['wrist']
P=pose[:,list(bones).index('wrist')]
M=np.array([rotation(p[3:7])@np.diag(p[7:]) for p in P])
a,b=np.deg2rad([8.6,29])
axis=np.array([np.sin(a),0,np.cos(a)])
edge=np.array([-np.cos(a)*np.cos(b),-np.sin(b),np.sin(a)*np.cos(b)])
tip=M@(inv@np.r_[np.array([.443,-.16,.338])+axis*.771,1])+P[:,:3]
e=M@inv[:,:3]@edge
v=np.gradient(tip,axis=0)
speed=np.linalg.norm(v,axis=1)
angle=np.rad2deg(np.arccos(np.clip((v*e).sum(1)/speed,-1,1)))

# Do not measure the rebound, when the opposite edge leads by design.
fast=np.flatnonzero((speed>speed.max()*.8) & (np.arange(n)<n*.55))
contact=np.argmin(tip[:,2])
print('Fast cut samples:',fast,'edge error (degrees):',angle[fast].round(2))
print('Lowest tip height:',tip[contact,2],'at sample',contact)
assert len(fast)>=3 and angle[fast].max()<12
assert 0 <= tip[contact,2] < .035
assert speed[contact]<.15*speed.max()
assert tip[fast[0],2]-tip[contact,2]>.9
