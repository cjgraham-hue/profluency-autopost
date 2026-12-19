# January 2027 gap fill (19 Dec 2026)

The hub redrafted January on 16 Dec (after the 11:00 and sticker stories were held) and the weeks of 18 and 25 Jan
came back empty when its API limit hit. Cameron approved the hand-written fill in the thread on 19 Dec 2026.

- 8 plain stories at 18:00 (19, 21, 23, 24, 26, 28, 30, 31 Jan), ids ending `-b` because each day's held sticker
  story keeps the plain id. Brand paper with the leaf light, or a Film grade library photo (Cafe 05, Dusk 01,
  already graded, not graded again), darkened evenly with a soft top gradient. 8 s, slow zoom, words fade in, silent track.
- 3 live stories with new words on the same picture (22, 25 and 29 Jan 18:00), because the remix changed or held
  the Reels they pointed at: `-v3` / `-v2` media.
- Fri 22 Jan 19:30 frame Reel `2027-01-22-1930-reel-b` (Talking 12 in the doorway arch on Cream, 15 s, soft F add9
  bed like the remix, -16 LUFS), its cover, pin and Short. The held near-repeat Reel keeps its id and stays held.
- Left out by Cameron's choice: Tue 19 and 26 Jan carousels, Wed 20 and 27 Jan 19:30 Reels.

Sources here: `build_stories.py` (words and layouts), `shot.cjs` (Playwright layers), `make_video.py` (8 s videos),
`reelframes.mjs` + `reel.json` (the Reel, from the remix renderer), `bed.py` (the sound bed), `apply.py` (schedule and
platforms). No IDML for these: the words are in the HTML sources above.
