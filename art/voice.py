"""voice.py OUT.bin [WAVDIR]  -  packs her sounds. The meow is a real cat (art/meow.wav, CC0, see README); the rest is made from sine waves and noise."""
import struct, sys, os, wave
import numpy as np
SR = 32000

def curve(points, n):
    """smooth line through (part of the sound, value)"""
    x, y = zip(*points); c = np.interp(np.linspace(0, 1, n), x, y); w = max(3, n // 14); k = np.hanning(w); k /= k.sum()
    return np.convolve(np.pad(c, w, mode='edge'), k, 'same')[w:-w]

def call(sec, pitch, f1, f2, loud, breath=.02, seed=0, vib=.012):
    """a voiced call: harmonics of a gliding pitch, coloured by two moving mouth resonances"""
    n = int(sec * SR); t = np.arange(n) / SR; r = np.random.default_rng(seed)
    f0 = curve(pitch, n) * (1 + vib * np.sin(2 * np.pi * 6.5 * t + r.uniform(0, 6))); a, b, v = curve(f1, n), curve(f2, n), curve(loud, n)
    ph = 2 * np.pi * np.cumsum(f0) / SR; out = np.zeros(n)
    for h in range(1, 24):
        f = h * f0; g = 1 / (1 + ((f - a) / 260) ** 2) + .55 / (1 + ((f - b) / 330) ** 2) + .12 / (1 + ((f - 3600) / 600) ** 2) + .02
        out += np.sin(h * ph + .6 * h) * g / h ** .75 * np.clip((SR * .45 - f) / 2000, 0, 1)
    air = np.convolve(r.normal(size=n), np.hanning(9) / 4.5, 'same')
    return (out + air * breath * 8) * v

def hiss(sec, centre, width, loud, seed=0):
    """shaped noise"""
    n = int(sec * SR); s = np.fft.rfft(np.random.default_rng(seed).normal(size=n)); f = np.fft.rfftfreq(n, 1 / SR)
    x = np.fft.irfft(s * np.exp(-((f - centre) / width) ** 2), n); return x / np.abs(x).max() * curve(loud, n)

def meow(rate):
    """the recorded meow (art/meow.wav, 32 kHz), a little higher or lower so she never sounds like a tape"""
    with wave.open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'meow.wav')) as w: x = np.frombuffer(w.readframes(w.getnframes()), '<i2') / 32768
    return np.interp(np.arange(0, len(x) - 1, rate), np.arange(len(x)), x)
def yawn(seed):
    return call(1.15, [(0, 430), (.3, 600), (.7, 480), (1, 330)], [(0, 500), (.4, 1100), (1, 500)], [(0, 1900), (.4, 1600), (1, 900)], [(0, 0), (.25, .55), (.55, .6), (1, 0)], breath=.09, seed=seed, vib=.02)
def sneeze(seed):
    a = hiss(.13, 1500, 700, [(0, 0), (.6, .35), (1, 0)], seed); b = hiss(.24, 4200, 2300, [(0, 0), (.06, 1), (.3, .55), (1, 0)], seed + 1); c = call(.16, [(0, 900), (1, 560)], [(0, 900), (1, 500)], [(0, 2400), (1, 1500)], [(0, 0), (.1, 1), (1, 0)], seed=seed)
    b = b * .8; b[:len(c)] += c / np.abs(c).max() * .5; return np.concatenate([a, np.zeros(int(.05 * SR)), b])
def purr():
    """breath in, breath out; everything is periodic so it loops without a click"""
    sec = 2.6; n = int(sec * SR); t = np.arange(n) / SR; r = np.random.default_rng(5); s = np.fft.rfft(r.normal(size=n)); f = np.fft.rfftfreq(n, 1 / SR)
    noise = np.fft.irfft(s * (np.exp(-((f - 190) / 130) ** 2) + .35 * np.exp(-((f - 520) / 260) ** 2)), n); noise /= np.abs(noise).max()
    beats = 65; ph = beats * t / sec + .35 * np.sin(2 * np.pi * t / sec); pulse = np.clip(np.cos(2 * np.pi * ph), 0, 1) ** 1.6
    breath = .62 + .38 * np.cos(2 * np.pi * (2 * t / sec)); tone = np.sin(2 * np.pi * round(78 * sec) / sec * t) * .35
    return (noise * 1.2 + tone) * pulse * breath

def wav(x, peak, loop=False):
    if not loop: k = SR // 100; x = x.copy(); x[:k] *= np.linspace(0, 1, k); x[-k:] *= np.linspace(1, 0, k)      # no click at the ends
    x = x / np.abs(x).max() * peak; d = (x * 32767).astype('<i2').tobytes()
    return b'RIFF' + struct.pack('<I', 36 + len(d)) + b'WAVEfmt ' + struct.pack('<IHHIIHH', 16, 1, 1, SR, SR * 2, 2, 16) + b'data' + struct.pack('<I', len(d)) + d

def load_wav(relpath, max_sec=None):
    with wave.open(os.path.join(os.path.dirname(os.path.abspath(__file__)), relpath)) as w:
        x = np.frombuffer(w.readframes(w.getnframes()), '<i2') / 32768.0
    if max_sec is not None:
        x = x[:int(max_sec * SR)]
    nz = np.nonzero(np.abs(x) > 0.012)[0]
    if len(nz) > 0:
        x = x[max(0, nz[0] - 320):min(len(x), nz[-1] + 480)]
    return x

if __name__ == '__main__':
    S = [('meow', wav(meow(k), .8)) for k in (1, .95, 1.05, .98, 1.09)] + [('mew', wav(meow(k), .4)) for k in (1.16, 1.22)]
    S += [('yawn', wav(yawn(9), .5)), ('sneeze', wav(sneeze(10), .6)), ('purr', wav(purr(), .75, True))]
    # Per-character voice packs (packed if present in art/voices/<char>/)
    usagi_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'voices', 'usagi')
    if os.path.isdir(usagi_dir):
        S += [
            ('usagi:meow',   wav(load_wav('voices/usagi/yaaaahaaaaa.wav'), .82)),
            ('usagi:meow',   wav(load_wav('voices/usagi/haaaa.wav'), .82)),
            ('usagi:meow',   wav(load_wav('voices/usagi/bryy.wav'), .78)),
            ('usagi:mew',    wav(load_wav('voices/usagi/bryy.wav'), .72)),
            ('usagi:mew',    wav(load_wav('voices/usagi/haaaa.wav'), .72)),
            ('usagi:yawn',   wav(load_wav('voices/usagi/haaaa.wav'), .78)),
            ('usagi:sneeze', wav(load_wav('voices/usagi/bryy.wav'), .78)),
            ('usagi:dance',  wav(load_wav('voices/usagi/u_una_na_ya_ha.wav', max_sec=5.8), .82)),
        ]
    with open(sys.argv[1], 'wb') as f:
        f.write(struct.pack('<H', len(S)))
        for name, w in S: f.write(bytes([len(name)]) + name.encode() + struct.pack('<I', len(w)) + w)
    if len(sys.argv) > 2:
        for i, (name, w) in enumerate(S): open(os.path.join(sys.argv[2], f'{i}_{name.replace(":", "_")}.wav'), 'wb').write(w)
    print('VOICE', len(S), os.path.getsize(sys.argv[1]) // 1024, 'KB')
