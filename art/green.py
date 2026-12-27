"""Usagi costume modelled from the supplied illustration. Palette starts at CAT3 slot 24."""
import bpy
from math import sin, cos, tau
from mathutils import Vector
colors = dict(Leaf='399947', Moss='215d38', Honey='f7ce68', Leather='a4512b',
              Gold='ffbe38', Steel='c6e3f4', Indigo='414893', Ruby='ed493d', Shade='683019')

def outfit(rig, mats):
    objects = []
    for key, value in colors.items():
        mats[key].diffuse_color = (*[v/255 for v in bytes.fromhex(value)],1)
    def mesh(mat, bone, verts, faces):
        data = bpy.data.meshes.new(mat)
        data.from_pydata(verts, [], faces)
        data.materials.append(mats[mat])
        obj = bpy.data.objects.new(mat, data)
        bpy.context.collection.objects.link(obj)
        if bone.startswith('shoulder.'):
            chest = obj.vertex_groups.new(name='chest')
            arm = obj.vertex_groups.new(name='arm.'+bone[-1])
            for i,(x,y,z) in enumerate(verts):
                t = min(1,max(0,(abs(x)-.25-y*.39)/.15))
                t = t*t*(3-2*t)
                chest.add([i],1-t,'REPLACE')
                arm.add([i],t,'REPLACE')
        elif bone == 'cloth':
            groups = [obj.vertex_groups.new(name=k) for k in ('head','cap1','cap2')]
            for i, (_,y,_) in enumerate(verts):
                a = min(2,max(0,(y-.23)/.24))
                for j,g in enumerate(groups):
                    w = max(0,1-abs(a-j))
                    if w: g.add([i],w,'REPLACE')
        else:
            obj.vertex_groups.new(name=bone).add(list(range(len(verts))),1,'REPLACE')
        obj.modifiers.new('Rig','ARMATURE').object = rig
        objects.append(obj)
    def loft(mat, bone, rings, n=32):
        v,f = [],[]
        for x,y,z,w,d in rings:
            for i in range(n):
                a = tau*i/n
                v.append((x+w*sin(a),y-d*cos(a),z))
        for j in range(len(rings)-1):
            for i in range(n):
                a,b = j*n+i,j*n+(i+1)%n
                f.append((a,b,b+n,a+n))
        f.extend([tuple(reversed(range(n))),tuple(range(len(v)-n,len(v)))])
        mesh(mat,bone,v,f)
    def oval(mat,bone,c,r,tilt=0):
        rings=[]
        for i in range(13):
            a=tau*(i-6)/24
            rings.append((c[0]+tilt*sin(a),c[1],c[2]+r[2]*sin(a),r[0]*cos(a),r[1]*cos(a)))
        loft(mat,bone,rings,20)
    def plate(mat,bone,y,points,t=.012):
        n=len(points)
        verts=[(x,Y,z) for Y in (y,y+t) for x,z in points]
        mesh(mat,bone,verts,[tuple(range(n)),tuple(reversed(range(n,2*n)))]+[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)])
    h='head'
    def surface(mat,bone,rows):
        n=len(rows[0])
        f=[]
        for j in range(len(rows)-1):
            for i in range(n):
                u=j*n+i
                q=j*n+(i+1)%n
                f.append((u,q,q+n,u+n))
        mesh(mat,bone,sum(rows,[]),f)

    def sweep(mat,bone,rows,axis=(1,0,0)):
        if bone=='cloth':
            for _ in range(2):
                rows=[rows[0]]+[tuple(a+(b-a)*t for a,b in zip(left,right))
                    for left,right in zip(rows,rows[1:]) for t in (.25,.75)]+[rows[-1]]
        centers=[Vector(row[:3]) for row in rows]
        rings=[]
        for j,(_,_,_,w,d) in enumerate(rows):
            tangent=(centers[min(j+1,len(rows)-1)]-centers[max(0,j-1)]).normalized()
            up=tangent.cross(Vector(axis)).normalized()
            across=up.cross(tangent)
            rings.append([tuple(centers[j]+across*(w*cos(i*tau/24))+up*(d*sin(i*tau/24))) for i in range(24)])
        surface(mat,bone,rings)

    # Fitted crown with a rolled lower edge dipping around the nape.
    def brim(a):
        return .32+.59*cos(a)-.095*sin(a)**2
    def crown(mat,rows):
        rings=[]
        for lift,r in rows:
            ring=[]
            for i in range(64):
                a=tau*i/64
                base=brim(a)
                lat=base+(tau/4-base)*lift/1.88
                ring.append((.405*r*sin(a)*cos(lat),-.335*r*cos(a)*cos(lat),.595+.318*r*sin(lat)))
            rings.append(ring)
        surface(mat,h,rings)
    crown('Leaf',[(0,1.065),(.08,1.08),(.26,1.09),(.50,1.088),(.76,1.082),
                  (1.04,1.067),(1.32,1.06),(1.64,1.05),(1.88,1.038)])
    crown('Moss',[(-.054,1.012),(-.048,1.075),(-.024,1.098),(.012,1.1),(.038,1.07)])
    sweep('Leaf','cloth',[(0,.135,.71,.284,.157),(0,.248,.703,.28,.153),
         (0,.335,.69,.255,.144),(.012,.43,.66,.207,.133),(.026,.53,.641,.139,.10),
         (.039,.619,.648,.083,.065),(.052,.695,.685,.039,.036),(.06,.749,.748,.003,.003)])
    for s,k in [(1,'L'),(-1,'R')]:
        # Fringe and temple locks use the same scalp coordinates as the hat.
        def scalp(a,lat,r):
            return (s*.405*r*sin(a)*cos(lat),-.335*r*cos(a)*cos(lat),.595+.318*r*sin(lat))
        def lock(start,end,width,bulge):
            rings=[]
            for j in range(41):
                t=j/40
                a=start+(end-start)*t
                top=brim(a)+.04
                depth=width(t)
                rings.append([scalp(a,top-depth*u,1.021+bulge*sin(u*tau/2)**.65*sin(t*tau/2)**.45)
                              for u in [i/16 for i in range(17)]+[1,0]])
            # Close the underside against the head.
            for ring in rings:
                ring[-2:]=[tuple(v*.91 if k!=2 else .595+(v-.595)*.91
                                  for k,v in enumerate(pt)) for pt in ring[-2:]]
            surface('Honey',h,rings)
        lock(-.015,1.07,lambda t:.065+.41*sin(t*tau/2)**.78,.146)
        lock(.76,1.36,lambda t:.04+.49*sin(t*tau/2)**1.4,.087)
        for t,r in [(.38,.016),(.495,.011)]:
            a=-.015+1.085*t
            lat=brim(a)+.04-(.065+.41*sin(t*tau/2)**.78)*.5
            oval('White',h,scalp(a,lat,1.021+.146*sin(t*tau/2)**.45),(r,.008,r*1.28),s*.005)
        oval('Leather','leg.'+k,(s*.13,-.092,.069),(.086,.142,.08))
        oval('Shade','leg.'+k,(s*.13,-.093,.022),(.09,.139,.03))
        arm='arm.'+k
        sweep('Leaf','shoulder.'+k,[(s*.215,.092,.389,.092,.085),
            (s*.262,.058,.395,.115,.108),(s*.295,.016,.391,.118,.107),
            (s*.316,-.032,.378,.108,.098),
            (s*.35,-.079,.351,.096,.083),(s*.37,-.10,.338,.101,.091)],(0,1,0))
        sweep('Moss',arm,[(s*.357,-.09,.346,.101,.089),(s*.37,-.104,.337,.094,.084),
            (s*.377,-.111,.332,.09,.08),(s*.366,-.098,.34,.052,.05)],(0,1,0))
        oval('Fur',arm,(s*.404,-.138,.326),(.064,.079,.059))
    b='spine'
    def band(mat,rows):
        loft(mat,b,[(0,.013,z,w,d) for z,w,d in rows])
    band('Leaf',[(.138,.354,.31),(.149,.34,.304),(.24,.337,.303),(.33,.353,.322),(.42,.317,.28)])
    # Wrap around the upper back, with the front below the chin.
    rows=[]
    for z,rx,ry,rise in [(.252,.333,.301,0),(.326,.36,.325,.015),
                         (.367,.372,.333,.057),(.38,.39,.345,.115),
                         (.379,.402,.352,.14),(.365,.329,.267,.157)]:
        ring=[]
        for i in range(64):
            a=tau*i/64
            rear=(1-cos(a))*.5
            ring.append((rx*sin(a),.013-ry*cos(a),z+rise*rear))
        rows.append(ring)
    surface('Leaf','chest',rows)
    band('Moss',[(.124,.367,.318),(.147,.37,.326)])
    band('Leaf',[(.137,.376,.331),(.15,.37,.329),(.173,.347,.315)])
    band('White',[(.114,.317,.275),(.128,.359,.304)])
    plate('White',b,-.324,[(-.108,.372),(0,.276),(.108,.372)],.055)
    for s in [-1,1]:
        plate('Moss',b,-.332,[(s*x,z) for x,z in [(.007,.268),(.085,.369),(.27,.392),(.194,.295),(.12,.323)]],.085)
        plate('Leaf',b,-.338,[(s*x,z) for x,z in [(.02,.29),(.094,.375),(.253,.39),(.191,.309),(.118,.335)]],.012)
    band('Leather',[(.16,.349,.318),(.209,.347,.316)])
    plate('Gold',b,-.32,[(-.047,.151),(.047,.151),(.047,.218),(-.047,.218)],.03)
    plate('Shade',b,-.324,[(-.026,.17),(.026,.17),(.026,.2),(-.026,.2)])
    # A single curved leather strap with a small brass slider.
    v, f = [], []
    for i in range(33):
        a = (i-16)*.083
        x,y = .366*sin(a),.013-.338*cos(a)
        z = .256+.234*x
        v.extend([(x,y,z-.024),(x,y,z+.024)])
        j=2*i
        if i: f.append((j-2,j,j+1,j-1))
    mesh('Leather',b,v,f)
    plate('Gold',b,-.345,[(.026,.257),(.078,.271),(.066,.326),(.013,.312)],.018)
    plate('Shade',b,-.349,[(.034,.27),(.065,.279),(.057,.313),(.027,.305)])
    # Shield turns outwards from the wrist, with a grip behind the rim.
    def shield(mat,y,scale,points):
        plate(mat,'arm.R',y,[(-.421+x*scale,.348+z*scale) for x,z in points],.018)
        for v in objects[-1].data.vertices:
            x,y,z=v.co
            dx=x+.421
            v.co=(-.436+.875*dx+.485*(y+.267),y+.035-.485*dx-.125*(y+.267),z)
    oval('Leather','arm.R',(-.424,-.199,.35),(.036,.052,.094))
    outline=[(0,.223),(.084,.165),(.187,.132),(.177,.018),(.147,-.076),(.085,-.165),(0,-.228),(-.085,-.165),(-.147,-.076),(-.177,.018),(-.187,.132),(-.084,.165)]
    for mat,y,size in [('Ink',-.265,1.04),('Steel',-.272,1),('Ink',-.278,.85),('Indigo',-.284,.8)]:
        shield(mat,y,size,outline)
    for x,z in outline[::2]:
        shield('Shade',-.28,1,[(x*.924+.008*sin(i*tau/8),z*.924+.008*cos(i*tau/8)) for i in range(8)])
    for x,z in [(0,.105),(-.035,.045),(.035,.045),(0,-.135)]:
        shield('Gold',-.294,1,[(x,z+.036),(x-.034,z-.023),(x+.034,z-.023)])
    for side in (-1,1):
        shield('Steel',-.292,1,[(side*x,z) for x,z in [(.029,.126),(.056,.115),(.099,.12),(.117,.085),(.069,.096)]])
        shield('Ruby',-.295,1,[(side*x,z) for x,z in [(0,-.047),(.054,-.022),(.127,.025),(.107,-.025),(.074,-.04),(.101,-.047),(.057,-.063),(.069,-.084),(.024,-.067),(.018,-.115),(0,-.092)]])
    shield('Ruby',-.297,1,[(-.022,-.021),(0,.014),(.022,-.021),(0,-.065)])
    def sword(mat,y,points):
        plate(mat,'wrist',y,[(.443+x+.151*z,.338+z-.151*x) for x,z in points],.031)
        # Turn the broad side towards the sword hand.
        for v in objects[-1].data.vertices:
            x,y,z=v.co
            dx=x-.443-.151*(z-.338)
            v.co=(x-.125*dx-.485*(y+.17),y+.485*dx-.125*(y+.17),z)
    sword('Indigo',-.175,[(-.022,-.146),(.022,-.146),(.022,.095),(-.022,.095)])
    for z in [-.112,-.084,.064]:
        sword('Steel',-.18,[(-.024,z),(.024,z),(.024,z+.011),(-.024,z+.011)])
    sword('Indigo',-.182,[(-.022,-.114),(-.039,-.143),(0,-.187),(.039,-.143),(.022,-.114)])
    # Two bevels meet at each edge. Local X runs across the blade, Z to its tip.
    from mathutils import Matrix
    basis=Matrix.Rotation(tau*8.6/360,3,'Y') @ Matrix.Rotation(tau*29/360,3,'Z')
    center=Vector((.443,-.16,.338))
    sections=[(.115,.047,.013),(.19,.052,.015),(.229,.034,.014),
              (.647,.038,.010),(.735,.013,.005),(.771,.0004,.0002)]
    for side in (-1,1):
        for face in (-1,1):
            verts=[]
            for length,width,depth in sections:
                for x,y in [(side*width,0),(0,face*depth)]:
                    verts.append(tuple(center+basis @ Vector((x,y,length))))
            mesh('White' if side<0 else 'Steel','wrist',verts,
                 [(i,i+1,i+3,i+2) for i in range(0,len(verts)-2,2)])
    for side in (-1,1):
        sword('Indigo',-.19,[(side*x,z) for x,z in [(0,.054),(.038,.085),(.088,.072),(.145,.129),(.154,.186),(.074,.127),(.041,.139),(0,.179)]])
        sword('Steel',-.196,[(side*x,z) for x,z in [(.072,.107),(.129,.154),(.107,.116)]])
    sword('Gold',-.2,[(-.023,.115),(0,.082),(.023,.115),(0,.148)])
    return objects

def animate(p,clip,t):
    w=t*tau
    run=clip=='run'
    moving=run or clip=='walk'
    amp=12 if run else 6 if moving else 2
    beat=w if run else 2*w if moving else w
    p.update(cap1=amp*sin(beat-.65),cap2=amp*1.55*sin(beat-1.62),
             cap1yaw=amp*.46*sin(w),cap2yaw=amp*.72*sin(w-.94))
    if moving:
        bounce=.5-.5*cos(beat)
        lean=14 if run else 6
        p.update(bp=lean+2*sin(beat),head=-lean*.77,br=4*sin(w),hr=-3*sin(w-.32),
                 bz=-.014+(.104 if run else .045)*bounce,
                 armLp=-lean-10-(10 if run else 7)*sin(w-.4),
                 armRp=-lean-14+5*sin(w-.65),armLr=-4,armRr=4)
    else:
        for side in 'LR':
            for axis in 'pr':
                k='arm'+side+axis
                p[k]=max(-26,min(22,p.get(k,0)*.44))

    if clip=='slash':
        # Anticipation, downstroke, brief impact, follow-through and recovery.
        def ramp(a,b):
            u=min(1,max(0,(t-a)/(b-a)))
            return u*u*(3-2*u)
        # The feet load first, the chest unwinds, then the wrist releases.
        load=ramp(0,.24)-ramp(.26,.48)
        drive=ramp(.215,.49)-ramp(.58,.96)
        brace=ramp(.40,.53)-ramp(.555,.75)
        raise_arm=ramp(.02,.29)-ramp(.31,.53)
        reach=ramp(.29,.51)-ramp(.59,.96)
        # Delay the blade behind the hand. Brake sharply, then settle and recover.
        cut=ramp(.305,.55)
        pitch=-24*ramp(.03,.29)+131.7*cut-9*ramp(.55,.636)+3*ramp(.636,.70)
        pitch*=1-ramp(.68,1)
        p.update(armLp=-54*raise_arm-18*reach,armLr=-19*raise_arm+9*reach,
                 armRp=-14*load-7*drive,armRr=5*drive,
                 spiney=14*load-17*drive,hy=-10*load+12*drive,
                 bp=-8*load+10*drive+4*brace,br=-5*load+5*drive,head=5*load-6*drive,
                 bz=.014*load-.024*brace,by=.018*load-.061*drive,
                 legLp=9*load-12*drive,legRp=-6*load+10*drive,
                 cap1=-7*load+10*brace,cap2=11*sin(t*tau)*sin(t*tau/2),
                 cutPitch=pitch,edgeLock=ramp(0,.265)-ramp(.72,1),
                 sx=1,sy=1,sz=1)
    if clip=='belly':
        # Roll the sword out to the side before the body tips onto its back.
        p['armLr']-=min(1,abs(p.get('roll',0))/100)*54
