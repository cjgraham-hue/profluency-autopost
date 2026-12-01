#!/usr/bin/env python3
"""Keeps the GitHub Pages site under GitHub's 1 GB limit by publishing only the videos that are due soon.

GitHub Pages publishes docs/ (main › /docs) with Jekyll, and docs/_config.yml tells Jekyll which files to leave out.
This script writes that list. Leaving a file out only changes the website: the file stays in this repo, untouched.

What is published:
  - every picture in docs/media (they are small, and the hub shows them for every post);
  - every video an Instagram item (schedule.json) or a YouTube Short still "to do" (platforms/*.json) uses on a
    UK date from BACK_DAYS ago to AHEAD_DAYS ahead;
  - any file not in the list, so new media from a merged pull request is online straight away.
What is left out: every other video, i.e. posted ones, ones a newer version replaced, and ones due later. A later
video goes back online by itself once its date is AHEAD_DAYS away. The list changes once a day as dates move on.

  python3 tools/pages_window.py                 print what would be left out; change nothing
  python3 tools/pages_window.py --write         write docs/_config.yml from this checkout's HEAD
  python3 tools/pages_window.py --push          (the workflow) work it out from GitHub's main and push
                                                docs/_config.yml if it changed, trying again if main moved on
  python3 tools/pages_window.py --check-online  check the website serves every published file still to post, and
                                                open an issue if one due in 48 hours is missing (4 times a day)
  --today 2026-12-24                            pretend it's another day (testing)

Runs from .github/workflows/pages-window.yml after every autopost run, on changes to the schedule, and on a timer.
It reads everything with git, so it works in a checkout without the media files (sparse, blob:none).
"""
import json, os, re, subprocess, sys, time, tempfile, datetime as dt
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LONDON = ZoneInfo('Europe/London')
BRANCH = 'main'
BACK_DAYS = 3      # a missed or late post can still go out (WINDOW_HOURS is 12) or be posted by hand with --only
AHEAD_DAYS = 8     # the list is refreshed many times a day, so this leaves a week of slack if refreshing stops
MIN_AHEAD_DAYS = 3 # if a heavy week would take the site over LIMIT_MB, publish fewer days ahead, but never under 3
LIMIT_MB = 850     # GitHub's limit is 1 GB; stay clear of it
CONFIG = 'docs/_config.yml'
VIDEO = re.compile(r'\.(mp4|mov|m4v)$', re.I)
SAFE_NAME = re.compile(r'^[A-Za-z0-9._ ()+,=@&-]+$')   # no glob or YAML special characters (else it is always published)

def git(*a, stdin=None, env=None):
    r = subprocess.run(['git', *a], cwd=HERE, input=stdin, capture_output=True, text=True,
                       env={**os.environ, **(env or {})})
    if r.returncode: raise RuntimeError(f"git {' '.join(a[:2])}: {r.stderr.strip()}")
    return r.stdout

def show_json(ref, path):
    return json.loads(git('show', f'{ref}:{path}'))

ALWAYS = 'always'   # an entry whose date can't be read: its files are always published

def uses(ref, problems):
    """video file -> the UK dates it is due on (Instagram items and Shorts still to do)"""
    out = {}
    def add(names, when):
        for name in names:
            if name: out.setdefault(name, set()).add(when)
    for it in show_json(ref, 'schedule.json')['items']:
        names = [it.get('media')] + list(it.get('slides') or []) + [it.get('cover')]
        try: add(names, dt.datetime.fromisoformat(it['post_at']).astimezone(LONDON).date())
        except Exception as e: add(names, ALWAYS); problems.append(f"schedule.json {it.get('id')}: {e}")
    for path in git('ls-tree', '--name-only', ref, 'platforms/').split():
        if not path.endswith('.json'): continue
        for s in show_json(ref, path).get('shorts', []):
            if s.get('video') and re.search(r'to do', s.get('status') or 'to do', re.I):
                try: add([s['video']], dt.date.fromisoformat(s['date']))
                except Exception as e: add([s['video']], ALWAYS); problems.append(f"{path} {s.get('id')}: {e}")
    return out

def sizes(ref):
    """docs/ path -> bytes, from GitHub's API (git would have to download every video to tell). {} if unavailable."""
    repo = os.environ.get('GITHUB_REPOSITORY')
    if not repo: return {}
    try:
        r = subprocess.run(['gh', 'api', f'repos/{repo}/git/trees/{ref}?recursive=1'], capture_output=True, text=True, timeout=120)
        t = json.loads(r.stdout)
        if t.get('truncated'): return {}
        return {e['path'][len('docs/'):]: e['size'] for e in t['tree'] if e['type'] == 'blob' and e['path'].startswith('docs/')}
    except Exception: return {}

def window(media, due, lo, hi):
    out = []
    for name in sorted(media):
        if '/' in name or not VIDEO.search(name) or not SAFE_NAME.match(name): continue
        if any(d == ALWAYS or lo <= d <= hi for d in due.get(name, ())): continue
        out.append(name)
    kept = [n for n in media if n not in set(out)]
    # Jekyll also leaves out any path that merely starts with a listed one, so never list a prefix of a kept file
    return [n for n in out if not any(k != n and k.startswith(n) for k in kept)]

def left_out(ref, today, problems):
    """(names to leave out, files in docs/media, first day, last day, published MB or None)"""
    media = [p[len('docs/media/'):] for p in git('ls-tree', '-r', '--name-only', ref, 'docs/media/').splitlines()]
    due = uses(ref, problems)
    size = sizes(ref)
    lo = today - dt.timedelta(days=BACK_DAYS)
    for ahead in range(AHEAD_DAYS, MIN_AHEAD_DAYS - 1, -1):     # a heavy week: publish fewer days ahead, down to 3
        hi = today + dt.timedelta(days=ahead)
        out = window(media, due, lo, hi)
        mb = None
        if size:
            gone = {'media/' + n for n in out}
            mb = sum(v for p, v in size.items() if p not in gone) / 1e6
            if mb > LIMIT_MB and ahead > MIN_AHEAD_DAYS: continue
            if mb > LIMIT_MB: problems.append(f'the site is still {mb:.0f} MB with only {ahead} days ahead published')
        return out, len(media), lo, hi, mb

def config_text(names, lo, hi):
    head = ('# Written by tools/pages_window.py: do not edit by hand.\n'
            '# GitHub Pages leaves these videos out of the website to stay under its 1 GB limit. They are all still in\n'
            f'# docs/media in this repo. Published: pictures, and videos due {lo:%a %d %b} to {hi:%a %d %b %Y} (UK).\n'
            '# A video goes back online by itself as its date comes near.\n')
    if not names: return head + 'exclude: []\n'
    return head + 'exclude:\n' + ''.join(f'  - "media/{n}"\n' for n in names)

def main(args):
    today = dt.date.fromisoformat(args[args.index('--today') + 1]) if '--today' in args else dt.datetime.now(LONDON).date()
    if '--check-online' in args: return check_online()
    problems = []
    if '--push' not in args:
        names, total, lo, hi, mb = left_out('HEAD', today, problems)
        print(f'{total} files in docs/media; leaving {len(names)} videos out of the website; publishing the rest '
              f'(pictures, and videos due {lo} to {hi}){f", {mb:.0f} MB" if mb else ""}.')
        if '--write' in args:
            open(os.path.join(HERE, CONFIG), 'w', encoding='utf-8').write(config_text(names, lo, hi)); print('Wrote', CONFIG)
        else:
            for n in names: print('  -', n)
        for p in problems: print('PROBLEM:', p)
        return 1 if problems else 0
    for attempt in range(6):
        problems.clear()
        git('fetch', '--quiet', '--depth=1', 'origin', BRANCH)
        tip = git('rev-parse', 'FETCH_HEAD').strip()
        names, total, lo, hi, mb = left_out(tip, today, problems)
        summary = f'{len(names)} of {total} files left out of the website (videos due {lo} to {hi} published{f", site {mb:.0f} MB" if mb else ""}).'
        text = config_text(names, lo, hi)
        with tempfile.TemporaryDirectory() as tmp:
            idx = {'GIT_INDEX_FILE': os.path.join(tmp, 'index')}
            git('read-tree', tip, env=idx)
            blob = git('hash-object', '-w', '--stdin', stdin=text).strip()
            git('update-index', '--add', '--cacheinfo', f'100644,{blob},{CONFIG}', env=idx)
            tree = git('write-tree', env=idx).strip()
        if tree == git('rev-parse', f'{tip}^{{tree}}').strip():
            print('No change:', summary); return finish(problems)
        who = {'GIT_AUTHOR_NAME': 'autopost', 'GIT_AUTHOR_EMAIL': 'autopost@users.noreply.github.com',
               'GIT_COMMITTER_NAME': 'autopost', 'GIT_COMMITTER_EMAIL': 'autopost@users.noreply.github.com'}
        commit = git('commit-tree', tree, '-p', tip, '-m', f'Pages: publish videos due {lo:%d %b} to {hi:%d %b}', env=who).strip()
        try: git('push', '--quiet', 'origin', f'{commit}:refs/heads/{BRANCH}')
        except RuntimeError as e:
            print(f'Push, attempt {attempt + 1}: {e}'); time.sleep(5 * (attempt + 1)); continue
        print(f'Pushed {commit[:7]}:', summary); return finish(problems)
    print('Could not push docs/_config.yml after 6 tries.'); return 1

def check_online():
    """Every file of every Instagram item not yet posted must answer on the website if docs/_config.yml publishes it,
    and every file due in the next 48 hours must be published. If anything due in 48 hours fails, open an issue
    (one at a time), so Cameron hears before the post fails. Prints the result for every file it checked."""
    import urllib.request, urllib.parse
    base = os.environ.get('MEDIA_BASE_URL') or 'https://cjgraham-hue.github.io/profluency-autopost/media'
    items = show_json('HEAD', 'schedule.json')['items']
    try: state = show_json('HEAD', 'posted.json')
    except Exception: state = {}
    try: listed = set(re.findall(r'"media/([^"]+)"', git('show', f'HEAD:{CONFIG}')))
    except RuntimeError: listed = set()
    now = dt.datetime.now(dt.timezone.utc); urgent, later, ok = [], [], 0
    for it in items:
        try: at = dt.datetime.fromisoformat(it['post_at'])
        except Exception: continue
        if it['id'] in state or it.get('hold') or at < now - dt.timedelta(hours=1): continue
        soon = at <= now + dt.timedelta(hours=48)
        for name in dict.fromkeys([it.get('media')] + list(it.get('slides') or []) + [it.get('cover')]):
            if not name: continue
            url = base.rstrip('/') + '/' + urllib.parse.quote(name)
            if name in listed:
                if soon: urgent.append(f'- {it["id"]} ({it["post_at"]}): {name} is left out of the website by {CONFIG}')
                continue
            try: urllib.request.urlopen(urllib.request.Request(url, method='HEAD'), timeout=30).close(); ok += 1
            except Exception as e: (urgent if soon else later).append(f'- {it["id"]} ({it["post_at"]}): {url} ({e})')
    print(f'Website check: {ok} published files answer; {len(urgent)} due in 48 hours missing; {len(later)} due later missing.')
    for line in urgent + later: print(line)
    if not urgent: return 0
    repo, title = os.environ.get('GITHUB_REPOSITORY'), 'Website: media due in the next 48 hours is offline'
    if repo:
        q = subprocess.run(['gh', 'api', f'repos/{repo}/issues?state=open&per_page=100', '--jq', f'.[] | select(.title == "{title}") | .number'],
                           capture_output=True, text=True).stdout.strip()
        if not q:
            body = ('These files are due to post within 48 hours but the GitHub Pages site does not serve them, so the posts '
                    'will fail. Check the latest "pages build and deployment" run in Actions, then run "Pages media window".\n\n'
                    + '\n'.join(urgent))
            subprocess.run(['gh', 'api', f'repos/{repo}/issues', '-f', f'title={title}', '-f', f'body={body}'], check=False)
    return 1

def finish(problems):
    for p in problems: print('::error::' + p)
    return 1 if problems else 0

if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
