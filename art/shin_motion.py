"""Shin's poses in character space. +Y is back, +Z up, +X the left hand."""
from math import sin,cos,tau,sqrt

def smooth(a,b,t):
    x=min(1,max(0,(t-a)/(b-a)))
    return x*x*(3-2*x)

def pose(n,t):
    moves={}
    def put(b,p=0,y=0,r=0,at=(0,0,0),size=1):
        moves[b]=(p,y,r,at,size)
    w=t*tau
    s,c=sin(w),cos(w)
    pulse=sin(w*.5)**2
    lift=smooth(0,.21,t)-smooth(.76,1,t)
    x=y=pitch=yaw=roll=0
    z=.004*(1-c)
    lean=-3+1.4*c
    twist=0
    tilt=2*s
    nod=-5+2*sin(w-.5)
    look=7*s
    cock=3*sin(w+.3)
    closed=abs(t-.72)<.019 and n in ('idle','sit_loop','stare','lie_loop')
    peace=0
    asleep=False
    seated=lying=0
    if n in ('sit','sit_loop','loaf','lie','lie_loop','sleep_in','sleep','wake'):
        seated=smooth(0,1,t) if n=='sit' else 1
        if n=='wake': seated=1-smooth(.56,1,t)
        lying=smooth(0,1,t) if n=='lie' else 1 if n in ('lie_loop','sleep_in','sleep','wake') else 0
        if n=='wake': lying=1-smooth(.08,.60,t)
        z-=.248*seated
        z+=.086*lying
        pitch=-82*lying
        nod=5+37*lying
        lean=4
        look=5*s
        look+=lying*18
        cock-=lying*12
        asleep=n in ('lie','lie_loop','sleep_in','sleep') or (n=='wake' and t<.4)
    if n in ('walk','run','stalk'):
        run=n=='run'
        low=n=='stalk'
        # Linger at extension, then whip the free foot through.
        phase=w-.115*sin(2*w)+.045*(1-c)
        s,c=sin(phase),cos(phase)
        x=(.019 if run else .034)*sin(phase-.14)
        lean=(21 if run else 12 if low else -2)+(3 if run else 2)*sin(2*phase-.6)
        twist=(17 if run else 11)*cos(phase-.19)
        tilt=(7 if run else 6)*sin(phase-.26)
        nod=-lean*.78-(3 if run else 6)+3*sin(2*phase-1.1)
        look=-twist*.79+(-7 if run else 6)
        cock=-tilt*.46+3*sin(phase-.93)
    elif n=='idle':
        glance=smooth(.12,.28,t)-smooth(.54,.75,t)
        look+=21*glance
        cock-=10*glance
        nod-=6*glance
    elif n=='wave':
        tilt=-10*lift
        nod-=(15+4*sin(3*w))*lift
        look=28*lift
        closed=lift>.46
    elif n in ('victory','hero','groove','tap_l','tap_r','both'):
        groove=n=='groove'
        beat=sin(4*w) if groove else sin(2*w)
        x=(.062*beat if groove else -.026)*lift
        z=(.039*beat**2 if groove else .013)*lift
        tilt=(12*beat if groove else -6)*lift
        nod-=9*lift
        look=12*lift*sin(w)
        cock=8*lift
        if n in ('victory','both'): peace=lift
        if groove: closed=beat>.5
        if n=='hero':
            twist=-24*lift
            nod-=7*lift
            look=25*lift
            tilt=9*lift
    elif n in ('leap','pounce','startle'):
        air=sin(t*tau*.5)**2
        z=.233*air-.035*sin(t*tau)**2
        lean=11*air
        nod=-16*air
    elif n in ('roll','tuck'):
        # Tuck the chin first, transfer weight over the shoulders, then unfold.
        tuck=1 if n=='roll' else smooth(0,1,t)
        pitch=360*t if n=='roll' else 0
        lean=-2+42*tuck
        nod=-5+43*tuck
        look=cock=tilt=0
        closed=tuck>.25
    elif n=='belly':
        roll=75*lift
        z=.09*lift
        closed=True
    elif n in ('load','dizzy','stare'):
        look=(34 if n=='load' else 18)*sin(2*w)
        cock=13*sin(w)
        if n=='dizzy': x=.037*sin(3*w)
    elif n in ('meow','yawn','stretch','sneeze','purr'):
        nod-=19*lift
        closed=lift>.4
        if n=='sneeze': lean+=32*(smooth(.36,.48,t)-smooth(.49,.8,t))
    elif n in ('groom','scratch','tail','grab'):
        lean=9
        tilt=7*s
        nod=9
        closed=n=='groom'
    put('danceShorts',size=.0001)
    if n=='hipdance':
        # Straight back view. Keep the shoes planted while the torso counterbalances.
        lift=smooth(0,.228,t)*smooth(1,.772,t)
        cloth=smooth(.09,.27,t)*smooth(.91,.73,t)
        sway=smooth(.17,.28,t)*smooth(.83,.72,t)
        beat=sin(8*w-.32*sin(16*w))
        shift=.068*beat*sway
        x=shift
        lean=-3+(101+3*sin(16*w-.7))*lift
        tilt=-6*lift*beat
        twist=2*lift*sin(8*w-.68)
        look=0
        nod=-5+8*lift
        cock=5*lift*sin(8*w-.5)
        z=.025*lift+.019*beat*beat*lift
        put('danceShorts',r=-9*beat*sway,at=(0,0,.02*cloth),size=.0001+.9999*cloth)
    lap=seated*(1-lying)
    put('hem',at=(0,.012*lap,.089*lap))
    put('root',pitch,yaw,roll,(x,y,z))
    put('chest',lean,twist,tilt)
    put('neck',nod*.3,look*.32,cock*.28)
    put('head',nod*.7,look*.68,cock*.72)
    if n=='hipdance':
        put('head',nod*.7,0,0,at=(0,-.041*lift,-.074*lift),size=1-.58*lift)
    put('headRest',at=(0,-.118*lying,0))
    visible=('mouthO','eyesDetail','eyesSmile' if closed else 'eyes')
    if asleep: visible=('eyesSleep','mouthSleep')
    elif n=='dizzy': visible=('eyesX','mouthO')
    for key in ('eyes','eyesSmile','eyesDetail','eyesSleep','eyesX','mouthO','mouthSleep'):
        # The eyes tilt with the relaxed cheek instead of sinking into it.
        offset={'eyesSleep':-.085,'eyes':-.127,'eyesSmile':-.09,'eyesDetail':-.042}.get(key,0)
        put(key,p=-27*lying if key=='eyes' else 0,
            at=(0,offset*lying,.042*lying if key=='eyes' else 0),
            size=1 if key in visible else .0001)
    sole=[]
    for side,k in [(-1,'R'),(1,'L')]:
        brow=(.015*side*glance if n=='idle' else .009*side if n=='walk' else 0)
        put('headBrow'+k,r=-side*12 if n=='run' else 0,at=(0,-.003,brow))
        swing=c*side
        thigh=(-82+76*lying)*seated
        bend=(7+13*lying)*seated
        toe=-.37*thigh
        hip=-side*(6+9*seated)
        arm=4*s*side
        out=14
        elbow=-9
        wrist=fold=0
        if n in ('walk','run','stalk'):
            # Opposite arm leads. The returning foot folds, then extends for contact.
            back=max(0,-side*s)
            plant=max(0,side*s)
            bend=6+(92 if run else 59)*back**1.55+plant*(23 if run else 10)
            thigh=-(51 if run else 29)*swing-.55*bend-(17 if run else 15)*back
            toe=-(thigh+bend)+back*(24-25*swing)-swing*(14 if run else 9)*(1-plant)
            arm=(49 if run else 39)*side*cos(phase-.18)+(27 if run else 6)
            elbow=(-62 if run else -24)+(15 if run else 12)*side*cos(phase-.6)
            out=(22 if run else 16)+6*side*sin(phase-.4)
            wrist=12*sin(phase-.85)
        elif n in ('roll','tuck'):
            thigh=-87*tuck
            bend=120*tuck
            toe=-22*tuck
            hip=-side*(6+15*tuck)
            reach=0 if n=='roll' else sin(t*tau*.5)
            arm=-27*tuck-9*reach
            out=14+31*tuck
            elbow=-9-42*tuck+41*reach
        elif n=='hipdance':
            out+=(67+side*6*beat)*lift
            elbow=-9+7*lift
            arm=-12*lift
            fold=25*lift
            hip-=side*12*lift
        elif n in ('wave','tap_l','tap_r','victory','both','hero','groove'):
            if n in ('victory','both'):
                out+=97*lift
                fold=28*lift
                elbow=-12
                wrist=side*6*lift
            elif n=='hero':
                out+=(101 if side<0 else 41)*lift
                arm-=15*lift
                elbow-=(4 if side<0 else 42)*lift
                fold=(15 if side<0 else -98)*lift
            elif n=='groove':
                out+=(74+53*sin(4*w)*side)*lift
                thigh=-36*max(0,-side*sin(4*w))*lift
                bend=-.73*thigh
                elbow=-28
            elif side==(-1 if n=='tap_r' else 1):
                out+=(70+5*sin(3*w))*lift
                fold=(42+14*sin(3*w))*lift
                arm-=13*lift
                wrist=19*sin(3*w-.6)*lift
            else:
                out+=39*lift
                fold=-104*lift
                elbow-=39*lift
        elif n in ('leap','pounce','startle'):
            out+=112*air
            thigh=(-47 if side>0 else 17)*air
            bend=46*air
        elif n in ('meow','yawn','stretch','sneeze','purr'):
            out+=(127 if n in ('stretch','yawn') else 53)*lift
            elbow=-28*lift
        elif n in ('groom','scratch','tail','grab','load','dizzy'):
            if n in ('grab','tail','dizzy') or side==1:
                arm=-56+11*sin(w*3)
                elbow=-31 if n=='grab' else -91+18*sin(w*4)
                out=13 if n=='grab' else 34
        if seated: arm=(-42+60*lying)*seated
        put('leg'+k,thigh,0,hip)
        if n=='hipdance':
            from math import asin, degrees
            # Two lateral arcs keep the shoes planted as the knees flex.
            dx=side*(.029+.008*lift)-shift
            kneeX=.55*dx+side*.052*lift
            shinX=dx-kneeX
            hip=-degrees(asin(kneeX/.152))
            lower=-degrees(asin(shinX/.119))
            height=sqrt(.152**2-kneeX**2)+sqrt(.119**2-shinX**2)
            put('leg'+k,r=hip,at=(0,0,height-.271-z))
            put('knee'+k,r=lower-hip)
            put('foot'+k,y=side*(9+17*lift),r=-lower)
        else:
            put('knee'+k,bend)
            put('foot'+k,toe,side*9)
        put('arm'+k,arm,0,-side*out)
        put('elbow'+k,elbow,0,-side*fold)
        put('hand'+k,0,0,wrist)
        put('peace'+k,size=max(.0001,peace))
        showing=n in ('wave','tap_l','tap_r') and side==(-1 if n=='tap_r' else 1)
        put('palm'+k,size=max(.0001,lift) if showing else .0001)
        if n in ('walk','run','stalk','idle'):
            # Rest-space lengths of thigh, calf and ankle to sole.
            a=thigh*tau/360
            b=(thigh+bend)*tau/360
            foot=b+toe*tau/360
            sole.append(.338-.152*cos(a)-.119*cos(b)-.019*cos(foot)
                        -.034*sin(foot)-sqrt((.115*sin(foot))**2+(.048*cos(foot))**2))
    if sole:
        flight=.064*max(0,(abs(c)-.63)/.37)**2 if n=='run' else 0
        if n=='idle':
            put('root',at=(x,y,-min(sole)))
        else:
            # Place each sole on its own path. Split the correction between
            # the pelvis and the two hip sockets to keep both shorts attached.
            lifts=[(.096 if run else .054)*max(0,-side*s)**1.5 for side in (-1,1)]
            delta=[h-base for h,base in zip(lifts,sole)]
            pelvis=sum(delta)*.5
            put('root',at=(x,y,flight+pelvis))
            for k,d in zip(('legR','legL'),delta):
                put(k,*moves[k][:3],at=(0,0,d-pelvis))
    return moves

