# February 2027 voiceovers

The chosen ElevenLabs take for each Reel (voice Cameron pro, eleven_multilingual_v2), as it came from ElevenLabs.

The specs in ../explainer read `work/vo/<id>.wav`. That file is this take brought to -18 LUFS (two-pass loudnorm, linear), through a limiter at -6 dBFS, with 0.35 s of silence in front and 3 s after. To rebuild a Reel:

```
ffmpeg -i docs/backup/2027-02/voiceover/<id>.mp3 -af "loudnorm=I=-18:TP=-2:LRA=11,alimiter=limit=0.5:level=disabled,adelay=350:all=1,apad=pad_dur=3" -ar 44100 -ac 2 work/vo/<id>.wav
python3 tools/explainer/make.py docs/backup/2027-02/explainer/<id>.json work/explainer
```

Takes arrive at very different levels (speech from about -22 to -46 dBFS). Without the levelling step the final loudnorm lifts the pad up to the voice.
