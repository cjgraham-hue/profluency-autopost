// Renders ProFluency Reel covers (1080x1920) from covers.json with Chromium.
import { createRequire } from 'module'; import fs from 'fs'; import path from 'path';
const { chromium } = createRequire('/home/user/profluency-autopost/tools/explainer/render.mjs')('playwright');
const R = '/home/user/profluency-autopost', A = R + '/tools/explainer/assets', L = R + '/docs/backup/2027-01/Links';
const b64 = f => fs.readFileSync(f).toString('base64');
const font = (n, f, w, s='normal') => `@font-face{font-family:${n};src:url(data:font/woff2;base64,${b64(A + '/fonts/' + f)}) format('woff2');font-weight:${w};font-style:${s}}`;
const icoDark = 'data:image/svg+xml;base64,' + b64(A + '/logos/ProFluency_icon_Charcoal.svg');
const icoLight = 'data:image/svg+xml;base64,' + Buffer.from(fs.readFileSync(A + '/logos/ProFluency_icon_Charcoal.svg', 'utf8').replace('#252321', '#F3EEE6')).toString('base64');
const BG = { cream: ['#F3EEE6', '#252321', 'lit-cream-tall.webp', A], peach: ['#DE8566', '#252321', 'lit-peach-tall.jpg', L], charcoal: ['#252321', '#F3EEE6'], teal: ['#33897C', '#F3EEE6'] };
const [cfg, out] = process.argv.slice(2); const items = JSON.parse(fs.readFileSync(cfg));
const br = await chromium.launch(); const pg = await br.newPage({ viewport: { width: 1080, height: 1920 } });
for (const it of items) {
  const [bg, ink, tex, dir] = BG[it.bg]; const dark = ink !== '#252321';
  const line = it.line.replace(/\*(.+?)\*/g, '<b>$1</b>');
  const texCss = tex ? `background-image:url(data:image/${tex.endsWith('webp') ? 'webp' : 'jpeg'};base64,${b64(dir + '/' + tex)});background-size:cover;` : `background-image:radial-gradient(ellipse at 70% 20%,rgba(255,255,255,.07),transparent 60%);`;
  const pic = it.picture ? `<div class=pic style="background-image:url(data:image/jpeg;base64,${b64(L + '/' + it.picture)});background-position:${it.pos || 'center'}"></div>` : '';
  const html = `<html><head><style>${font('Lato', 'lato-latin-300.woff2', 300)}${font('Carlito', 'carlito-latin-700.woff2', 700)}${font('DMMono', 'dm-mono-latin-400.woff2', 400)}
  body{margin:0;width:1080px;height:1920px;background:${bg};${texCss}color:${ink};position:relative;overflow:hidden}
  .lab{position:absolute;left:90px;top:${it.picture ? 360 : 400}px;font:400 25px DMMono;letter-spacing:.32em;text-transform:uppercase;color:${it.bg === 'charcoal' ? '#DE8566' : ink};opacity:.95}
  .ico{position:absolute;right:170px;top:${it.picture ? 340 : 380}px;width:46px}
  .pic{position:absolute;left:90px;top:440px;width:500px;height:560px;border-radius:250px 250px 0 0;background-size:cover}
  .line{position:absolute;left:90px;right:170px;top:${it.picture ? 1050 : 600}px;font:300 ${it.picture ? 62 : 74}px/1.18 Lato;letter-spacing:-.01em}
  .line b{font-family:Carlito;font-weight:700}
  .rule{position:absolute;left:90px;top:1150px;width:170px;height:3px;background:${ink}}
  .cta{position:absolute;left:90px;top:1200px;font:400 25px DMMono;letter-spacing:.32em;text-transform:uppercase}
  </style></head><body><div class=lab>${it.label}</div><img class=ico src="${dark ? icoLight : icoDark}">${pic}<div class=line>${line}</div>${it.picture ? '' : `<div class=rule></div><div class=cta>${it.cta || 'Tell us below ↓'}</div>`}</body></html>`;
  await pg.setContent(html); await pg.evaluate(() => document.fonts.ready);
  await pg.screenshot({ path: path.join(out, it.id + '-reel-cover-v4.jpg'), type: 'jpeg', quality: 92 });
  console.log(it.id);
}
await br.close();
