"""Blender 5.3: original mesh adapted from the owner's Shin-chan image board."""
import sys
from pathlib import Path
from math import sin, cos, tau, sqrt
import bpy
from mathutils import Vector, Matrix
sys.path.insert(0,str(Path(__file__).parent))
import build_chiikawa as cat3
from chiikawa_anims import FRAMES, rot
from shin_motion import pose

cat3.clear_scene()
palette={'skin':(0,'f5b88a'),'black':(33,'1d1820'),'red':(34,'da1f2d'),
         'yellow':(35,'ffd757'),'lip':(36,'781f26'),'rose':(37,'ffa07c'),
         'white':(5,'ffffff'),'shoe':(28,'ffbe38'),'tongue':(8,'faacbf')}
mats={}
for name,(_,rgb) in palette.items():
    mat=bpy.data.materials.new(name)
    mat.diffuse_color=(*[x/255 for x in bytes.fromhex(rgb)],1)
    mats[name]=mat

ad=bpy.data.armatures.new('Shinnosuke')
rig=bpy.data.objects.new('Shin',ad)
bpy.context.collection.objects.link(rig)
bpy.context.view_layer.objects.active=rig
bpy.ops.object.mode_set(mode='EDIT')
def bone(name,point,parent=None):
    b=ad.edit_bones.new(name)
    b.head=point
    b.tail=Vector(point)+Vector((0,0,.09))
    if parent: b.parent=ad.edit_bones[parent]
bone('root',(0,0,.34))
bone('danceShorts',(0,.02,.38),'root')
bone('chest',(0,0,.38),'root')
bone('hem',(0,0,.35),'chest')
bone('neck',(0,0,.632),'chest')
bone('head',(0,-.008,.727),'neck')
bone('headRest',(0,-.26,.9),'head')
for part,z in [('eyesSleep',.97),('eyesDetail',.99),('mouthSleep',.766),('eyes',.946),('eyesSmile',.946),('eyesX',.978),('mouthO',.788)]:
    bone(part,(0,-.30,z),'head')
sides=[(-1,'R'),(1,'L')]
for s,k in sides:
    bone('headBrow'+k,(s*.118,-.16,1.113),'head')
    bone('arm'+k,(s*.166,0,.597),'chest')
    bone('elbow'+k,(s*.185,0,.443),'arm'+k)
    bone('hand'+k,(s*.19,0,.324),'elbow'+k)
    bone('peace'+k,(s*.19,0,.295),'hand'+k)
    bone('palm'+k,(s*.19,0,.294),'hand'+k)
    bone('leg'+k,(s*.103,0,.338),'root')
    bone('knee'+k,(s*.103,0,.186),'leg'+k)
    bone('foot'+k,(s*.103,0,.067),'knee'+k)
bpy.ops.object.mode_set(mode='OBJECT')
objs=[]
def grid(b,mat,rows,wrap=True):
    n=len(rows[0])
    faces=[]
    for j in range(len(rows)-1):
        for i in range(n if wrap else n-1):
            a=j*n+i
            d=j*n+(i+1)%n
            faces.append((a,d,d+n,a+n))
    me=bpy.data.meshes.new(b)
    me.from_pydata(sum(rows,[]),[],faces)
    me.materials.append(mats[mat])
    obj=bpy.data.objects.new(b+'_'+mat,me)
    bpy.context.collection.objects.link(obj)
    obj.vertex_groups.new(name=b).add(list(range(len(me.vertices))),1,'REPLACE')
    obj.modifiers.new('Rig','ARMATURE').object=rig
    objs.append(obj)

def loft(b,mat,sections,n=24):
    grid(b,mat,[[(x+w*sin(tau*i/n),y-d*cos(tau*i/n),z) for i in range(n)] for x,y,z,w,d in sections])
def oval(b,mat,x,y,z,w,d,h,lean=0):
    loft(b,mat,[(x+lean*sin(a),y,z+h*sin(a),w*cos(a),d*cos(a)) for a in [(i-6)*tau/24 for i in range(13)]])
def limb(b,mat,a,end,r,r2):
    a,end=Vector(a),Vector(end)
    axis=(end-a).normalized()
    u=axis.cross(Vector((0,1,0))).normalized()
    v=axis.cross(u)
    grid(b,mat,[[tuple(c+rad*(cos(i*tau/12)*u+sin(i*tau/12)*v)) for i in range(12)] for c,rad in [(a,r),(end,r2)]])
    for c,rad in [(a,r),(end,r2)]: oval(b,mat,*c,rad,rad,rad)

# Broad lower cheeks taper to a smaller forehead. Facial marks follow the dome.
profile=[(.631,0,0,-.04),(.64,.16,.19,-.045),(.665,.267,.305,-.035),
 (.711,.335,.377,-.023),(.777,.372,.407,-.016),(.83,.374,.404,-.01),
 (.86,.36,.381,.008),(.886,.342,.342,.039),(.901,.336,.319,.059),
 (.98,.329,.313,.066),(1.04,.318,.301,.068),(1.099,.288,.273,.068),
 (1.15,.235,.222,.068),(1.186,.168,.16,.068),(1.205,.087,.087,.068),(1.211,0,0,.068)]
# Author the occipital arc separately so the projecting cheek does not
# mirror into the nape. Keep the front and the side widths unchanged.
rear=[-.04,.122,.209,.268,.316,.341,.35,.355,.357,.354,.34,.311,.267,.22,.153,.068]
profile=[(z,w,(back-y+d)/2,(back+y-d)/2) for (z,w,d,y),back in zip(profile,rear)]
def section(z):
    for a,b in zip(profile,profile[1:]):
        if z<=b[0]:
            t=max(0,(z-a[0])/(b[0]-a[0]))
            return [x+(y-x)*t for x,y in zip(a[1:],b[1:])]
    return (0,0,.068)
loft('head','skin',[(0,y,z,w,d) for z,w,d,y in profile],64)
# Relax the cheek-to-forehead ledge when the face turns upward.
# Weights die off around the temple, leaving hair, jaw and ears fixed.
face=objs[-1]
relax=face.vertex_groups.new(name='headRest')
for v in face.data.vertices:
    x,y,z=v.co
    amount={.86:.20,.886:.68,.901:1,.98:.68,1.04:.38,1.099:.12}.get(round(z,3),0)
    weight=amount*max(0,min(1,(-y-.028)/.15))
    if weight:
        relax.add([v.index],weight,'REPLACE')
        face.vertex_groups['head'].add([v.index],1-weight,'REPLACE')
def front(x,z,depth):
    w,d,y=section(z)
    return (x,y-d*sqrt(max(0,1-(x/w)**2))-depth,z)
def disc(b,mat,x,z,rx,rz,depth):
    grid(b,mat,[[front(x+rx*j/6*sin(tau*i/32),z+rz*j/6*cos(tau*i/32),depth) for i in range(32)] for j in range(7)])
def stroke(b,mat,points,r,depth):
    rows=[]
    for i,(x,z) in enumerate(points):
        a=points[max(0,i-1)]
        d=points[min(len(points)-1,i+1)]
        vx,vz=Vector((d[0]-a[0],d[1]-a[1])).normalized()
        rows.append([front(x+f*r*vz,z-f*r*vx,depth) for f in (-1,0,1)])
    grid(b,mat,rows,False)
    for x,z in [points[0],points[-1]]: disc(b,mat,x,z,r,r,depth)
hair=[]
for j in range(49):
    ring=[]
    for i in range(80):
        a=tau*i/80
        # Part the hair just behind the ear and blend into the sideburn.
        start=.683+.497/(1+pow(2.71828,-10*(cos(a)-.455)))
        start+=.135*pow(2.71828,-((cos(a)-.276)/.183)**2)
        z=start+(1.211-start)*j/48
        w,d,y=section(z)
        ring.append((1.028*w*sin(a),y-1.028*d*cos(a),z+.005))
    hair.append(ring)
# Turn the free hairline back into the skull, including the crown.
hair.insert(0,[(x*.95,y*.95,z-.014) for x,y,z in hair[0]])
grid('head','black',hair)
for s,k in sides:
    # The forward edge of the ear grows out of the cheek. Only its rear
    # edge crosses the hair so there is no closed outline around the lobe.
    # Ear study B, scaled about the temple on both sides.
    def ear_section(z,x,y,w,d):
        r=.75
        return s*(.366+r*(x-.366)), -.112+r*(y+.112), .8745+r*(z-.8745), r*w, r*d
    loft('head','skin',[ear_section(*row) for row in [
        (.778,.327,-.146,0,0),(.797,.338,-.124,.043,.06),
        (.829,.348,-.13,.051,.07),(.866,.353,-.115,.057,.084),
        (.901,.359,-.099,.057,.085),(.936,.36,-.094,.047,.069),
        (.96,.359,-.093,.031,.044),(.971,.357,-.094,0,0)]],32)
    stroke('eyesSleep','black',[(s*(.124+.073*t),.972+.014*t*t+.003*t+.0025*sin(t*6)) for t in [i/12 for i in range(-12,13)]],.006,.013)
    for diagonal in (-1,1):
        stroke('eyesX','black',[(s*.118+.048*t,.978+diagonal*.044*t)
                                for t in [i/6 for i in range(-6,7)]],.013,.012)
    disc('eyes','black',s*.118,.978,.077,.064,.008)
    disc('eyes','white',s*.101,.984,.03,.026,.013)
    for j in (-1,0,1):
        x=s*.215+.022*j
        stroke('eyesDetail','rose',[(x-.006,.817),(x+.006,.856)],.005,.009)
    for b,z,w,h,r in [('eyesDetail',1.036,.082,.045,.005),('eyesSmile',.968,.055,.025,.009)]:
        stroke(b,'black',[(s*(.118+w*t),z+h*(1-t*t)) for t in [i/10 for i in range(-10,11)]],r,.009)
    stroke('headBrow'+k,'black',[(s*x,z) for x,z in [(.04,1.106),(.074,1.125),(.10,1.14),(.118,1.14),(.142,1.126),(.174,1.099)]],.023,.022)
disc('mouthSleep','black',-.055,.766,.035,.043,.009)
disc('mouthSleep','lip',-.055,.766,.027,.035,.013)
disc('mouthO','black',0,.788,.05,.068,.007)
disc('mouthO','lip',0,.788,.043,.06,.013)
oval('neck','skin',0,0,.664,.093,.091,.089)
loft('chest','red',[(0,0,z,w,d) for z,w,d in [(.349,0,0),(.349,.212,.158),(.365,.214,.162),(.401,.207,.156),(.451,.2,.151),(.502,.193,.145),(.574,.183,.139),(.624,.17,.126),(.659,.103,.102),(.662,0,0)]])
# A weighted hem rolls up over the lap as the thighs rotate forward.
shirt=objs[-1]
hem=shirt.vertex_groups.new(name='hem')
for v in shirt.data.vertices:
    x,y,z=v.co
    w=max(0,min(1,(.565-z)/.2))*max(.14,min(1,.69-3.2*y))
    hem.add([v.index],w,'REPLACE')
    shirt.vertex_groups['chest'].add([v.index],1-w,'REPLACE')
oval('root','yellow',0,0,.343,.195,.145,.091)
for s,k in sides:
    x=s*.103
    loft('leg'+k,'yellow',[(x,0,z,w,d) for z,w,d in [(.21,0,0),(.21,.101,.118),(.218,.104,.12),(.325,.095,.11),(.36,.072,.075),(.37,0,0)]])
    limb('leg'+k,'skin',(x,0,.273),(x,0,.186),.061,.05)
    limb('knee'+k,'skin',(x,0,.186),(x,0,.088),.049,.039)
    limb('knee'+k,'white',(x,0,.116),(x,0,.07),.049,.034)
    oval('foot'+k,'shoe',x,-.034,.048,.07,.115,.048)
    limb('arm'+k,'red',(s*.166,0,.597),(s*.185,0,.443),.069,.054)
    limb('elbow'+k,'red',(s*.185,0,.443),(s*.19,0,.329),.054,.048)
    oval('hand'+k,'skin',s*.19,0,.282,.052,.049,.059)
    oval('hand'+k,'skin',s*.225,-.027,.294,.026,.022,.029)
    for side in (-1,1):
        limb('peace'+k,'skin',(s*.19+side*.013,0,.255),(s*.19+side*.041,0,.176),.019,.016)

    for j in (-1,0,1):
        limb('palm'+k,'skin',(s*.19+j*.021,0,.268),(s*.19+j*.043,0,.193+.016*abs(j)),.016,.013)

# Broad, uninterrupted yellow fabric with two soft arcs along the waistband.
rows=[]
for j in range(65):
    a=(j/64-.5)*tau/2
    u=sin(a)
    radius=cos(a)**.84
    crown=.080*(1-u*u)**.5*(1-abs(u)**.8)**4
    rows.append([(.343*u,.035-.231*radius*cos(tau*i/40),
                  .462+.242*radius*sin(tau*i/40)-crown*max(0,sin(tau*i/40))**2)
                 for i in range(40)])
grid('danceShorts','yellow',rows)
# Topstitched centre seam, tapered into the waistband.
seam=[]
for j in range(26):
    a=tau*(.25+.155*j/25)
    half=.0055*(1-(j/26)**3)
    seam.append([(x,.035-.235*cos(a),.462+.246*sin(a)-.080*sin(a)**2+.003)
                 for x in (-half,half)])
grid('danceShorts','black',seam,False)

# Rigid patches are sufficient for the contact envelope of the tucked roll.
import numpy as np
support={}
for obj in objs:
    key=obj.vertex_groups[0].name
    if key.startswith(('eyes','mouth','danceShorts','peace','palm')): continue
    support.setdefault(key,[]).extend([tuple(v.co) for v in obj.data.vertices])
support={k:np.asarray(v) for k,v in support.items()}
def apply(clip,t):
    actions=pose(clip,t)
    for pb in rig.pose.bones:
        pitch,yaw,roll,offset,scale=actions.get(pb.name,(0,0,0,(0,0,0),1))
        basis=pb.bone.matrix_local.to_3x3()
        pb.location=basis.transposed() @ Vector(offset)
        rotation=rot(pitch,yaw,roll)
        if clip=='hipdance' and pb.name.startswith('foot'):
            rotation=rot(r=roll) @ rot(y=yaw)
        pb.rotation_quaternion=(basis.transposed() @ rotation @ basis).to_quaternion()
        pb.scale=(scale,)*3
    if clip in ('roll','tuck'):
        bpy.context.view_layer.update()
        lowest=10
        front,back=10,-10
        for key,points in support.items():
            mat=np.array(rig.pose.bones[key].matrix @ rig.data.bones[key].matrix_local.inverted())
            depth=points @ mat[1,:3]+mat[1,3]
            front=min(front,depth.min())
            back=max(back,depth.max())
            lowest=min(lowest,(points @ mat[2,:3]).min()+mat[2,3])
        root=rig.pose.bones['root']
        root.location+=root.bone.matrix_local.to_3x3().transposed() @ Vector((0,-.5*(front+back)*(1 if clip=='roll' else t*t*(3-2*t)),-lowest))
clips={n:(frames,loop,None) for n,(frames,loop) in FRAMES.items() if n!='dance'}
clips['roll']=(23,True,None)
clips['tuck']=(5,False,None)
for n,duration in [('wave',48),('victory',54),('hero',60),('groove',96),('hipdance',96)]:
    clips[n]=(duration,False,None)
cat3.export_model('shin',rig,objs,clips,apply,{k:v[0] for k,v in palette.items()})

