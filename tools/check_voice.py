#!/usr/bin/env python3
"""Checks that a Reel's voiceover sounds natural, as far as a script can measure it (Cameron, 29 Nov 2026).

It can't hear accent, stress or warmth, so a person still listens to every voiceover. What it measures:

  always (ffmpeg and numpy)
    edges      the first and last 40 ms are quiet (below -45 dBFS): nothing cut off at the start or the end
  with --deep (also needs faster-whisper and librosa; free, runs locally)
    timing     the first word starts at least 0.25 s in, and the last word ends at least 0.6 s before the end
    bed        between words, the sound bed sits at least 15 dB under the voice
    pace       120 to 175 words a minute overall, and no unbroken phrase faster than 6.8 syllables a
               second: a voice sped up to fit the timing reads fast. Cut words instead.
    pitch      the voice's pitch moves over at least 10 semitones (5th to 95th percentile): below that it reads flat.
               January 2027's natural takes measured 12.8 to 16.7; the flat ones 6.7 to 9.3.
    words      prints what it heard, so stray words or a cut-off syllable at the end stand out (Spanish words in
               an English voiceover often come out garbled here even when said well: listen to those).

usage:
  python3 tools/check_voice.py FILE...            the quick checks
  python3 tools/check_voice.py --deep FILE...     everything
Exit status 1 if anything is flagged.
"""
import re, subprocess, sys

import numpy as np

SR = 16000


def load(path):
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-vn', '-ac', '1', '-ar', str(SR), '-f', 's16le', '-'],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.int16).astype(np.float32) / 32768


def peak_db(x):
    return 20 * np.log10(np.abs(x).max() + 1e-9) if len(x) else -200


def frames_db(a, hop=320):
    n = len(a) // hop
    r = np.sqrt((a[:n * hop].reshape(n, hop) ** 2).mean(axis=1))
    return 20 * np.log10(r + 1e-9), hop / SR


def quick(a):
    out = []
    edge = int(.04 * SR)
    if peak_db(a[:edge]) > -45:
        out.append(f'starts abruptly: the first 40 ms peak at {peak_db(a[:edge]):.0f} dBFS (fade in, or start on silence)')
    if peak_db(a[-edge:]) > -45:
        out.append(f'ends abruptly: the last 40 ms peak at {peak_db(a[-edge:]):.0f} dBFS (fade out)')
    if peak_db(a) < -50:
        out.append('no sound found (silent?)')
    return out


def deep(a, model):
    import librosa
    out = []
    from faster_whisper.vad import get_speech_timestamps, VadOptions
    speech = get_speech_timestamps(a, VadOptions(min_silence_duration_ms=300, speech_pad_ms=0))
    if not speech:
        return ['no speech found: is there a voiceover?'], ''
    v0, v1 = speech[0]['start'] / SR, speech[-1]['end'] / SR
    segs, _ = model.transcribe(a, word_timestamps=True, language='en', vad_filter=True)
    words = [(w.word.strip(), w.start, w.end) for s in segs for w in s.words if any(c.isalnum() for c in w.word)]
    if len(words) < 4:
        return ['fewer than 4 words heard: is there a voiceover?'], ' '.join(w[0] for w in words)
    dur = len(a) / SR
    if v0 < .25:
        out.append(f'the voice starts at {v0:.2f} s: leave at least 0.25 s before the first word')
    if dur - v1 < .6:
        out.append(f'the voice ends {dur - v1:.2f} s from the end: leave at least 0.6 s after the last word')
    # the bed under the voice: between words it should sit well under the voice
    db, step = frames_db(a)
    inside = np.zeros(len(db), bool)
    for _, s0, s1 in words:
        inside[int(s0 / step):int(s1 / step) + 1] = True
    lo, hi = int(words[0][1] / step), int(words[-1][2] / step)
    gaps = ~inside[lo:hi]
    if gaps.sum() > 10:
        voice, bed = np.percentile(db[lo:hi][~gaps], 75), np.median(db[lo:hi][gaps])
        if voice - bed < 15:
            out.append(f'the bed between words is only {voice - bed:.0f} dB under the voice (aim for 18 dB or more)')
    span = v1 - v0
    wpm = len(words) / span * 60
    if not 120 <= wpm <= 175:
        out.append(f'pace {wpm:.0f} words a minute (aim for 120 to 175)')
    # syllables a second over each unbroken phrase of 8 or more syllables (a rough count from vowel groups)
    syl = lambda w: max(1, len(re.findall(r'[aeiouyáéíóú]+', w.lower())))
    run = [words[0]]
    for prev, w in zip(words, words[1:] + [('', 1e9, 1e9)]):
        if w[1] - prev[2] < .25:
            run.append(w)
            continue
        n = sum(syl(x[0]) for x in run)
        rate = n / max(.3, run[-1][2] - run[0][1])
        if n >= 8 and rate > 6.8:
            out.append(f'rushed at {run[0][1]:.1f} s: {rate:.1f} syllables a second ("{" ".join(x[0] for x in run)}")')
        run = [w]
    f0, _, _ = librosa.pyin(a, fmin=65, fmax=300, sr=SR, frame_length=1024, hop_length=320)
    f0 = f0[~np.isnan(f0)]
    if len(f0) > 50:
        st = 12 * np.log2(f0 / np.median(f0))
        rng = np.percentile(st, 95) - np.percentile(st, 5)
        if rng < 10:
            out.append(f'pitch moves over only {rng:.1f} semitones (natural takes measure about 13 to 17): it may read flat')
    return out, ' '.join(w[0] for w in words)


def main():
    files = [f for f in sys.argv[1:] if not f.startswith('--')]
    if not files:
        sys.exit(__doc__)
    model = None
    if '--deep' in sys.argv:
        from faster_whisper import WhisperModel
        model = WhisperModel('small', device='cpu', compute_type='int8')
    bad = 0
    for f in files:
        a = load(f)
        notes = quick(a)
        heard = None
        if model:
            more, heard = deep(a, model)
            notes += more
        print(f'{f}: ' + ('ok' if not notes else 'CHECK'))
        for n in notes:
            print('   ', n)
        if heard:
            print('    heard:', heard)
        bad += bool(notes)
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
