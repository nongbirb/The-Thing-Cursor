"""Legacy synthetic voice study. Keep it outside the app assets."""
from pathlib import Path
import numpy as np
import wave

rate=24000
rng=np.random.default_rng(42)
def syllable(d,curve,start,stop,slide,attack=.018):
    t=np.arange(round(d*rate))/rate
    f=np.interp(t/d,np.linspace(0,1,len(curve)),curve)
    phase=np.cumsum(f*(1+.017*np.sin(45*t)+.004*rng.normal(size=len(t))))*2*np.pi/rate
    a=np.zeros(len(t))
    for j in range(1,19):
        hz=f*j
        weight=.36/j
        for lo,hi,width,gain in zip(start,stop,[170,210,360,490],[1,.64,.32,.13]):
            band=np.interp(t,[0,slide],[lo,hi])
            weight+=gain*np.exp(-.5*((hz-band)/width)**2)
        a+=weight*np.sin(j*phase+.18*j)
    env=np.interp(t,[0,attack,d*.67,d*.91,d],[0,1,.87,.57,0])
    return .72*np.tanh(a*.8)*env
i=[405,3050,3850,4800]
a=[1030,1620,3300,4450]
def ya(d,p):return syllable(d,p,i,a,.082)
def da(d,p):return syllable(d,p,[490,2200,3290,4600],a,.032,.009)
def gap(sec):return np.zeros(round(sec*rate))
def write(n,*parts):
    out=Path(__file__).resolve().parents[1]/'dist'/'voice-study'
    out.mkdir(parents=True,exist_ok=True)
    with wave.open(str(out/('momonga-'+n+'.wav')),'wb') as wav:
        wav.setparams((1,2,rate,0,'NONE',''))
        wav.writeframes((np.concatenate(parts)*27500).astype('<i2').tobytes())
write('iyada',syllable(.155,[405,460,535],i,i,.03),ya(.30,[545,611,497,428]),gap(.122),
      ya(.214,[447,535,505]),gap(.024),da(.292,[552,477,416]),gap(.137),
      ya(.23,[480,548,577]),gap(.027),da(.405,[573,649,556,418,346]))
write('shout',gap(.155),syllable(.74,[432,640,709,687,664,709,535,357],[600,1450,3050,4300],a,.066))
