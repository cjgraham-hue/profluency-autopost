#!/usr/bin/env python3
"""ProFluency autopost: publishes the month's stories, carousels and Reels to @profluencyuk at the planned times.
Runs every 15 minutes (GitHub Actions, or cron on your computer); each run posts whatever is due and not yet
posted. Python 3.9+, standard library only.

Settings (environment variables)
  IG_USER_ID        your Instagram account's ID (from the API setup)
  IG_ACCESS_TOKEN   a long-lived Instagram access token (lasts 60 days)
  MEDIA_BASE_URL    where the files in docs/media are public, e.g. https://cameron.github.io/profluency-autopost/media
  GRAPH_VERSION     optional, default v23.0
  WINDOW_HOURS      optional, default 3: a post more than this late is skipped (and reported) rather than posted

Usage
  python3 publish.py --check          check the token, the account and that the media links work; posts nothing
  python3 publish.py --dry-run        show what would be posted now; posts nothing
  python3 publish.py                  post everything that is due
  python3 publish.py --only ID        post one item now (e.g. a test), whatever its time
  python3 publish.py --list           the whole schedule, with what's been posted
  python3 publish.py --save           save posted.json and pause.json to GitHub as they are here (the workflow's last step)

Schedule items can carry "follow_up": a note emailed to Cameron (as a GitHub issue) once the item has been posted,
e.g. a sticker to add by downloading the story and posting it again. Items with "manual" are not posted at all;
they are emailed at their time instead. Items with "hold" are not posted or emailed: they stay in the schedule,
with the reason, until the line is removed.

A carousel ("type": "carousel") lists its 2 to 10 files in "slides", in order; "media" is the first slide.
Hashtags go at the end of the caption. No first comment is posted (from 29 Oct 2026).

Staying clear of Instagram's automation checks (added 21 Oct 2026, after the account was flagged):
  - each post goes out up to 12 minutes after its planned time, a different amount for each post, so the timing
    is never exactly on the clock;
  - if Meta blocks access ("API access blocked", a restricted or checkpointed account, suspected spam or a dead
    token), the run stops at once, writes pause.json and emails once. Nothing is tried again until you've sorted it
    in the Instagram app and run the workflow with "check", which resumes posting when the account answers.
"""
import json, os, sys, time, hashlib, subprocess, tempfile, urllib.request, urllib.parse, urllib.error, datetime as dt
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
SCHEDULE = json.load(open(os.path.join(HERE, 'schedule.json'), encoding='utf-8'))
STATE_FILE = os.path.join(HERE, 'posted.json')
PAUSE_FILE = os.path.join(HERE, 'pause.json')
LONDON = ZoneInfo('Europe/London')
VERSION = os.environ.get('GRAPH_VERSION', 'v23.0')
API = f'https://graph.instagram.com/{VERSION}'
WINDOW = dt.timedelta(hours=float(os.environ.get('WINDOW_HOURS', '3')))
SYNC = os.environ.get('SYNC_WITH_ORIGIN') == '1'
BRANCH = os.environ.get('STATE_BRANCH', 'main')
PAUSE_TOUCHED = False      # this run wrote or removed pause.json, so GitHub's copy should follow it

def env(name):
    v = os.environ.get(name, '').strip()
    if not v: sys.exit(f'Missing setting: {name}. See README.md.')
    return v

class ApiError(RuntimeError):
    def __init__(self, method, path, http, code, subcode, msg):
        super().__init__(f'{method} {path}: {http} {msg}')
        self.http, self.code, self.subcode, self.msg = http, code, subcode, msg

def is_block(e):
    """Meta has stopped this app or account: retrying only makes it look more like a bot."""
    if not isinstance(e, ApiError): return False
    m = (e.msg or '').lower()
    return (e.code == 190 or e.subcode in (2207050, 2207051) or 'blocked' in m or 'restricted' in m
            or 'checkpoint' in m or 'suspicious' in m or 'spam' in m)

def call(method, path, **params):
    params['access_token'] = env('IG_ACCESS_TOKEN')
    data = urllib.parse.urlencode(params).encode()
    url = f'{API}/{path}'
    if method == 'GET': req = urllib.request.Request(url + '?' + data.decode())
    else: req = urllib.request.Request(url, data=data, method='POST')
    try:
        with urllib.request.urlopen(req, timeout=60) as r: return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        body = e.read().decode(errors='replace')
        try: err = json.loads(body).get('error', {})
        except ValueError: err = {}
        if not isinstance(err, dict): err = {}
        raise ApiError(method, path, e.code, err.get('code'), err.get('error_subcode'), err.get('message', body)) from None

def media_url(name): return env('MEDIA_BASE_URL').rstrip('/') + '/' + urllib.parse.quote(name)

def load_state():
    try: return json.load(open(STATE_FILE, encoding='utf-8'))
    except (OSError, ValueError): return {}
def save_state(s): json.dump(s, open(STATE_FILE, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

def git(*args, stdin=None, env=None):
    r = subprocess.run(['git', '-C', HERE, *args], input=stdin, capture_output=True, text=True, timeout=120,
                       env=dict(os.environ, **(env or {})))
    if r.returncode: raise RuntimeError(f'git {args[0]} failed: {(r.stderr or r.stdout).strip()[:300]}')
    return r.stdout

def origin_state():
    """posted.json as it is on GitHub this moment (FETCH_HEAD is left on that commit). Raises if it can't be read."""
    git('fetch', '--quiet', '--no-tags', '--depth=1', 'origin', BRANCH)
    try: return json.loads(git('show', 'FETCH_HEAD:posted.json'))
    except ValueError: raise RuntimeError('posted.json on GitHub is not valid JSON') from None

def merge_states(remote, local):
    """everything in either; where both have an item, GitHub's record stands unless only ours says it was posted.
    If both say posted with different media ids (it went out twice), the second id is kept under also_posted."""
    merged = {k: dict(v) for k, v in remote.items()}
    for k, v in local.items():
        r = merged.get(k)
        if r is None or (v.get('status') == 'posted' and r.get('status') != 'posted'): merged[k] = dict(v)
        elif v.get('status') == r.get('status') == 'posted' and v.get('media_id') and v['media_id'] != r.get('media_id'):
            extra = r.setdefault('also_posted', [])
            if v['media_id'] not in extra: extra.append(v['media_id'])
    return merged

def push_state(state, message):
    """Save posted.json (and pause.json, if this run changed it) to GitHub now, on top of whatever is there, and
    bring this checkout up to that commit. Tries again if something else pushed in between. Raises if it can't."""
    for attempt in range(6):
        remote = origin_state(); tip = git('rev-parse', 'FETCH_HEAD').strip()
        merged = merge_states(remote, state)
        with tempfile.TemporaryDirectory() as tmp:
            idx = {'GIT_INDEX_FILE': os.path.join(tmp, 'index')}
            git('read-tree', tip, env=idx)
            blob = git('hash-object', '-w', '--stdin', stdin=json.dumps(merged, ensure_ascii=False, indent=1)).strip()
            git('update-index', '--add', '--cacheinfo', f'100644,{blob},posted.json', env=idx)
            if PAUSE_TOUCHED:
                if os.path.exists(PAUSE_FILE):
                    pb = git('hash-object', '-w', PAUSE_FILE).strip()
                    git('update-index', '--add', '--cacheinfo', f'100644,{pb},pause.json', env=idx)
                else: git('update-index', '--force-remove', 'pause.json', env=idx)
            tree = git('write-tree', env=idx).strip()
        if tree == git('rev-parse', f'{tip}^{{tree}}').strip(): commit = tip      # nothing new to save
        else:
            who = {'GIT_AUTHOR_NAME': 'autopost', 'GIT_AUTHOR_EMAIL': 'autopost@users.noreply.github.com',
                   'GIT_COMMITTER_NAME': 'autopost', 'GIT_COMMITTER_EMAIL': 'autopost@users.noreply.github.com'}
            commit = git('commit-tree', tree, '-p', tip, '-m', message, env=who).strip()
            try: git('push', '--quiet', 'origin', f'{commit}:refs/heads/{BRANCH}')
            except RuntimeError as e:
                print(f'Saving to GitHub, attempt {attempt + 1}: {e}'); time.sleep(5 * (attempt + 1)); continue
        git('reset', '--quiet', '--hard', commit)        # this checkout now matches GitHub, records included
        state.clear(); state.update(merged); save_state(state)
        return
    raise RuntimeError('could not save posted.json to GitHub after 6 tries')

def load_pause():
    try: return json.load(open(PAUSE_FILE, encoding='utf-8'))
    except (OSError, ValueError): return None
def save_pause(p):
    global PAUSE_TOUCHED; PAUSE_TOUCHED = True
    json.dump(p, open(PAUSE_FILE, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
def clear_pause():
    global PAUSE_TOUCHED
    if os.path.exists(PAUSE_FILE): os.remove(PAUSE_FILE); PAUSE_TOUCHED = True; return True
    return False

def stamp(): return dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%MZ')

def already_posted(item_id, state):
    """Right before posting: is it already recorded on GitHub? Merges GitHub's records into state.
    Returns None when GitHub can't be checked, so the caller posts nothing rather than risk a second copy."""
    if not SYNC: return item_id in state
    try: remote = origin_state()
    except Exception as e: print('Could not read posted.json from GitHub, so nothing is posted this run:', e); return None
    merged = merge_states(remote, state); state.clear(); state.update(merged)
    return item_id in state

def offset(it):
    """0 to 12 minutes after the planned time, fixed for each post, so posts never land exactly on the clock."""
    return dt.timedelta(seconds=int(hashlib.sha256(it['id'].encode()).hexdigest(), 16) % 721)

def files(it):
    """every file an item posts: its media, a carousel's slides and a Reel's cover"""
    return list(dict.fromkeys([it['media']] + it.get('slides', []) + ([it['cover']] if it.get('cover') else [])))

def wait_ready(container, kind):
    """videos take a while to process; images are usually ready at once"""
    limit = time.time() + (15 * 60 if kind in ('reel', 'story_video') else 120)
    while True:
        st = call('GET', container, fields='status_code,status').get('status_code')
        if st in ('FINISHED', 'PUBLISHED'): return
        if st in ('ERROR', 'EXPIRED'): raise RuntimeError(f'Instagram could not process the file (status {st})')
        if time.time() > limit: raise RuntimeError('Instagram is still processing the file after the time limit')
        time.sleep(8)

def publish(it):
    ig = env('IG_USER_ID'); kind = it['type']
    p = {}
    if kind == 'post': p = dict(image_url=media_url(it['media']), caption=it['caption'])
    elif kind == 'reel':
        p = dict(media_type='REELS', video_url=media_url(it['media']), caption=it['caption'], share_to_feed='true')
        if it.get('cover'): p['cover_url'] = media_url(it['cover'])
    elif kind == 'story_image': p = dict(media_type='STORIES', image_url=media_url(it['media']))
    elif kind == 'story_video': p = dict(media_type='STORIES', video_url=media_url(it['media']))
    elif kind == 'carousel':
        children = []
        for name in it['slides']:
            video = name.lower().endswith('.mp4')
            child = call('POST', f'{ig}/media', is_carousel_item='true',
                         **(dict(media_type='VIDEO', video_url=media_url(name)) if video else dict(image_url=media_url(name))))['id']
            wait_ready(child, 'reel' if video else 'post')
            children.append(child)
        p = dict(media_type='CAROUSEL', children=','.join(children), caption=it['caption'])
    else: raise RuntimeError(f'unknown type {kind}')
    container = call('POST', f'{ig}/media', **p)['id']
    wait_ready(container, kind)
    for attempt in range(5):          # "Media ID is not available": Instagram isn't ready to publish yet, so wait and ask again
        try: media_id = call('POST', f'{ig}/media_publish', creation_id=container)['id']; break
        except ApiError as e:
            if attempt == 4 or not (e.subcode == 2207027 or 'not available' in (e.msg or '').lower() or 'not ready' in (e.msg or '').lower()): raise
            time.sleep(20)
    return media_id

def now_london(arg=None):
    return dt.datetime.fromisoformat(arg).astimezone(LONDON) if arg else dt.datetime.now(LONDON)

def main(argv):
    args = argv[1:]; state = load_state()
    items = SCHEDULE['items']; by_id = {i['id']: i for i in items}
    report = []          # lines for the run summary (and a GitHub issue when something needs you)

    if '--list' in args:
        for i in items:
            s = state.get(i['id'], {}).get('status', 'on hold' if i.get('hold') else 'by hand' if 'manual' in i else 'waiting')
            print(f"{i['post_at'][:16].replace('T', ' ')}  {i['type']:<12} {s:<10} {i['id']}")
        return 0

    if '--save' in args:          # safety net after a run: anything not yet on GitHub goes there now
        global PAUSE_TOUCHED; PAUSE_TOUCHED = True
        push_state(state, f'Posted {stamp()}'); return 0

    if '--check' in args:
        try: me = call('GET', 'me', fields='user_id,username,account_type')
        except ApiError as e:
            print('Instagram refused the check:', e)
            if is_block(e): print('Meta is still blocking access. Check the Instagram app for a notice, then run "check" again.')
            return 1
        print('Account:', me.get('username'), '| type:', me.get('account_type'), '| id:', me.get('user_id'))
        if str(me.get('user_id')) != env('IG_USER_ID'): print('WARNING: IG_USER_ID does not match this token\'s account', me.get('user_id'))
        if me.get('account_type') not in ('BUSINESS',): print('WARNING: Stories can only be published by the API on a Business account.')
        lim = call('GET', f"{env('IG_USER_ID')}/content_publishing_limit", fields='quota_usage,config')
        print('Publishing allowance:', json.dumps(lim.get('data', lim)))
        bad = 0
        for i in items:
            if i['id'] in state or i.get('hold'): continue      # done (its file may have been removed by the weekly cleanup) or on hold
            if i['type'] == 'carousel' and not 2 <= len(i.get('slides', [])) <= 10: bad += 1; print('A carousel needs 2 to 10 slides:', i['id'])
            if i.get('first_comment'): print('First comments are no longer posted, so move these hashtags into the caption:', i['id'])
            for name in files(i):
                try:
                    with urllib.request.urlopen(urllib.request.Request(media_url(name), method='HEAD'), timeout=30) as r:
                        ct = r.headers.get('Content-Type', '')
                        if not (ct.startswith('image/') or ct.startswith('video/')): bad += 1; print('Not an image/video:', name, ct)
                except Exception as e: bad += 1; print('Media link not reachable:', media_url(name), e)
        print(f'{len(items)} items in the schedule; media links checked, {bad} problem(s).')
        if clear_pause():
            print('The account answered, so posting has resumed (pause.json removed).')
            if SYNC: push_state(state, f'Posting resumed {stamp()}')
        return 1 if bad else 0

    if '--only' in args:
        it = by_id[args[args.index('--only') + 1]]
        done = already_posted(it['id'], state)
        if done is None: return 1
        if done and '--again' not in args:
            print(it['id'], 'is already recorded as', state[it['id']].get('status'), '- add --again to post it once more.'); return 1
        mid = publish(it)
        state[it['id']] = dict(status='posted', media_id=mid, at=now_london().isoformat()); save_state(state)
        print('Posted', it['id'], mid)
        if SYNC: push_state(state, f'Posted {stamp()}')
        return 0

    dry = '--dry-run' in args or os.environ.get('DRY_RUN') == '1'
    now = now_london(args[args.index('--now') + 1] if '--now' in args else None)
    paused = load_pause()
    if paused: print(f"Posting is paused since {paused.get('since', '?')[:16]}: {paused.get('reason', '')}. Run the workflow with \"check\" to resume.")
    for it in items:
        if it['id'] in state or it.get('hold'): continue
        at = dt.datetime.fromisoformat(it['post_at'])
        if at + offset(it) > now: continue
        late = now - at
        if 'manual' in it:
            report.append(f"- **{at.strftime('%a %d %b %H:%M')}** · {it['source']}: {it['manual']}")
            if not dry: state[it['id']] = dict(status='by hand', at=now.isoformat())
            continue
        if late > WINDOW:
            report.append(f"- **Missed** {at.strftime('%a %d %b %H:%M')} · {it['source']} ({int(late.total_seconds() // 60)} min late, not posted). Post it by hand or run publish.py --only {it['id']}.")
            if not dry: state[it['id']] = dict(status='missed', at=now.isoformat())
            continue
        if paused: continue            # waits; once resumed it posts if still within the window, otherwise it's reported as missed
        if dry: print('Would post', it['id'], it['type'], media_url(it['media']) if os.environ.get('MEDIA_BASE_URL') else it['media']); continue
        done = already_posted(it['id'], state)
        if done is None: break                     # GitHub can't be checked: post nothing, the next run tries again
        if done: print('Already posted by another run:', it['id']); continue
        try:
            mid = publish(it)
            state[it['id']] = dict(status='posted', media_id=mid, at=now.isoformat()); save_state(state)
            print('Posted', it['id'], mid)
            if SYNC:
                try: push_state(state, f'Posted {stamp()}')
                except Exception as e:
                    report.append(f"- **Posted but not recorded** {it['source']} (Instagram media {mid}): saving posted.json to GitHub failed ({e}). "
                                  f"Add it to posted.json by hand before the next run, or it may be posted again.")
                    print('FAILED to record', it['id'], e); break
            if it.get('follow_up'): report.append(f"- **Posted** {at.strftime('%a %d %b %H:%M')} · {it['source']}. Follow-up, if you want it: {it['follow_up']}")
        except Exception as e:
            print('FAILED', it['id'], e)
            if is_block(e) and not paused:
                paused = dict(since=now.isoformat(), reason=str(e), item=it['id'])
                save_pause(paused)
                report.append(f"- **Posting paused.** Instagram refused {it['source']} ({e}). Meta has blocked this app's access to the account, "
                              "so nothing more will be tried (retrying only looks more like a bot). Open the Instagram app and clear any notice "
                              "(\"confirm it's you\", Settings › Account Status). Then run Actions › Instagram autopost › Run workflow with \"check\": "
                              f"if the account answers, posting resumes on the next run. Anything more than {WINDOW.total_seconds() / 3600:g} hours late by then is reported as missed.")
                break
            report.append(f"- **Failed** {it['source']} ({e}). It will be tried again on the next run until {(at + WINDOW).strftime('%H:%M')}.")
    if not dry:
        save_state(state)
        if SYNC:
            try: push_state(state, f'Posted {stamp()}')
            except Exception as e: report.append(f'- **Not saved**: posted.json could not be saved to GitHub ({e}).')
    if report:
        text = 'Instagram autopost update for @cjgraham-hue:\n\n' + '\n'.join(report) + '\n'
        print(text)
        out = os.environ.get('REPORT_FILE')
        if out: open(out, 'w', encoding='utf-8').write(text)
    return 0

if __name__ == '__main__':
    sys.exit(main(sys.argv))
