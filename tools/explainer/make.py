#!/usr/bin/env python3
"""Makes an explainer Reel (or carousel) from a spec in tools/explainer/specs/.

  python3 tools/explainer/make.py tools/explainer/specs/<spec>.json <out dir> [--skip-render]

Reel: renders the picture with render.mjs, then builds the sound with no credits:
  1. the voiceover, cut from an existing Reel's MP4 ("voiceover.from", up to "until" seconds, faded out),
  2. a quiet pad made here (a soft held chord with slow swells and a little room noise) for the whole length,
     rising once the voiceover ends so the "things to try" section still has sound,
  3. a soft chime at each time in "chimes" (a list item arriving, a door opening),
then normalises the mix to about -16 LUFS, fades it in over 0.15 s so nothing starts abruptly, and muxes it as AAC: <out>/<id>.mp4.
Carousel: render.mjs makes one looping MP4 per slide with a silent track (slides aren't Reels), plus <id>-1.jpg.

Needs node with Playwright, ffmpeg and numpy. Run it from the autopost repository's root.
"""
import json, os, subprocess, sys, wave

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SR = 48000


def run(cmd, **kw):
    return subprocess.run(cmd, check=True, **kw)


def read_audio(path, until):
    raw = run(['ffmpeg', '-v', 'error', '-i', path, '-t', str(until), '-vn', '-ac', '2', '-ar', str(SR), '-f', 's16le', '-'],
              capture_output=True).stdout
    return np.frombuffer(raw, np.int16).astype(np.float32).reshape(-1, 2) / 32768


def pad(duration, seed=7):
    """a soft held F major add 9 chord, each note swelling slowly on its own cycle, plus faint warm noise"""
    n = int(duration * SR)
    t = np.arange(n) / SR
    rng = np.random.default_rng(seed)
    notes = [87.31, 130.81, 174.61, 220.0, 261.63, 392.0]
    gains = [.30, .26, .20, .16, .12, .07]
    out = np.zeros((n, 2), np.float32)
    for f, g in zip(notes, gains):
        period = rng.uniform(7, 13)
        swell = .6 + .4 * np.sin(2 * np.pi * t / period + rng.uniform(0, 6.28))
        for ch, det in ((0, -.6), (1, .6)):          # a slight detune left and right for width
            ph = 2 * np.pi * (f + det) * t
            tone = np.sin(ph) + .18 * np.sin(2 * ph) + .06 * np.sin(3 * ph)
            out[:, ch] += (g * swell * tone).astype(np.float32)
    # room: white noise, darkened (cheap low-pass by a moving average), very quiet
    noise = rng.standard_normal((n, 2)).astype(np.float32)
    k = 240
    c = np.cumsum(np.vstack([np.zeros((1, 2), np.float32), noise]), axis=0)
    noise = (c[k:] - c[:-k]) / k
    noise = np.vstack([noise, np.zeros((n - len(noise), 2), np.float32)])
    out += noise * .35
    fade = np.clip(np.minimum(t / 2.5, (duration - t) / 2.0), 0, 1)[:, None]
    return out * fade / np.abs(out).max()


def chime(freq, length=2.2):
    t = np.arange(int(length * SR)) / SR
    env = np.exp(-t * 2.6) * np.clip(t / .006, 0, 1)
    s = (np.sin(2 * np.pi * freq * t) + .35 * np.sin(2 * np.pi * freq * 2.0 * t) * np.exp(-t * 3)
         + .12 * np.sin(2 * np.pi * freq * 2.76 * t) * np.exp(-t * 5))
    s = (s * env).astype(np.float32)
    return np.stack([s * .95, s], axis=1)


def db(x):
    return 10 ** (x / 20)


def write_wav(path, x):
    x = np.clip(x, -1, 1)
    with wave.open(path, 'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((x * 32767).astype(np.int16).tobytes())


def loudness(path):
    err = subprocess.run(['ffmpeg', '-hide_banner', '-i', path, '-af', 'ebur128=peak=true', '-f', 'null', '-'],
                         capture_output=True, text=True).stderr
    lines = [l.strip() for l in err.splitlines()]
    i = next(l for l in reversed(lines) if l.startswith('I:'))
    p = next(l for l in reversed(lines) if l.startswith('Peak:'))
    return i, p


def make_sound(spec, root, out_wav):
    D = spec['duration']
    n = int(D * SR)
    mix = np.zeros((n, 2), np.float32)
    vo = spec.get('voiceover')
    vo_end = 0
    if vo:
        a = read_audio(os.path.join(root, vo['from']), vo['until'])
        fl = int(vo.get('fade', .8) * SR)
        a[-fl:] *= np.linspace(1, 0, fl)[:, None]
        mix[:len(a)] += a[:n]
        vo_end = len(a) / SR
    p = pad(D)
    t = np.arange(n) / SR
    # pad level: well under the voice while it speaks, up to a gentle bed once it has finished
    under, alone = db(spec.get('pad_under_db', -33)), db(spec.get('pad_alone_db', -22))
    lvl = np.where(t < vo_end - 1.5, under, under + (alone - under) * np.clip((t - (vo_end - 1.5)) / 2.5, 0, 1)) if vo else np.full(n, alone)
    mix += p * lvl[:, None].astype(np.float32)
    notes = [880.0, 1046.5, 783.99, 1174.66, 698.46]
    for i, ct in enumerate(spec.get('chimes', [])):
        c = chime(notes[i % len(notes)]) * db(spec.get('chime_db', -27))
        s = int(ct * SR)
        e = min(n, s + len(c))
        mix[s:e] += c[:e - s]
    write_wav(out_wav, mix)


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    if len(args) != 2:
        sys.exit(__doc__)
    spec_path, out = args
    root = os.getcwd()
    spec = json.load(open(spec_path))
    os.makedirs(out, exist_ok=True)
    if '--skip-render' not in sys.argv:
        run(['node', os.path.join(HERE, 'render.mjs'), spec_path, out])
    if spec.get('kind') == 'carousel':
        return
    pic = os.path.join(out, spec['id'] + '-picture.mp4')
    wav = os.path.join(out, spec['id'] + '-sound.wav')
    final = os.path.join(out, spec['id'] + '.mp4')
    make_sound(spec, root, wav)
    # two-pass loudnorm to about -16 LUFS, true peak -1.5 dB
    err = subprocess.run(['ffmpeg', '-hide_banner', '-i', wav, '-af', 'loudnorm=I=-16:TP=-1.5:LRA=11:print_format=json',
                          '-f', 'null', '-'], capture_output=True, text=True).stderr
    m = json.loads(err[err.rindex('{'):err.rindex('}') + 1])
    ln = (f"loudnorm=I=-16:TP=-1.5:LRA=11:measured_I={m['input_i']}:measured_TP={m['input_tp']}:"
          f"measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true")
    run(['ffmpeg', '-v', 'error', '-y', '-i', pic, '-i', wav, '-map', '0:v', '-map', '1:a', '-c:v', 'copy',
         '-af', ln + f",afade=t=in:st=0:d=0.15,afade=t=out:st={spec['duration'] - 1}:d=1", '-ar', '48000', '-c:a', 'aac', '-b:a', '192k',
         '-shortest', '-movflags', '+faststart', final])
    i, p = loudness(final)
    size = os.path.getsize(final) / 1e6
    dur = float(run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', final],
                    capture_output=True, text=True).stdout)
    print(f'{final}: {dur:.1f} s, {size:.1f} MB, loudness {i}, {p}')


if __name__ == '__main__':
    main()
