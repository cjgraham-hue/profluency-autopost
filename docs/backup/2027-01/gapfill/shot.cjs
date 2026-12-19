// shot.cjs shots.json outdir [ids]: background (opaque PNG) and words (transparent PNG) for each story.
const { chromium } = require('playwright'); const fs = require('fs');
(async () => {
  const [specf, out, only] = process.argv.slice(2);
  let specs = JSON.parse(fs.readFileSync(specf, 'utf8'));
  if (only) specs = specs.filter(s => only.split(',').includes(s.id));
  const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 });
  for (const s of specs) {
    if (s.bg) { await p.goto(s.bg, { waitUntil: 'load' }); await p.evaluate(() => document.fonts.ready); await p.screenshot({ path: `${out}/${s.id}-bg.png` }); }
    await p.goto(s.words, { waitUntil: 'load' }); await p.evaluate(() => document.fonts.ready);
    const wb = await p.evaluate(() => window.wordsBottom || null);
    await p.screenshot({ path: `${out}/${s.id}-words.png`, omitBackground: true });
    console.log(s.id, wb ? `words end at ${wb}px` : '');
  }
  await b.close();
})();
