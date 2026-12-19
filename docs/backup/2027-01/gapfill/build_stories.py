"""January 2027 gap fill stories (19 Dec 2026). Writes pages/<id>-bg.html and pages/<id>-words.html, and shots.json.
Layouts follow the December 2026 brand-master stories: P = brand paper with the leaf light (cream, peach, charcoal),
R = full-bleed library photo, evenly darkened with a soft top gradient. F = a fix of a live January story: its own
background (first frames of the live video), new words in the January build's type, at the same place."""
import json, os, re
from urllib.parse import quote
from PIL import Image
import numpy as np

G = '/home/user/work/gap'; A = G + '/assets/'
u = lambda p: 'file://' + quote(p)
CH, CR, PE = '#252321', '#F3EEE6', '#DE8566'

def bold(s):
    return re.sub(r'\*(.+?)\*', r'<b>\1</b>', s).replace("'", '\u2019')

STORIES = [
    # id, kind, colour or photo, label, line, sub
    ('2027-01-19-1800-story', 'P', 'cream', "Monday's word", 'Who makes a room feel *gezellig* for you?', 'Dutch, for the easy warmth of good company.'),
    ('2027-01-21-1800-story', 'P', 'charcoal', 'Mixed Signals', 'Sunday lunch in Bavaria, and everyone is *staring* at Robin.', 'Episode 3 is on the feed now.'),
    ('2027-01-23-1800-story', 'R', 'pics/cafe05.jpg', 'For the host', "Hosting someone who's still learning your *language*?", "Three small things to try are in this morning's post."),
    ('2027-01-24-1800-story', 'P', 'peach', 'The Monday letter', 'One question in your inbox, every *Monday*.', 'Free to join at profluency.co.uk'),
    ('2027-01-26-1800-story', 'P', 'cream', "Last night's question", 'Some families talk over each other. Others wait their *turn*.', 'Which kind of table did you grow up at?'),
    ('2027-01-28-1800-story', 'P', 'charcoal', 'Mixed Signals', 'Why is there cloth hanging outside in the *rain*?', "Robin's in Ireland. Episode 4 is on the feed now."),
    ('2027-01-30-1800-story', 'P', 'peach', "This morning's post", 'When did a new place first feel a little more *yours*?', 'Five small conversations that get you there.'),
    ('2027-01-31-1800-story', 'R', 'pics/dusk01.jpg', "St Brigid's Eve", 'Tonight, in parts of Ireland, a strip of cloth goes out for *Brigid*.', 'Blessed overnight, the old belief goes, and kept as a cure.'),
]
# Fixes of live stories: (id, new media name, background png, label, line, sub, label_top, ink, panel_top)
FIXES = [
    ('2027-01-22-1800-story', '2027-01-22-1800-story-v3', 'bg/2027-01-22-1800-story-v2.png', 'Tonight, 19:30', 'The night a joke in another language finally *lands*.', 'On the feed at 19:30.', 1180, 'light', None),
    ('2027-01-25-1800-story', '2027-01-25-1800-story-v2', 'bg/2027-01-25-1800-story.png', 'Tonight, 19:30', "Tonight, a question about your family's *table*.", 'On the feed at 19:30.', 1180, 'light', None),
    ('2027-01-29-1100-story', '2027-01-29-1100-story-v2', 'bg/2027-01-29-1100-story.png', 'Tonight, 19:30', 'Tonight, a word from *Wales*.', 'On the feed at 19:30.', 1010, 'dark', 900),
]

PHOTO_POS = {'2027-01-23-1800-story': 'center bottom/auto 120%'}
FONTS = f"""@font-face{{font-family:LatoL;src:url('{u(A+'lato-latin-300.woff2')}')}}
@font-face{{font-family:CarB;src:url('{u(A+'carlito-latin-700.woff2')}')}}
@font-face{{font-family:Mono;src:url('{u(A+'dm-mono-latin-400.woff2')}')}}
*{{margin:0;padding:0;box-sizing:border-box}} html,body{{width:1080px;height:1920px;overflow:hidden}} body{{position:relative}}"""

CSS = FONTS + """
.lab{position:absolute;left:96px;top:300px;font:400 23px/38px Mono;letter-spacing:.24em;text-transform:uppercase}
.icon{position:absolute;right:96px;top:294px;width:60px}
.w{position:absolute;left:96px;right:150px;top:440px}
h1{font-family:LatoL;font-weight:300;letter-spacing:-.005em;text-wrap:balance} h1 b{font-family:CarB;font-weight:700}
.sub{font:300 36px/50px LatoL;margin-top:30px;text-wrap:balance}
"""
FIT = """<script>
const w=document.querySelector('.w'),h=w.querySelector('h1'),lim=+w.dataset.lim;let fs=+h.dataset.fs;
function set(){h.style.fontSize=fs+'px';h.style.lineHeight=Math.round(fs*1.14)+'px';}
set(); while(w.offsetTop+w.offsetHeight>lim && fs>52){fs-=4;set();}
window.wordsBottom=w.offsetTop+w.offsetHeight;
</script>"""

def fsz(line):
    n = len(re.sub(r'\*', '', line))
    return 104 if n <= 16 else 88 if n <= 30 else 76 if n <= 50 else 68 if n <= 75 else 62

def dk(p):
    g = np.asarray(Image.open(p).convert('L').resize((270, 480)), dtype=np.float32) / 255
    return float(np.clip(1 - 1.1 * (g[62:250].mean() - 0.36), 0.70, 1.0))

def story_pages(sid, kind, src, lab, line, sub):
    if kind == 'P':
        col = src
        bg = f'<div style="position:absolute;inset:0;background:url(\'{u(A+"lit-"+col+"-tall.webp")}\') center/cover"></div>'
        base = CH if col == 'charcoal' else CR
        lim = 1500
    else:
        col = 'photo'; p = G + '/' + src
        d = dk(p)
        pos = PHOTO_POS.get(sid, 'center 45%/cover')
        bg = (f'<div style="position:absolute;inset:0;background:url(\'{u(p)}\') {pos}"></div>'
              f'<div style="position:absolute;inset:0;background:rgba(0,0,0,{1-d:.3f})"></div>'
              f'<div style="position:absolute;left:0;right:0;top:0;height:1400px;background:linear-gradient(rgba(20,18,16,.76),rgba(20,18,16,.6) 40%,rgba(20,18,16,.3) 70%,rgba(20,18,16,0))"></div>')
        base = CH; lim = 1060
    txt = CR if col in ('charcoal', 'photo') else CH
    labc = {'charcoal': PE, 'photo': CR, 'cream': '#8C847B', 'peach': '#6E4535'}[col]
    icon = {'cream': 'ProFluency_icon_Peach.svg', 'peach': 'ProFluency_icon_Charcoal.svg'}.get(col, 'ProFluency_icon_Cream_reversed.svg')
    lo = {'cream': .62, 'peach': .7}.get(col, .78)
    words = (f'<div class="lab" style="color:{labc}">{bold(lab)}</div><img class="icon" src="{u(A+icon)}">'
             f'<div class="w" data-lim="{lim}" style="color:{txt}"><h1 data-fs="{fsz(line)}">{bold(line)}</h1>'
             f'<div class="sub" style="opacity:{lo+.1:.2f}">{bold(sub)}</div></div>')
    bgh = f'<!doctype html><html><head><meta charset="utf-8"><style>{CSS}</style></head><body style="background:{base}">{bg}</body></html>'
    wh = f'<!doctype html><html><head><meta charset="utf-8"><style>{CSS}</style></head><body style="background:transparent">{words}{FIT}</body></html>'
    return bgh, wh

FIX_CSS = FONTS + """
.lab{position:absolute;left:91px;font:400 24px/39px Mono;letter-spacing:.26em;text-transform:uppercase}
.w{position:absolute;left:91px;right:150px}
h1{font:300 62px/74px LatoL;letter-spacing:-.005em;text-wrap:balance} h1 b{font-family:CarB;font-weight:700}
.sub{font:300 32px/44px LatoL;margin-top:26px}
"""
def fix_words(lab, line, sub, top, ink):
    txt, labc, so = (CR, CR, .85) if ink == 'light' else ('#2A231C', '#433A2F', .85)
    return (f'<!doctype html><html><head><meta charset="utf-8"><style>{FIX_CSS}</style></head><body style="background:transparent">'
            f'<div class="lab" style="top:{top}px;color:{labc}">{bold(lab)}</div>'
            f'<div class="w" style="top:{top+70}px;color:{txt}"><h1>{bold(line)}</h1><div class="sub" style="opacity:{so}">{bold(sub)}</div></div>'
            f'</body></html>')

shots = []
for sid, kind, src, lab, line, sub in STORIES:
    b, w = story_pages(sid, kind, src, lab, line, sub)
    open(f'{G}/pages/{sid}-bg.html', 'w').write(b); open(f'{G}/pages/{sid}-words.html', 'w').write(w)
    shots.append(dict(id=sid, bg=u(f'{G}/pages/{sid}-bg.html'), words=u(f'{G}/pages/{sid}-words.html')))
for sid, media, bgp, lab, line, sub, top, ink, panel in FIXES:
    open(f'{G}/pages/{media}-words.html', 'w').write(fix_words(lab, line, sub, top, ink))
    shots.append(dict(id=media, bg=None, words=u(f'{G}/pages/{media}-words.html')))
json.dump(shots, open(f'{G}/shots.json', 'w'), indent=1)
json.dump({'stories': STORIES, 'fixes': FIXES}, open(f'{G}/spec.json', 'w'), indent=1, ensure_ascii=False)
print(len(shots), 'pages')
