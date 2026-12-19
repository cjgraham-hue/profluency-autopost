"""bed.py out.wav [gain_db]: the soft sound bed for the 22 Jan frame Reel, matched to the 16 Dec remix beds
(an F add9 pad: F2 C3 F3 A3 C4 F4 G4 A4, a C6 chime as the words start, soft plucks, a little air, fade in and out).
15 s, 48 kHz stereo."""
import sys, wave
import numpy as np

SR, DUR = 48000, 15.0
t = np.arange(int(SR * DUR)) / SR
rng = np.random.default_rng(22)

def osc(f, detune=0.0, phase=0.0):
    return np.sin(2 * np.pi * (f + detune) * t + phase)

def pad(ch):
    notes = [(87.31, .30), (130.81, .22), (174.61, .20), (220.0, .16), (261.63, .13), (349.23, .09), (392.0, .07), (440.0, .07)]
    out = np.zeros_like(t)
    for i, (f, a) in enumerate(notes):
        d = (0.12 + 0.03 * i) * (1 if ch == 0 else -1)
        lfo = 0.85 + 0.15 * np.sin(2 * np.pi * (0.07 + 0.013 * i) * t + i + ch)
        tone = osc(f, d, i) + 0.5 * osc(f, -d, 1.3 * i) + 0.18 * osc(2 * f, d / 2, i) + 0.06 * osc(3 * f, 0, i)
        out += a * lfo * tone / 1.74
    return out

def bell(f, at, amp, decay=2.2):
    env = np.where(t >= at, np.exp(-(t - at) / decay), 0.0) * np.clip((t - at) / 0.006, 0, 1)
    return amp * env * (np.sin(2 * np.pi * f * (t - at)) + 0.35 * np.sin(2 * np.pi * 2.01 * f * (t - at)) * np.exp(-(t - at) / 0.6)
                        + 0.12 * np.sin(2 * np.pi * 3.02 * f * (t - at)) * np.exp(-(t - at) / 0.3))

def air(n):
    w = rng.standard_normal(n)
    # pink-ish: a gentle one-pole low-pass mixed with the white
    y = np.zeros(n); a = 0.985; acc = 0.0
    for chunk in range(0, n, 4800):
        seg = w[chunk:chunk + 4800]
        out = np.empty_like(seg)
        for i, x in enumerate(seg):
            acc = a * acc + (1 - a) * x; out[i] = acc
        y[chunk:chunk + 4800] = out
    return 0.6 * y / (np.abs(y).max() + 1e-9) + 0.04 * w

plucks = [(1046.50, 0.90, .20, 3.0)]
fade = np.clip(t / 1.0, 0, 1) ** 1.5 * np.clip((DUR - t) / 1.5, 0, 1) ** 1.2
L = pad(0); R = pad(1)
for f, at, a, dcy in plucks:
    b = bell(f, at, a, dcy)
    pan = 0.5 + 0.25 * np.sin(at)
    L += b * (1.2 - pan); R += b * (0.2 + pan)
n = len(t)
L += 0.02 * air(n); R += 0.02 * air(n)
st = np.stack([L, R], 1) * fade[:, None]
st /= np.abs(st).max()
gain = 10 ** (float(sys.argv[2]) / 20) if len(sys.argv) > 2 else 0.5
pcm = np.clip(st * gain, -1, 1)
with wave.open(sys.argv[1], 'wb') as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((pcm * 32767).astype('<i2').tobytes())
print('wrote', sys.argv[1])
