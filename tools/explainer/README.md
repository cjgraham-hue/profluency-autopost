# Explainer Reels and moving carousels

A Reel format that teaches one idea in 30 to 60 seconds on the brand's cream, with no photo, and a carousel in the same style whose slides are short looping videos. The rules for when and how to use them are in the website repository's `docs/social-build.md` ("Reel option: the animated explainer" and "Carousel option: moving slides"). Everything here is free to run: no ElevenLabs or Canva credits.

## Files

- `engine.html`: the page that draws a frame at any time `t`. Layout (`reel` 1080 × 1920, `slide` 1080 × 1350), the word-by-word build, beat changes, the slow light and every drawing (`chips`, `doors`, `rooms`, `table`, `door`, and for slides `lag`, `reach`, `spark`, `metronome`, `nod`, `pause`, `doorway`).
- `render.mjs`: opens the engine in Chromium (Playwright), steps through the frames and pipes them to ffmpeg with fresh grain on every frame. H.264, 30 fps, 9 Mb/s, as the build guide asks.
- `make.py`: runs `render.mjs`, then makes the Reel's sound (the voiceover, a quiet pad made locally, a soft chime at each `chimes` time), normalises it to about -16 LUFS and muxes it.
- `specs/`: one JSON file per Reel or carousel.
- `assets/`: Lato 300, Carlito 700 and DM Mono, the doorway icon, the Dime Más logo and the cream leaf light, copied from the website repository's `public/`.

## Making one

From the root of this repository (needs node with Playwright, ffmpeg and numpy):

```
python3 tools/explainer/make.py tools/explainer/specs/2027-01-11-explainer.json work/explainer
python3 tools/check_media.py work/explainer/2027-01-11-1930-reel-explainer.mp4
```

A 45 second Reel takes about two minutes. `render.mjs` first counts the frames with fewer than three readable words and stops (exit 3) if any gap lasts more than 0.4 s, so there's always a line on screen. Then check the voice with `python3 tools/check_voice.py --deep <file>` (needs faster-whisper) and listen to it. Add `--only-stills` to `render.mjs` to see the listed stills in a second while you lay out a spec.

## A Reel spec

```json
{
  "id": "2027-01-11-1930-reel-explainer",
  "brand": "profluency",                      // or "dimemas": Dime Más logo, Spanish main line, "Inglés:" line
  "duration": 44.5,
  "voiceover": { "from": "docs/media/....mp4", "until": 29.0, "fade": 0.9 },   // any file with the voice in it
  "chimes": [30.0, 34.0],                     // seconds
  "stills": [ { "t": 9.9, "name": "...-cover.jpg" } ],
  "beats": [
    { "start": 0, "end": 10.4, "num": "01", "label": "A question",
      "main": { "text": "Which language do you *reach* for?", "at": [7.7, 8.0, 8.5, 8.8, 9.1] },
      "en":   { "text": "...", "at": [...] },     // Dime Más only: the English under the Spanish
      "diagram": { "type": "chips", "items": [ { "text": "A DIAGNOSIS", "at": 3.1 } ] } },
    { "start": 29.0, "num": "04", "label": "Three things to try",
      "list": { "allAt": 41.5, "items": [ { "text": "Ask which language they *count* in.", "at": 30.0 } ] } }
  ]
}
```

- `*word*` is the one bold word (Carlito 700).
- `at` gives each word's time in seconds. Take them from the voiceover: the pilots used faster-whisper's word timestamps, run locally (`pip install faster-whisper`, model `small`), which costs nothing. Without `at`, `from` and `to` spread the words evenly.
- A beat with no `end` runs to the end. Beats lift and fade over 0.25 s into the next, and each section's first three words arrive with it, even ahead of the voice.
- `lead` (carousel slides) is how many words are there from frame 0. The rest build in from `from` to `to`.
- `chimes` go only where nobody is speaking.

## A carousel spec

`"kind": "carousel"`, `"slideDuration"` and `"slides"`, each with one beat. Slide 1 is drawn with its words already in place (`"from": -1, "to": -1`) so its first frame is the grid still; later slides build their words in over the first two seconds and fade them in the last half second, so the loop is clean. It writes `<id>-1.mp4` to `<id>-8.mp4`, `<id>-1.jpg` (slide 1's still, for the grid and the pin) and a still of each later slide.

## The pilots (29 Nov 2026)

- `2027-01-11-explainer.json`: ProFluency, "Which language do you reach for?", the 11 Jan Reel's existing voiceover, 44.5 s.
- `2027-01-20-explainer.json`: Dime Más, "¿De dónde eres?", the 20 Jan Reel's existing voiceover, 37.5 s.
- `2027-01-explainer-carousel.json`: ProFluency, 8 moving slides from the 13 Jan topic (a table in a language you're still learning).

They aren't in `schedule.json`. Their files are in `docs/previews/explainer-pilot/` for review only.

## January 2027 (29 Nov 2026)

All 13 January Reels were rebuilt as explainers from their existing voiceovers (no credits): `docs/media/2027-01-*-1930-reel-v3.mp4`, specs in `docs/backup/2027-01/explainer/`. The covers stayed as they were, so the grid keeps its look. From February a month's specs go in `docs/backup/<YYYY-MM>/explainer/` too, so the month's pull request only changes `schedule.json`, `platforms/` and `docs/`. On 29 Nov 2026 `engine.html` stopped putting the space between words in its own box, which had left a wrapped line starting with a space, and `make.py` fades the sound in over 0.15 s, because a voiceover cut from a mixed Reel can start on its bed.
