"""Pikachu • one-piece silhouette, forked tail, bent paws and bouncing ball."""
import bpy
from math import sin,cos,tau,pi,sqrt
from mathutils import Vector
import chiikawa_anims as ca

def details(bvh,mats,rig,ad):
    from build_chiikawa import DecalBuilder,quad_sample as q
    for key,value in dict(Fur='ffea49',Paw='ffea49',Lemon='ffea49',Coal='171216',Cocoa='7d4221',
                          Berry='dc163b',White='ffffff',Drop='82dbe7').items():
        mats[key].diffuse_color=(*[(v/255)**2.2 for v in bytes.fromhex(value)],1)
    groups={}
    def D(b='head',m='Coal'):
        if (b,m) not in groups: groups[b,m]=DecalBuilder(bvh,b+'_'+m,m,b)
        return groups[b,m]
    for s in (-1,1):
        x=s*.121
        D('eyes_def').oval(x,.664,.035,.035,.010,32)
        D('eyes_def','White').oval(x-.005,.674,.009,.009,.017,18)
        D('eyes_shut').stroke(q((x-.022,.661),(x,.653),(x+.022,.661)),.008,.012)
        D('head','Berry').oval(s*.226,.581,.056,.055,.011,36)
        for m in ('mouth_def','mouth_sleep'):
            D(m).stroke(q((0,.561),(s*.047,.533),(s*.061,.565)),.009,.014)
    D().oval(0,.600,.014,.011,.012)
    D('mouth_o').oval(0,.537,.032,.038,.013)
    D('mouth_sleep').stroke([(.046,.553),(.044,.477)],.016,.017)
    D('mouth_sleep','Drop').stroke([(.046,.55),(.044,.477)],.008,.024)
    objs=[d.build(mats,rig,ad) for d in groups.values()]
    def part(b,mat,v,f):
        me=bpy.data.meshes.new(b+'_'+mat)
        me.from_pydata(v,[],f)
        me.materials.append(mats[mat])
        obj=bpy.data.objects.new(me.name,me)
        bpy.context.collection.objects.link(obj)
        obj.vertex_groups.new(name=b).add(range(len(v)),1,'REPLACE')
        obj.modifiers.new('Rig','ARMATURE').object=rig
        objs.append(obj)
    def bolt(mat,pts,seam):
        n=len(pts)
        v=[(x,y+.17*z,z) for y in (.254,.315) for x,z in pts]
        f=[tuple(range(n)),tuple(reversed(range(n,2*n)))]
        f.extend((j,i,i+n,j+n) for i in range(n) for j in [(i+1)%n] if i!=seam)
        part('tail1',mat,v,f)
    # One shared cross section. No coincident caps or overlapping colour faces.
    lo,hi=(.24,.226),(.214,.295)
    bolt('Cocoa',[(-.025,.18),(.195,.16),(.18,.22),lo,hi,(.092,.28),(.1,.224),(-.025,.237)],3)
    bolt('Lemon',[lo,(.398,.25),(.341,.341),(.512,.382),(.444,.469),(.619,.523),(.592,.745),(.319,.626),(.398,.439),(.243,.403),(.298,.313),hi],11)
    def rings(b,mat,rows,N):
        v=[p for row in rows for p in row]
        f=[(i*N+j,i*N+(j+1)%N,(i+1)*N+(j+1)%N,(i+1)*N+j)
           for i in range(len(rows)-1) for j in range(N)]
        part(b,mat,v,f)
    for mat,a,b in [('White',-1.57,-.115),('Coal',-.115,.115),('Berry',.115,1.57)]:
        rings('ball',mat,[[(.099*cos(h)*cos(t),.099*cos(h)*sin(t),.5+.099*sin(h))
             for t in (j*tau/36 for j in range(36))] for h in (a+(b-a)*i/10 for i in range(11))],36)
    for mat,r,y in [('Coal',.035,-.100),('White',.017,-.102)]:
        rings('ball',mat,[[(u*cos(j*tau/28),y,.5+u*sin(j*tau/28)) for j in range(28)] for u in (0,r)],28)
    def tube(name,path,r=.031):
        # Transport the ring frame through the wrist, then close with a round tip.
        pts=[Vector(path(i/24)) for i in range(25)]
        rows=[]
        a=Vector((0,0,1))
        for i,p in enumerate(pts):
            d=(pts[min(i+1,24)]-pts[max(0,i-1)]).normalized()
            a=(a-d*a.dot(d)).normalized()
            b=d.cross(a)
            rows.append([p+r*(cos(t)*a+sin(t)*b) for t in (j*tau/16 for j in range(16))])
        for i in range(1,6):
            h=pi*i/10
            rows.append([p+r*sin(h)*d+cos(h)*(v-p) for v in rows[24]])
        rings(name,'Paw' if name.startswith(('curl','pad')) else 'Lemon',rows,16)
    for s,k in ((1,'L'),(-1,'R')):
        tube('leg.'+k,lambda u:(s*(.125+.087*u),-.076*u,.164-.133*u))
        tube('arm.'+k,lambda u:(s*(.268+.11*u+.036*sin(pi*u)),-.055-.097*u,.39-.081*u))
        tube('elbow'+k,lambda u:(s*(.291+.095*sin(2.85*u)),-.113-.155*u,.401-.031*u-.054*sin(2.66*u)))
        tube('toe'+k,lambda u:(s*(.16+.115*u),-.093-.215*u,.135-.046*sin(pi*u)))
        # Sleeping kitten paws: lift from inside the torso and fold the tips inwards.
        for key,x,y,z in [('curl',.261,-.179,.292),('pad',.168,-.154,.126)]:
            tube(key+k,lambda u:(s*(x+.025*sin(pi*u)-.020*u*u),
                 y-.106*sin(1.90*u),z+.042*sin(pi*u)-.019*u),.024)
    return objs


def ease(t):
    t=max(0,min(1,t))
    return t*t*(3-2*t)

def pose(n,t,base):
    p=base(t)
    w=t*tau
    p['eye']='shut' if p.get('eye')=='shut' else 'def'
    p['mouth']='o' if n in ('startle','yawn','meow') and .2<t<.77 else 'def'
    p['head']=p.get('head',0)-11
    if n=='stalk':
        # Keep the face in its rigid rest shape. Squashing the skull clips the eye decals.
        p=dict(bz=-.045,bp=14,neck=-5,head=-21,eye='def',mouth='def',open=1,
               armLp=-28,armRp=-28,armLr=20,armRr=-20,earp=12,
               legLp=-16,legRp=-16,hipy=11*sin(w),ts=24*sin(w-.65))
    if n=='belly': p['rz']=p.get('rz',0)+.13*ease(abs(p.get('roll',0))/105)
    if n in ('sit','sit_loop','lie','lie_loop','sleep_in','sleep','wake'):
        sit=ease(t) if n=='sit' else 1
        nap={'lie':ease(t),'lie_loop':1,'sleep_in':1,'sleep':1,'wake':1-ease(t)}.get(n,0)
        if n=='wake':sit=nap
        breath=.006*sin(w) if n in ('sit_loop','sleep') else 0
        p=dict(head=-12+34*nap,bz=-.052*sit+breath,spin=-74*nap,rpz=.415,
               rz=-.06*nap,earp=20*nap,roll=7*nap,sitting=sit,armLr=19*sit,armRr=-19*sit,
               eye='shut' if nap>.33 else 'def',mouth='sleep' if nap>.33 else 'def',nap=nap)
    if n in ('pikadance','pokeball'):
        e=ease(t/.09)*ease((1-t)/.09)
        p=dict(head=-12,elbow=e)
        if n=='pikadance':
            # Weight travels over the planted foot. The other foot only lifts vertically.
            a=w*8
            sway=sin(a)*e
            tilt=4*sway
            bob=.012*e*(1-cos(2*a))+.036*e
            p.update(yaw=-13*e,br=tilt,hr=-4*e-2*sway,bx=.031*sway,bz=bob,
                     earLt=4*sin(2*a-.65)*e,earRt=4*sin(2*a-.65)*e,ts=7*sway)
            for sign,k in ((1,'L'),(-1,'R')):
                lift=.049*max(0,-sign*sin(a))**2*e
                p['leg'+k+'z']=lift-bob+sign*.20*sin(tilt*pi/180)
                p['leg'+k+'p']=-2*lift/.049
        else:
            u=(t*2)%1
            turn=ease((u-.11)/.23)+ease((u-.61)/.23)
            a=w*4
            sway=sin(a)*e
            p.update(yaw=180*turn,bx=.061*sway,br=-8*sway,hr=6*sin(a-.28)*e,
                     hipy=8*sway,bz=.022*e+.009*e*(1-cos(2*a)),ts=-10*sin(a-.37)*e,
                     ball=e,earLt=7*e+3*sway,earRt=7*e-3*sway)
            for sign,k in ((1,'L'),(-1,'R')):
                p['leg'+k+'z']=.033*max(0,-sign*sway)-p['bz']-.028*sign*sway
                p['leg'+k+'r']=14*sway
    return p

def clips():
    group=ca.make_clips('chiikawa')
    group.pop('dance',None)
    for n,count in [('pikadance',72),('pokeball',96)]:
        group[n]=(count,False,lambda t:{})
    return {n:(frames,loop,lambda t,n=n,b=base:pose(n,t,b)) for n,(frames,loop,base) in group.items()}

def follow(rig,n,t,p):
    bones=rig.pose.bones
    if n=='stalk':
        hips=bones['hips']
        hips.location=hips.bone.matrix_local.to_3x3().transposed() @ Vector((.045*sin(t*tau),0,0))
    ball=bones['ball']
    e=p.get('ball',0)
    u=(8*t)%1
    ball.scale=(max(.0001,e),)*3
    ball.location=ball.bone.matrix_local.to_3x3().transposed() @ Vector((0,0,ease(e*1.5)*(.547+.21*u*(1-u))))
    nap=p.get('nap',0)
    for sign,k in ((1,'L'),(-1,'R')):
        f=p.get('elbow',0)
        sit=p.get('sitting',0)
        for key,scale in [('elbow',f),('arm.',1-max(f,nap)),('toe',sit*(1-nap)),
                          ('leg.',1-sit),('curl',nap),('pad',nap)]:
            bones[key+k].scale=(max(.0001,scale),)*3
        def turn(key,pitch,yaw,roll):
            pb=bones[key+k]
            B=pb.bone.matrix_local.to_3x3()
            pb.rotation_quaternion=(B.transposed() @ ca.rot(pitch,yaw,roll) @ B).to_quaternion()
        turn('toe',-8,0,0)
        turn('elbow',-6+4*sin(t*tau*8-.5) if n=='pikadance' else 0,
             -sign*9 if n=='pikadance' else 0,0)
        for key in ('curl','pad'):
            turn(key,2*sin(t*tau)*nap if n=='sleep' else 0,0,0)
    tail=bones['tail1']
    M=tail.bone.matrix_local.to_3x3()
    curled=n in ('belly','dizzy')
    tail.scale=(1-.42*nap,)*3
    
    # Allow for the swept depth of the tail as it crosses the back.
    swing=0
    if n=='pokeball':
        swing=172*e*(1-ease((t-.19)/.11)+ease((t-.44)/.11)-ease((t-.69)/.11))
    tail.location=M.transposed() @ Vector((0,-.09*nap+.105*(1-cos(swing*pi/180))*.5,0))
    tail.rotation_quaternion=(M.transposed() @ ca.rot(-p.get('hips',0)-p.get('bp',0)+9*nap-13*sin(swing*pi/180),
        p.get('ts',0)*.45+swing,4*sin(t*tau)+155*nap-(.84*p.get('roll',0) if curled else 0)) @ M).to_quaternion()

def bake(rig,apply,clips):
    """Store editable actions in addition to the runtime's 50Hz samples."""
    # The runtime paints from rest coordinates. Give the editable Blender
    # viewport matching material regions without splitting the skinned mesh.
    for obj in bpy.context.scene.objects:
        if obj.type!='MESH' or not obj.data.materials or obj.data.materials[0].name!='Fur':
            continue
        mesh=obj.data
        mesh.materials.append(bpy.data.materials['Coal'])
        mesh.materials.append(bpy.data.materials['Cocoa'])
        for face in mesh.polygons:
            x,y,z=face.center
            if z+.48*abs(x)>1.092:
                face.material_index=1
            elif y>-.025 and min(abs(z-.045*y-h) for h in (.26,.346))<.029*ease((y+.025)/.245):
                face.material_index=2
    scene=bpy.context.scene
    scene.render.fps=24
    rig.animation_data_create()
    for name in ('idle','walk','run','sit_loop','sleep','pikadance','pokeball'):
        frames,loop,_=clips[name]
        action=bpy.data.actions.new('Pikachu • '+name)
        action.use_fake_user=True
        rig.animation_data.action=action
        for i in range(frames+1):
            apply(name,i/frames)
            for pb in rig.pose.bones:
                for key in ('location','rotation_quaternion','scale'):
                    pb.keyframe_insert(data_path=key,frame=i+1,group=pb.name)
    scene.frame_start=1
    scene.frame_end=frames
    scene.frame_set(1)
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=='VIEW_3D':
                sp=area.spaces.active
                sp.shading.color_type='MATERIAL'
                sp.overlay.show_overlays=False
                sp.region_3d.view_location=Vector((0,0,.57))
                sp.region_3d.view_distance=2.2
                sp.region_3d.view_rotation=ca.rot(74,0,0).to_quaternion()
                sp.region_3d.view_perspective='ORTHO'
