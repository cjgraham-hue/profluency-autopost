// Renders an explainer spec to silent H.264 video (and stills) with Chromium and ffmpeg.
// usage: node tools/explainer/render.mjs <spec.json> <out dir> [--fps 30] [--only-stills]
// A reel spec renders <out>/<id>-picture.mp4 (no sound yet; make.py adds it) and the stills it lists.
// A carousel spec renders one looping <out>/<id>-<n>.mp4 per slide, with a silent track, and <id>-1.jpg.
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { createRequire } from 'node:module';

const { chromium } = createRequire(import.meta.url)('playwright');

const here = path.dirname(fileURLToPath(import.meta.url));
const [specPath, outDir, ...rest] = process.argv.slice(2);
if (!specPath || !outDir) { console.error('usage: node render.mjs <spec.json> <out dir>'); process.exit(2); }
const fps = rest.includes('--fps') ? Number(rest[rest.indexOf('--fps') + 1]) : 30;
const onlyStills = rest.includes('--only-stills');
const spec = JSON.parse(fs.readFileSync(specPath, 'utf8'));
fs.mkdirSync(outDir, { recursive: true });

// fine grain, fresh on every frame (the brand's "grain: 0.012" look), then H.264 as the build guide asks
const GRAIN = 'noise=c0s=7:c0f=t+u';
const ENC = ['-c:v', 'libx264', '-preset', 'medium', '-b:v', '9M', '-maxrate', '12M', '-bufsize', '18M', '-pix_fmt', 'yuv420p', '-r', String(fps), '-movflags', '+faststart'];

function ffmpeg(args) {
  const p = spawn('ffmpeg', ['-v', 'error', '-y', ...args], { stdio: ['pipe', 'inherit', 'inherit'] });
  const done = new Promise((res, rej) => p.on('close', c => c === 0 ? res() : rej(new Error('ffmpeg exited ' + c))));
  return { stdin: p.stdin, done };
}
async function write(stream, buf) { if (!stream.write(buf)) await new Promise(r => stream.once('drain', r)); }

// Every frame should carry a readable line (Cameron, 29 Nov 2026: about a third of the first pilot's frames were
// nearly empty cream). Allowed: the quick swap between two sections, up to MAX_GAP seconds.
const MAX_GAP = 0.4, MIN_WORDS = 3;   // a line: at least three readable words
const problems = [];
async function checkText(page, s, name) {
  const n = Math.round(s.duration * fps);
  let empty = 0, run = 0, worst = 0, worstAt = 0;
  for (let i = 0; i < n; i++) {
    const w = await page.evaluate(t => window.wordsOnScreen(t), i / fps);
    if (w < MIN_WORDS) { empty++; run++; if (run > worst) { worst = run; worstAt = (i - run + 1) / fps; } } else run = 0;
  }
  const line = `${name}: ${(100 * empty / n).toFixed(1)}% of frames with fewer than 3 words, longest gap ${(worst / fps).toFixed(2)} s at ${worstAt.toFixed(2)} s`;
  console.log('  text check ' + line);
  if (worst / fps > MAX_GAP) problems.push(line);
}

async function renderOne(page, s, videoOut, stills, silentTrack) {
  const ok = await page.evaluate(sp => window.build(sp), s);
  if (!ok) throw new Error('build failed');
  await checkText(page, s, path.basename(videoOut || s.id || 'spec'));
  const W = s.format === 'reel' ? 1080 : 1080, H = s.format === 'reel' ? 1920 : 1350;
  for (const st of stills || []) {
    await page.evaluate(t => window.frameAt(t), st.t);
    const png = await page.screenshot({ type: 'png', clip: { x: 0, y: 0, width: W, height: H } });
    const f = ffmpeg(['-f', 'png_pipe', '-i', '-', '-vf', 'noise=c0s=7:c0f=u', '-q:v', '2', path.join(outDir, st.name)]);
    f.stdin.end(png); await f.done;
  }
  if (onlyStills || !videoOut) return;
  const n = Math.round(s.duration * fps);
  const input = ['-f', 'image2pipe', '-framerate', String(fps), '-c:v', 'mjpeg', '-i', '-'];
  const audio = silentTrack ? ['-f', 'lavfi', '-i', 'anullsrc=r=48000:cl=stereo', '-shortest', '-c:a', 'aac', '-b:a', '128k'] : [];
  const f = ffmpeg([...input, ...audio, '-vf', GRAIN, ...ENC, videoOut]);
  for (let i = 0; i < n; i++) {
    await page.evaluate(t => window.frameAt(t), i / fps);
    const jpg = await page.screenshot({ type: 'jpeg', quality: 94, clip: { x: 0, y: 0, width: W, height: H } });
    await write(f.stdin, jpg);
    if (i % 150 === 0) process.stdout.write(`  ${path.basename(videoOut)} ${i}/${n}\n`);
  }
  f.stdin.end(); await f.done;
}

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 });
await page.goto('file://' + path.join(here, 'engine.html'));
if (spec.kind === 'carousel') {
  for (let i = 0; i < spec.slides.length; i++) {
    const s = Object.assign({ format: 'slide', brand: spec.brand, loop: true, duration: spec.slideDuration }, spec.slides[i]);
    if (i > 0) s.fadeAtLoop = true;
    const stills = i === 0 ? [{ t: 0, name: `${spec.id}-1.jpg` }] : [{ t: s.duration * .6, name: `${spec.id}-${i + 1}-still.jpg` }];
    await renderOne(page, s, path.join(outDir, `${spec.id}-${i + 1}.mp4`), stills, true);
  }
} else {
  await renderOne(page, Object.assign({ format: 'reel' }, spec), path.join(outDir, `${spec.id}-picture.mp4`), spec.stills, false);
}
await browser.close();
if (problems.length) { console.error('Frames without a line of text:\n  ' + problems.join('\n  ')); process.exit(3); }
