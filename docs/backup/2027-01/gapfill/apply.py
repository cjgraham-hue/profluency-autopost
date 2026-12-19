"""apply.py: put the January gap fill (19 Dec 2026) into the autopost clone: media, previews, pin, schedule.json and
platforms-2027-01.json. Existing items keep everything except the three story fixes, which get new media and a note."""
import json, shutil, subprocess, os
R = '/home/user/profluency-autopost'; G = '/home/user/work/gap'
plan = json.load(open('/mnt/project-files/campaigns/2027-01 gap fill/january-gaps-plan.json'))
SRC = 'Social plan 2027-01 gap fill, 19 Dec 2026 (the hub left these slots empty; Cameron approved in the thread)'

new_stories = [i for i in plan['items'] if i['format'] == 'story' and not i.get('skip')]
reel = next(i for i in plan['items'] if i['format'] == 'reel' and not i.get('skip'))
fixes = {'2027-01-22-1800-story': '2027-01-22-1800-story-v3.mp4', '2027-01-25-1800-story': '2027-01-25-1800-story-v2.mp4',
         '2027-01-29-1100-story': '2027-01-29-1100-story-v2.mp4'}

# media and previews
os.makedirs(f'{R}/docs/pins/2027-01', exist_ok=True)
# Each of these days already has an 18:00 sticker story on hold (16 Dec) under the plain id, so the new ones are "-b".
B = lambda sid: sid + '-b'
for st in new_stories:
    dst = f"{R}/docs/media/{B(st['id'])}.mp4"
    assert not os.path.exists(dst), dst
    shutil.copy(f"{G}/out/{st['id']}.mp4", dst)
for sid, m in fixes.items():
    assert not os.path.exists(f'{R}/docs/media/{m}'), m
    shutil.copy(f'{G}/out/{m}', f'{R}/docs/media/{m}')
rid = reel['schedule_id']
for f in (f'{rid}.mp4', f'{rid}-cover.jpg'):
    assert not os.path.exists(f'{R}/docs/media/{f}'), f
    shutil.copy(f'{G}/out/{f}', f'{R}/docs/media/{f}')
shutil.copy(f'{G}/out/{rid}-pin.jpg', f'{R}/docs/pins/2027-01/{rid}-pin.jpg')
for sid, media in [(B(s['id']), B(s['id']) + '.mp4') for s in new_stories] + list(fixes.items()):
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', '7.5', '-i', f'{R}/docs/media/{media}', '-frames:v', '1',
                    '-vf', 'scale=540:960', '-q:v', '4', f'{R}/docs/previews/2027-01/{sid}.jpg'], check=True)

# schedule.json
s = json.load(open(f'{R}/schedule.json'))
items = s['items']; have = {i['id'] for i in items}
for i in items:
    if i['id'] in fixes:
        i['media'] = fixes[i['id']]
        i['note'] = ((i.get('note') + '. ') if i.get('note') else '') + \
            'Words changed 19 Dec 2026 (Cameron approved): the remix changed or held this day\'s Reel, so the story now points at the Reel that posts'
for st in new_stories:
    assert B(st['id']) not in have and st['id'] in have, st['id']
    items.append({'id': B(st['id']), 'post_at': f"{st['date']}T{st['time']}:00+00:00", 'type': 'story_video',
                  'media': B(st['id']) + '.mp4', 'caption': '', 'first_comment': '', 'source': SRC,
                  'note': f"Plain story in place of the held sticker story {st['id']}"})
assert rid not in have
items.append({'id': rid, 'post_at': f"{reel['date']}T{reel['time']}:00+00:00", 'type': 'reel', 'media': rid + '.mp4',
              'cover': rid + '-cover.jpg', 'caption': reel['caption'], 'first_comment': '',
              'source': SRC + '; frame Reel like the 16 Dec remix, words with a soft bed, no voiceover. Replaces the held near-repeat 2027-01-22-1930-reel'})
items.sort(key=lambda i: i['post_at'])
with open(f'{R}/schedule.json', 'w') as f:
    json.dump(s, f, ensure_ascii=False, indent=1); f.write('\n')

# platforms-2027-01.json
pf = f'{R}/platforms/platforms-2027-01.json'
p = json.load(open(pf))
pin = plan['pins'][0]; short = plan['shorts'][0]
note = '19 Dec 2026 January gap fill: new frame Reel for Fri 22 Jan, replacing the held near-repeat.'
assert rid not in {x['id'] for x in p['pins']}
p['pins'].append({'id': rid, 'date': reel['date'], 'time': reel['time'], 'image': f'pins/2027-01/{rid}-pin.jpg',
                  'title': pin['title'], 'description': pin['description'], 'link': pin['link'], 'board': pin['board'],
                  'alt': pin['alt'], 'ai_label': False, 'status': 'to do', 'note': note})
p['shorts'].append({'id': rid, 'date': reel['date'], 'time': reel['time'], 'video': rid + '.mp4', 'title': short['title'],
                    'description': short['description'], 'altered_content': False, 'status': 'to do', 'note': note})
for k in ('pins', 'shorts'):
    p[k].sort(key=lambda x: (x['date'], x['time']))
with open(pf, 'w') as f:
    json.dump(p, f, ensure_ascii=False, indent=1); f.write('\n')
print('applied', len(new_stories), 'stories,', len(fixes), 'fixes, 1 Reel, 1 pin, 1 Short')
