// Frame-in-motion Reels (1080x1920, 30 fps): one picture moving slowly, the words arriving once and holding.
import { createRequire } from 'module'; import fs from 'fs'; import { spawn } from 'child_process';
const { chromium } = createRequire('/home/user/profluency-autopost/tools/explainer/render.mjs')('playwright');
const R = '/home/user/profluency-autopost', A = R + '/tools/explainer/assets', L = R + '/docs/backup/2027-01/Links';
const b64 = f => fs.readFileSync(f).toString('base64');
const font = (n, f, w) => `@font-face{font-family:${n};src:url(data:font/woff2;base64,${b64(A + '/fonts/' + f)}) format('woff2');font-weight:${w}}`;
const svg = fs.readFileSync(A + '/logos/ProFluency_icon_Charcoal.svg', 'utf8');
const ico = c => 'data:image/svg+xml;base64,' + Buffer.from(svg.replace('#252321', c)).toString('base64');
const TEX = { cream: `url(data:image/webp;base64,${b64(A + '/lit-cream-tall.webp')})`, peach: `url(data:image/jpeg;base64,${b64(L + '/lit-peach-tall.jpg')})` };
const BG = { cream: '#F3EEE6', peach: '#DE8566', charcoal: '#252321', teal: '#33897C' };
const [cfg, out, only, stillsOnly] = process.argv.slice(2); const items = JSON.parse(fs.readFileSync(cfg)).filter(i => !only || only === 'all' || i.id.includes(only));
const DUR = 15, FPS = 30;
const br = await chromium.launch(); const pg = await br.newPage({ viewport: { width: 1080, height: 1920 } });
for (const it of items) {
  const full = it.layout === 'full', bg = full ? 'charcoal' : it.bg, ink = (full || bg === 'charcoal' || bg === 'teal') ? '#F3EEE6' : '#252321';
  const acc = bg === 'charcoal' ? '#DE8566' : ink;
  const pic = `url(data:image/jpeg;base64,${b64(L + '/' + it.picture)})`;
  const words = it.line.replace(/\*(.+?)\*/g, '<b>$1</b>').split(' ').map((w, i) => `<span class=w style="--i:${i}">${w}</span>`).join(' ');
  const tex = TEX[bg] ? `<div style="position:absolute;inset:0;background:${TEX[bg]};background-size:cover;background-position:center calc(50% + var(--drift))"></div>` : `<div style="position:absolute;inset:0;background:radial-gradient(ellipse at 70% 20%,rgba(255,255,255,.07),transparent 60%)"></div>`;
  const picEl = full
    ? `<div style="position:absolute;inset:0;overflow:hidden"><div style="position:absolute;inset:0;background:${pic};background-size:cover;background-position:${it.pos || 'center'};transform:scale(var(--z));filter:brightness(.72)"></div></div><div style="position:absolute;left:0;right:0;top:0;height:1500px;background:linear-gradient(180deg,rgba(37,35,33,.55),rgba(37,35,33,.35) 55%,rgba(37,35,33,0))"></div>`
    : `${tex}<div style="position:absolute;left:90px;top:440px;width:500px;height:560px;border-radius:250px 250px 0 0;overflow:hidden"><div style="position:absolute;inset:0;background:${pic};background-size:cover;background-position:${it.pos || 'center'};transform:scale(var(--z))"></div></div>`;
  const top = full ? 470 : 1050;
  const html = `<html><head><style>${font('Lato', 'lato-latin-300.woff2', 300)}${font('Carlito', 'carlito-latin-700.woff2', 700)}${font('DMMono', 'dm-mono-latin-400.woff2', 400)}
  body{margin:0;width:1080px;height:1920px;background:${BG[bg]};color:${ink};position:relative;overflow:hidden;--z:1;--drift:0px;--t:0}
  .lab{position:absolute;left:90px;top:${full ? 380 : 360}px;font:400 25px DMMono;letter-spacing:.32em;text-transform:uppercase;color:${full ? '#F3EEE6' : acc};opacity:clamp(0,calc((var(--t) - .3) * 2),1)}
  .ico{position:absolute;right:170px;top:${full ? 360 : 340}px;width:46px;opacity:clamp(0,calc((var(--t) - .3) * 2),1)}
  .l{position:absolute;left:90px;right:170px;top:${top}px;font:300 ${full ? 76 : 62}px/1.18 Lato;letter-spacing:-.01em}
  .l b{font-family:Carlito;font-weight:700}
  .w{opacity:clamp(0,calc((var(--t) - .9 - var(--i) * .22) * 3),1)}
  .s{position:absolute;left:90px;right:200px;font:300 36px/1.4 Lato;opacity:clamp(0,calc((var(--t) - var(--st)) * 1.5),.88)}
  </style></head><body>${picEl}<div class=lab>${it.label}</div><img class=ico src="${ico(full || bg === 'charcoal' || bg === 'teal' ? '#F3EEE6' : (bg === 'peach' ? '#252321' : '#DE8566'))}"><div class=l>${words}</div><div class=s id=s style="--st:9">${it.sub}</div></body></html>`;
  await pg.setContent(html); await pg.evaluate(() => document.fonts.ready);
  const n = it.line.split(' ').length, st = 0.9 + n * .22 + .6;
  const lh = await pg.evaluate(() => document.querySelector('.l').getBoundingClientRect().bottom);
  await pg.evaluate(([st, lh]) => { const s = document.getElementById('s'); s.style.setProperty('--st', st); s.style.top = (lh + 36) + 'px'; }, [st, lh]);
  const set = t => pg.evaluate(([t, D]) => { const k = t / D, e = k * k * (3 - 2 * k); document.body.style.setProperty('--t', t); document.body.style.setProperty('--z', 1 + .06 * e); document.body.style.setProperty('--drift', (-40 * e) + 'px'); }, [t, DUR]);
  await set(DUR - .05); await pg.screenshot({ path: `${out}/${it.id}-reel-cover-v4.jpg`, type: 'jpeg', quality: 92 });
  if (stillsOnly) { console.log('still', it.id); continue; }
  const ff = spawn('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'image2pipe', '-framerate', String(FPS), '-c:v', 'mjpeg', '-i', '-', '-vf', 'noise=alls=5:allf=t,format=yuv420p', '-c:v', 'libx264', '-preset', 'medium', '-b:v', '9M', '-maxrate', '12M', '-bufsize', '18M', `${out}/${it.id}-silent.mp4`], { stdio: ['pipe', 'inherit', 'inherit'] });
  for (let f = 0; f < DUR * FPS; f++) { await set(f / FPS); const buf = await pg.screenshot({ type: 'jpeg', quality: 90 }); if (!ff.stdin.write(buf)) await new Promise(r => ff.stdin.once('drain', r)); }
  ff.stdin.end(); await new Promise(r => ff.on('close', r)); console.log('video', it.id);
}
await br.close();
