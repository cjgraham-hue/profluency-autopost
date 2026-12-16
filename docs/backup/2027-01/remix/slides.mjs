// Brand-style still carousel slides (1080x1350) like December 2026's, from slides.json.
import { createRequire } from 'module'; import fs from 'fs';
const { chromium } = createRequire('/home/user/profluency-autopost/tools/explainer/render.mjs')('playwright');
const R = '/home/user/profluency-autopost', A = R + '/tools/explainer/assets', L = R + '/docs/backup/2027-01/Links';
const b64 = f => fs.readFileSync(f).toString('base64');
const font = (n, f, w) => `@font-face{font-family:${n};src:url(data:font/woff2;base64,${b64(A + '/fonts/' + f)}) format('woff2');font-weight:${w}}`;
const svg = fs.readFileSync(A + '/logos/ProFluency_icon_Charcoal.svg', 'utf8');
const ico = c => 'data:image/svg+xml;base64,' + Buffer.from(svg.replace('#252321', c)).toString('base64');
const cream = `url(data:image/webp;base64,${b64(A + '/lit-cream-tall.webp')})`, peach = `url(data:image/jpeg;base64,${b64(L + '/lit-peach-tall.jpg')})`;
const BG = { cream: ['#F3EEE6', cream, '#252321', '#DE8566'], peach: ['#DE8566', peach, '#252321', '#252321'], charcoal: ['#252321', cream, '#F3EEE6', '#DE8566'] };
const [cfg, out] = process.argv.slice(2); const cars = JSON.parse(fs.readFileSync(cfg));
const br = await chromium.launch(); const pg = await br.newPage({ viewport: { width: 1080, height: 1350 } });
for (const c of cars) for (const [k, s] of c.slides.entries()) {
  const [bg, tex, ink, acc] = BG[s.bg]; const pic = `url(data:image/jpeg;base64,${b64(L + '/' + c.picture)})`;
  const line = s.line.replace(/\*(.+?)\*/g, '<b>$1</b>');
  const texLayer = s.bg === 'charcoal' ? `<div style="position:absolute;inset:0;background:${tex};background-size:cover;mix-blend-mode:multiply;opacity:.35"></div>` : `<div style="position:absolute;inset:0;background:${tex};background-size:cover"></div>`;
  let body = '';
  if (s.type === 'photo') body = `<div class=l style="top:150px;font-size:66px">${line}</div><div style="position:absolute;left:0;right:0;bottom:14px;height:640px;background:${pic};background-size:cover;background-position:${c.pos || 'center 60%'}"></div>`;
  else if (s.type === 'arch') body = `<div style="position:absolute;left:96px;top:150px;width:420px;height:470px;border-radius:210px 210px 0 0;background:${pic};background-size:cover;background-position:${s.pos || 'center'}"></div><div class=l style="top:690px;font-size:56px">${line}</div>${s.sub ? `<div class=s style="top:${s.subTop || 850}px">${s.sub}</div>` : ''}`;
  else if (s.type === 'word') body = `<div class=l style="top:${s.top || 470}px;font:700 120px/1 Carlito">${s.line}</div><div class=s style="top:${(s.top || 470) + 160}px;max-width:620px">${s.sub}</div>`;
  else body = `<div class=l style="top:${s.top || 400}px;font-size:${s.size || 64}px">${line}</div>${s.sub ? `<div class=s style="top:${s.subTop || 700}px">${s.sub}</div>` : ''}`;
  const html = `<html><head><style>${font('Lato', 'lato-latin-300.woff2', 300)}${font('Carlito', 'carlito-latin-700.woff2', 700)}${font('DMMono', 'dm-mono-latin-400.woff2', 400)}
  body{margin:0;width:1080px;height:1350px;background:${bg};color:${ink};position:relative;overflow:hidden}
  .lab{position:absolute;left:96px;top:72px;font:400 22px DMMono;letter-spacing:.3em;text-transform:uppercase;color:${acc}}
  .ico{position:absolute;right:96px;top:58px;width:40px}
  .l{position:absolute;left:96px;right:170px;font-family:Lato;font-weight:300;line-height:1.16;letter-spacing:-.01em}.l b{font-family:Carlito;font-weight:700}
  .s{position:absolute;left:96px;right:200px;font:300 32px/1.35 Lato;opacity:.85}
  .strip{position:absolute;left:0;right:0;bottom:0;height:14px;background:${s.bg === 'peach' ? '#252321' : '#DE8566'}}
  </style></head><body>${texLayer}<div class=lab>${c.label}</div><img class=ico src="${ico(s.bg === 'peach' ? '#252321' : '#DE8566')}">${body}<div class=strip></div></body></html>`;
  await pg.setContent(html); await pg.evaluate(() => document.fonts.ready);
  await pg.screenshot({ path: `${out}/${c.id}-v2-${k + 1}.jpg`, type: 'jpeg', quality: 92 });
}
await br.close(); console.log('done');
