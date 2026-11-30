#!/usr/bin/env python3
"""Checks that publish.py never posts one item twice when two runs overlap or one starts from an old checkout
(the 18:00 story of 30 Nov 2026 went out twice that way). Posts nothing: Instagram is replaced by a stand-in.
Run from the repo root: python3 tools/test_never_post_twice.py"""
import importlib.util, json, os, shutil, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def sh(cwd, *a): return subprocess.run(a, cwd=cwd, check=True, capture_output=True, text=True).stdout

def load(clone, posts):
    """publish.py from a clone, with Instagram replaced by a counter"""
    spec = importlib.util.spec_from_file_location(f'publish_{len(posts)}_{os.path.basename(clone)}', os.path.join(clone, 'publish.py'))
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    def fake_publish(it):
        posts.append(it['id']); return f'media-{len(posts)}'
    m.publish = fake_publish
    return m

def main():
    os.environ.update(SYNC_WITH_ORIGIN='1', STATE_BRANCH='main', IG_USER_ID='1', IG_ACCESS_TOKEN='x',
                      MEDIA_BASE_URL='https://example.invalid', WINDOW_HOURS='12')
    tmp = tempfile.mkdtemp()
    try:
        origin = os.path.join(tmp, 'origin.git'); seed = os.path.join(tmp, 'seed')
        sh(tmp, 'git', 'init', '-q', '--bare', '-b', 'main', origin)
        sh(tmp, 'git', 'init', '-q', '-b', 'main', seed)
        shutil.copy(os.path.join(ROOT, 'publish.py'), seed)
        items = [dict(id='story-a', post_at='2026-11-30T18:00:00+00:00', type='story_video', media='a.mp4', source='a'),
                 dict(id='story-b', post_at='2026-11-30T18:01:00+00:00', type='story_video', media='b.mp4', source='b')]
        json.dump({'items': items}, open(os.path.join(seed, 'schedule.json'), 'w'))
        json.dump({}, open(os.path.join(seed, 'posted.json'), 'w'))
        for c in (['config', 'user.email', 't@t'], ['config', 'user.name', 't'], ['add', '.'], ['commit', '-qm', 'seed'],
                  ['remote', 'add', 'origin', origin], ['push', '-q', 'origin', 'main']): sh(seed, 'git', *c)
        # two runs checked out the same commit, as the queued schedule run did on 30 Nov
        first, second = os.path.join(tmp, 'first'), os.path.join(tmp, 'second')
        for d in (first, second): sh(tmp, 'git', 'clone', '-q', origin, d)

        posts = []
        assert load(first, posts).main(['publish.py', '--now', '2026-11-30T18:20:00+00:00']) == 0
        assert posts == ['story-a', 'story-b'], posts
        on_github = json.loads(sh(tmp, 'git', '--git-dir', origin, 'show', 'main:posted.json'))
        assert set(on_github) == {'story-a', 'story-b'}, on_github

        # the second run starts from the old commit, whose posted.json is still empty
        assert json.load(open(os.path.join(second, 'posted.json'))) == {}
        assert load(second, posts).main(['publish.py', '--now', '2026-11-30T18:21:00+00:00']) == 0
        assert posts == ['story-a', 'story-b'], f'posted twice: {posts}'

        # --only refuses an item already posted
        assert load(second, posts).main(['publish.py', '--only', 'story-a']) == 1
        assert posts == ['story-a', 'story-b'], posts

        # GitHub can't be reached: nothing is posted
        third = os.path.join(tmp, 'third'); sh(tmp, 'git', 'clone', '-q', origin, third)
        items.append(dict(id='story-c', post_at='2026-11-30T18:02:00+00:00', type='story_video', media='c.mp4', source='c'))
        json.dump({'items': items}, open(os.path.join(third, 'schedule.json'), 'w'))
        sh(third, 'git', 'remote', 'set-url', 'origin', os.path.join(tmp, 'gone.git'))
        load(third, posts).main(['publish.py', '--now', '2026-11-30T18:22:00+00:00'])
        assert posts == ['story-a', 'story-b'], posts

        # merging records keeps both media ids when something did go out twice
        m = load(first, [])
        merged = m.merge_states({'x': dict(status='posted', media_id='1')}, {'x': dict(status='posted', media_id='2'), 'y': dict(status='missed')})
        assert merged['x']['media_id'] == '1' and merged['x']['also_posted'] == ['2'] and merged['y']['status'] == 'missed', merged
        print('OK: nothing was posted twice')
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

if __name__ == '__main__': sys.exit(main())
