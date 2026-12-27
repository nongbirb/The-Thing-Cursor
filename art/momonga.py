"""Momonga, built from four supplied drawings on the Chiikawa rig."""
from math import sin,cos,tau,pi,sqrt
import bpy
from mathutils import Vector
import chiikawa_anims as ca

def center(t):
    return Vector((.19*t, .218+.34*sin(t*1.75), .192+.90*t))

def joint(i):
    return center(i/6)

def plume(mats,rig):
    # Continuous elliptical sections, with the widest point above mid-tail.
    def surface(t,a,extra=0):
        radius=max(0,sin(pi*t))**.49*(.76+.41*t)
        # Stagger the tips of adjacent locks so the silhouette stays soft at all yaws.
        ridge=sin(tau*(6.7*t+.23*sin(4*a+5*t))+.4*cos(3*a))
        r=radius*(1+.031*ridge+.015*sin(9*a-11*t)+.018*cos(6*a+9*t))
        return center(t)+Vector(((.306*r+extra)*cos(a),(.252*r+extra)*sin(a),0))
    def mesh(name,mat,verts,faces,ts):
        me=bpy.data.meshes.new(name)
        me.from_pydata(verts,[],faces)
        me.materials.append(mats[mat])
        me.shade_smooth()
        obj=bpy.data.objects.new(name,me)
        bpy.context.collection.objects.link(obj)
        groups=[obj.vertex_groups.new(name='tail'+str(i+1)) for i in range(6)]
        for i,t in enumerate(ts):
            u=max(0,min(5,6*t-.48))
            for j in {int(u),min(5,int(u)+1)}:
                groups[j].add([i],1-abs(j-u),'REPLACE')
        obj.modifiers.new('Rig','ARMATURE').object=rig
        return obj
    v=[];f=[];ts=[]
    for j in range(57):
        t=.5-.5*cos(pi*j/56)
        for i in range(56):
            v.append(surface(t,i*tau/56));ts.append(t)
            if j:
                a=j*56+i;b=j*56+(i+1)%56
                f.append((a-56,b-56,b,a))
    tail=mesh('Powder puff','Sky',v,f,ts)
    return [tail]

def details(bvh,mats,rig,ad):
    from build_chiikawa import DecalBuilder,quad_sample as q
    palette=dict(Fur='ffffff',Cloud='cfeaf8',Sky='b4ddfa',Plum='392127',
                 Ink='382219',Blush='ffb6c3',White='ffffff',Tongue='ff9eae')
    for name,hexcode in palette.items():
        mats[name].diffuse_color=(*[v/255 for v in bytes.fromhex(hexcode)],1)
    groups={}
    def D(b='head',m='Plum'):
        if (b,m) not in groups: groups[b,m]=DecalBuilder(bvh,b+'_'+m,m,b)
        return groups[b,m]
    for s,k in [(1,'L'),(-1,'R')]:
        ear='ear.'+k
        D(ear,'Cloud').oval(s*.249,.977,.055,.071,.012,32,s*23)
        D(ear).stroke(q((s*.209,1.043),(s*.244,.981),(s*.207,.936)),.007,.018)
        D(ear).stroke(q((s*.222,.958),(s*.26,.974),(s*.267,.948)),.006,.019)
        x=.141*s
        D('eyes_def').oval(x,.656,.073,.055,.009,36,-s*14)
        D('eyes_def','White').oval(x,.672,.047,.019,.017,24,-s*14)
        D('eyes_def','White').oval(x,.634,.041,.006,.016,24,-s*14)
        # Wide double highlights, with a level lower edge.
        D('eyes_peace').poly([(x+.086*cos(a*tau/48),max(.600,.647+.073*sin(a*tau/48))) for a in range(48)],.013)
        D('eyes_peace','White').oval(x,.678,.056,.022,.021,36,s*5)
        D('eyes_peace','White').poly(q((x-.061,.610),(x-.068,.645),(x,.636))+q((x,.636),(x+.061,.639),(x+.060,.610)),.021)
        for m in ('eyes_def','eyes_shut','eyes_peace'):
            D(m).stroke([(s*.062,.696),(s*.076,.708)],.005,.013)
        # A wobbly rim, a pool along the lower lid and a pair of hanging drops.
        D('eyes_teary').stroke(q((s*.068,.768),(s*.080,.746),(s*.111,.744)),.004,.015)
        for mat,rx,rz,lift in [('Plum',.079,.061,.013),('White',.066,.048,.021)]:
            D('eyes_teary',mat).poly([(x+rx*cos(a*tau/48),.653+rz*sin(a*tau/48)+.004*sin(a*tau*7/48)-s*.012*cos(a*tau/48)) for a in range(48)],lift)
        D('eyes_teary').stroke([(x+u*.006,.635+.005*sin(u*.72)-s*.001*u) for u in range(-10,11)],.007,.028)
        D('eyes_teary','Cloud').oval(x,.617,.042,.010,.031,24,-s*9)
        for mat,rx,rz,lift in [('Plum',.022,.035,.018),('Cloud',.015,.026,.027)]:
            D('eyes_teary',mat).oval(s*.139,.565,rx,rz,lift)
        D('eyes_shut').stroke(q((x-.05,.653),(x,.626),(x+.05,.657)),.006,.011)
        D('head','Blush').oval(s*.222,.579,.074,.044,.011,32,-s*19)
        for j in (-1,0,1):
            xx=.222*s+j*.024
            D().stroke([(xx-.007,.564),(xx+.007,.589)],.005,.019)
        for j in range(3):
            xx=s*(.486-j*.02)
            z=.627-.069*j
            D().stroke(q((xx,z),(xx-s*.024,z+.022),(xx-s*.057,z+.012)),.006,.009)
        for m in ('mouth_def','mouth_yell','mouth_peace','mouth_sob'):
            D(m).stroke(q((s*.043,.584),(s*.043,.544),(0,.574)),.007,.014)
    D('head','Cloud').oval(0,.644,.056,.056,.011,36)
    D('mouth_def').stroke(q((-.015,.537),(0,.529),(.015,.537)),.004,.012)
    D('mouth_yell').oval(0,.508,.036,.061,.012,32)
    D('mouth_yell','White').oval(0,.545,.020,.009,.022)
    D('mouth_yell').stroke(q((-.022,.426),(0,.412),(.022,.426)),.005,.012)
    D('mouth_yell','Tongue').oval(0,.490,.023,.023,.021)
    D('mouth_yell').stroke([(0,.511),(-.004,.486)],.003,.024)
    for m,rz,mat in [('mouth_peace',.052,'Tongue'),('mouth_sob',.041,'White')]:
        D(m).oval(0,.563-rz,.026 if m=='mouth_sob' else .034,rz+.008,.011)
        D(m,mat).oval(0,.558-rz,.014 if m=='mouth_sob' else .022,rz-.008,.020)
        z=.528-rz*2
        D(m).stroke(q((-.016,z),(0,z-.008),(.016,z)),.004,.013)
    D('mouth_o').oval(0,.536,.037,.034,.012)
    D('mouth_o','Tongue').oval(0,.524,.024,.013,.021)
    for s in (-1,1):
        D('mouth_o').stroke(q((s*.043,.584),(s*.043,.55),(0,.574)),.007,.016)
    objs=[d.build(mats,rig,ad) for d in groups.values()]+plume(mats,rig)
    # One continuous mitten from elbow to fingertips, no wrist intersections.
    from build_chiikawa import capsule,smin,vdb,np,bmesh
    lo=np.array([.071,-.46,.24])
    step=.008
    p=lo+step*np.indices((56,54,56),dtype=np.float32).transpose(1,2,3,0)
    field=capsule(p,(.323,-.137,.369),(.359,-.283,.401),.066,.075)
    for a,b,r,R,k in [
        ((.359,-.283,.401),(.324,-.336,.512),.075,.069,.036),
        ((.336,-.326,.488),(.309,-.345,.527),.063,.064,.020),
        ((.302,-.341,.548),(.265,-.355,.632),.030,.021,.012),
        ((.282,-.346,.523),(.207,-.355,.556),.030,.022,.012),
        ((.291,-.368,.489),(.258,-.375,.503),.033,.025,.014)]:
        field=smin(field,capsule(p,a,b,r,R),k)
    # Smaller curled fist for the crying pose.
    fist=capsule(p,(.287,-.145,.335),(.229,-.311,.309),.057,.058)
    fist=smin(fist,capsule(p,(.229,-.311,.309),(.178,-.362,.387),.058,.045),.020)
    for j in (-1,0,1):
        x=.176+.034*j
        fist=smin(fist,capsule(p,(x,-.342,.390),(x,-.368,.433-.006*abs(j)),.028,.019),.006)
    from mathutils.bvhtree import BVHTree
    def pair(field,prefix):
        grid=vdb.FloatGrid(1.)
        grid.copyFromArray(field.astype(np.float32))
        pts,tris,quads=grid.convertToPolygons(0.)
        for sign,side in [(1,'L'),(-1,'R')]:
            name=prefix+side
            me=bpy.data.meshes.new(name)
            me.from_pydata([tuple((lo+step*v)*[sign,1,1]) for v in pts],[],list(tris)+list(quads))
            bm=bmesh.new()
            bm.from_mesh(me)
            bmesh.ops.recalc_face_normals(bm,faces=bm.faces)
            bm.to_mesh(me)
            bm.free()
            me.shade_smooth()
            o=bpy.data.objects.new(name,me)
            bpy.context.collection.objects.link(o)
            me.materials.append(mats['Fur'])
            o.vertex_groups.new(name=name).add(range(len(me.vertices)),1,'REPLACE')
            o.modifiers.new('Rig','ARMATURE').object=rig
            objs.append(o)
            if prefix=='paw':
                surface=BVHTree.FromPolygons([v.co.copy() for v in me.vertices],[tuple(f.vertices) for f in me.polygons])
                crease=DecalBuilder(surface,name+'_crease','Plum',name)
                crease.stroke(q((sign*.295,.514),(sign*.338,.537),(sign*.333,.494)),.006,.005)
                objs.append(crease.build(mats,rig,ad))
    pair(field,'paw')
    pair(fist,'fist')
    return objs

def smooth(x):
    x=max(0,min(x,1))
    return x*x*(3-2*x)

def pose(n,t,base):
    p=base(t)
    w=t*tau
    p['eye']='shut' if n=='sleep' or p.get('open',1)<.38 or p.get('eye')=='shut' else 'def'
    p['open']=1
    p['mouth']='yell' if n in ('meow','yawn') else 'def'
    if n in ('walk','run'):
        p['hr']=-5*sin(w-.4)
        p['earLt']=5*sin(2*w-.45)
        p['earRt']=6*sin(2*w-.73)
    if n=='startle':
        e=smooth(t/.12)*smooth((1-t)/.2)
        p.update(eye='def',mouth='yell' if e>.2 else 'def',armLp=-9*e,armRp=-9*e,
                 armLr=12*e,armRr=-12*e,head=-4*e)
    if n in ('iyada','please'):
        e=smooth(t/.16)*smooth((1-t)/.18)
        wave=sin(3*w-.7)
        if n=='iyada':
            e=smooth(t/.15)*smooth((1-t)/.095)
            p.update(yaw=78*e,hipy=26*e*wave,spiney=-10*wave*e,hy=(-53-12*wave)*e,
                     bx=.078*wave*e,br=-9*wave*e,hr=5*e*sin(3*w-1.2),
                     bz=.024*wave**2*e,head=-8*e,armLr=-22*e,armRr=22*e,
                     legLz=.029*e*max(0,wave),legRz=.029*e*max(0,-wave))
        else:
            p.update(head=-11*e,hr=3*e,armLp=-40*e,armRp=-40*e,armLr=-32*e,armRr=32*e)
            if e>.45:p.update(eye='peace',mouth='peace')
    if n=='cry':
        e=smooth(t/.17)*smooth((1-t)/.2)
        tremor=e*sin(w*13)
        p.update(bx=.009*tremor,bz=.012*e*sin(6*w)-.018*e,head=1*e+1.5*tremor,
                 hr=6*e+3*e*sin(w+.5),armLp=-40*e,armRp=-40*e,armLr=-32*e,armRr=32*e,
                 earLt=76*e+3*tremor,earRt=76*e-3*tremor)
        if e>.42:p.update(eye='teary',mouth='sob')
    if n not in ('lie','lie_loop','sleep','sleep_in','wake','belly','roll'):
        p['head']=p.get('head',0)-9
    if n in ('idle','walk','iyada','run'):
        p['armLr']=9+3*sin(w)
        p['armRr']=-9+3*sin(w)
    if n=='run':
        p['armLp']=-22+42*sin(w)
        p['armRp']=-22-42*sin(w)
    if n=='iyada':
        # Keep the normal eyes, both catchlights and the small smile for the entire line.
        p.update(eye='def',open=1,mouth='def')
    return p

def clips():
    result={}
    group=ca.make_clips('chiikawa')
    for name,count in [('iyada',72),('please',48),('cry',64)]:
        group[name]=(count,False,lambda t:{})
    for name,(frames,loop,base) in group.items():
        result[name]=(frames,loop,lambda t,n=name,b=base:pose(n,t,b))
    return result

def follow(rig,n,t,p):
    w=t*tau
    if n=='iyada':
        # Compensate the spine and neck rotations without pinning the head in space.
        parent=ca.rot(y=p['yaw']) @ ca.rot(r=p['br']) @ ca.rot(y=p['spiney']) @ ca.rot(y=.4*p['hy'])
        head=rig.pose.bones['head']
        basis=head.bone.matrix_local.to_3x3()
        head.rotation_quaternion=(basis.transposed() @ parent.transposed() @ ca.rot(-9) @ basis).to_quaternion()
    for side in ('L','R'):
        fist=rig.pose.bones['fist'+side]
        clench=smooth(t/.18)*smooth((1-t)/.2) if n=='cry' else 0
        fist.scale=(max(.0001,clench),)*3
        fist.location=fist.bone.matrix_local.to_3x3().transposed() @ Vector((0,0,clench*(.098+.009*sin(13*w)+.015*sin(6*w))))
        if n=='cry':rig.pose.bones['arm.'+side].scale=(1-.78*clench,)*3
        hand=rig.pose.bones['paw'+side]
        strength=smooth(t/.21)*smooth((1-t)/.21) if n=='please' else 0
        hand.scale=(max(.0001, .82*smooth(strength/.65)),)*3
        hand.location=(0,0,0)
        hand.rotation_quaternion=(1,0,0,0)
        if n=='please':
            sign=1 if side=='L' else -1
            basis=hand.bone.matrix_local.to_3x3()
            hand.rotation_quaternion=(basis.transposed() @ ca.rot(55*(1-strength),0,sign*(3*sin(2*w)+9)) @ basis).to_quaternion()
            hand.location=basis.transposed() @ Vector((sign*.010*strength,-.048*strength,.151*strength-.08*(1-strength)+.008*sin(w*2)-sign*.018*strength))
            rig.pose.bones['arm.'+side].scale=(1-.76*strength,)*3
    fast=n in ('walk','run','iyada')
    amp={'walk':3.1,'run':5.2,'iyada':4.2,'sleep':.21}.get(n,.62)
    for i in range(6):
        pb=rig.pose.bones['tail'+str(i+1)]
        basis=pb.bone.matrix_local.to_3x3()
        phase=w*(3 if n=='iyada' else 1)-i*(.55 if fast else .42)
        sway=amp*sin(phase)+(.9 if not fast else .35)
        pitch=amp*.39*sin(2*phase-.8)
        if i==0:
            pitch-=p.get('bp',0)+p.get('hips',0)
            pitch-=10 if n=='run' else 4
            sway+=-13 if n in ("walk","run") else 11
            if n in ('belly','dizzy'):
                sway-=.61*p.get('roll',0)

        pb.rotation_quaternion=(basis.transposed() @ ca.rot(pitch,0,sway) @ basis).to_quaternion()

def bake(rig,apply,clips):
    """Store editable actions in addition to the runtime's 50Hz samples."""
    scene=bpy.context.scene
    scene.render.fps=24
    rig.animation_data_create()
    for name in ('idle','walk','run','please','cry','startle','iyada'):
        frames,loop,_=clips[name]
        action=bpy.data.actions.new('Momonga • '+name)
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
