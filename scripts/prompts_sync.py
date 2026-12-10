#!/usr/bin/env python3
"""Copy the live prompt files into a separate private git repo and commit them with a reason (optional; issue #21).

Live prompt files get edited in place on the box. Without this, the only record is a .bak file: no history and
no reason. After every edit to a live file, run:

    python3 scripts/prompts_sync.py --reason "<who asked, what changed>"

It copies the listed files into a private git repo of yours, commits only those paths with the reason, and stops.
Nothing changed means no commit. It never pushes: push that repo the usual way, through its push guard. For an
hourly drift check:

    python3 scripts/prompts_sync.py --check      # exit 1 and a list when a live file differs; writes nothing

The target repo and the file list are a local setting (prompts_sync.json at this repo's root, git-ignored); see
prompts_sync.example.json. The target must be a separate private repo, never this public one: the kit files stay
out of here until the kit's owner agrees (AGENTS.md). The script refuses this repo as the target, but it cannot see
whether the target is private: that check is yours. Images, logs, household report files and household facts
(fields.md) are never copied, even when listed. A listed live file that is missing counts as drift. Standard library
only.
"""
import argparse
import filecmp
import json
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG = os.path.join(ROOT, 'prompts_sync.json')
# Household activity and household facts, not config: these stay local, whatever the list says.
REFUSED_EXT = ('.png', '.jpg', '.jpeg', '.gif', '.webp', '.bmp', '.log', '.bak')
REFUSED_NAMES = ('log.md', 'last-publish.txt', 'rotation.json', 'fields.md')


def load(path):
    """(live dir, target repo, dest dir inside it, file list) from the local config. Exits with a reason on a bad
    config."""
    try:
        with open(path, encoding='utf-8') as f:
            cfg = json.load(f)
        live, repo, dest, files = cfg['live'], cfg['repo'], cfg.get('dest', '.'), list(cfg['files'])
        repo = os.path.realpath(os.path.expanduser(repo))
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
        sys.exit('prompts_sync: bad or missing config %s (%s); copy prompts_sync.example.json' % (path, e))
    if repo == ROOT or repo.startswith(ROOT + os.sep):
        sys.exit('prompts_sync: repo must be a separate private repo, not this public one (AGENTS.md)')
    if not os.path.isdir(os.path.join(repo, '.git')):
        sys.exit('prompts_sync: repo %s is not a git repo' % repo)
    dest_abs = os.path.realpath(os.path.join(repo, dest))
    if dest_abs != repo and not dest_abs.startswith(repo + os.sep):
        sys.exit('prompts_sync: dest must be inside the target repo')
    for name in files:
        if refused(name):
            sys.exit('prompts_sync: refused list entry %r (a plain file name, not an image, log, report or '
                     'household facts)' % name)
    return live, repo, dest_abs, files


def refused(name):
    """True for anything that is not a plain file name, or that is an image, log, report or household facts."""
    if not isinstance(name, str):
        return True
    base = os.path.basename(name)
    return (name != base or base in ('', '.', '..')
            or base.lower().endswith(REFUSED_EXT) or base.lower() in REFUSED_NAMES)


def changed(live, dest, files):
    """(changed, missing): listed files whose live copy differs from the repo copy or has none yet, and listed files
    with no live copy (a missing file must not read as "no drift")."""
    out, missing = [], []
    for name in files:
        src, dst = os.path.join(live, name), os.path.join(dest, name)
        if not os.path.isfile(src):
            missing.append(name)
        elif not os.path.isfile(dst) or not filecmp.cmp(src, dst, shallow=False):
            out.append(name)
    return out, missing


def git(repo, *args):
    return subprocess.run(['git', '-C', repo, *args], check=True, capture_output=True, text=True)


def main(argv=None):
    ap = argparse.ArgumentParser(description='Sync live prompt files into the repo with a reason.')
    ap.add_argument('--reason', help='who asked and what changed (required to commit)')
    ap.add_argument('--check', action='store_true', help='report drift only; exit 1 if any; write nothing')
    ap.add_argument('--config', default=CONFIG, help='local file list (default: prompts_sync.json)')
    a = ap.parse_args(argv)
    live, repo, dest, files = load(a.config)
    diff, missing = changed(live, dest, files)
    if a.check:
        print('drift: ' + (', '.join(diff) if diff else 'none') + ('; missing live: ' + ', '.join(missing) if missing else ''))
        return 1 if diff or missing else 0
    if missing:
        print('prompts_sync: missing live files, not synced: ' + ', '.join(missing), file=sys.stderr)
    if not diff:
        print('nothing to commit')
        return 0
    if not (a.reason or '').strip():
        sys.exit('prompts_sync: --reason is required (who asked, what changed)')
    os.makedirs(dest, exist_ok=True)
    paths = []
    for name in diff:
        shutil.copyfile(os.path.join(live, name), os.path.join(dest, name))
        paths.append(os.path.relpath(os.path.join(dest, name), repo))
    try:
        git(repo, 'add', '--', *paths)  # only these paths; never `commit -a`
        git(repo, 'commit', '-q', '-m', 'prompts: %s\n\n%s' % (', '.join(diff), a.reason.strip()), '--', *paths)
    except subprocess.CalledProcessError as e:
        sys.exit('prompts_sync: git failed, files copied but not committed: %s' % (e.stderr or e).strip())
    print('committed: ' + ', '.join(diff))
    return 0


if __name__ == '__main__':
    sys.exit(main())
