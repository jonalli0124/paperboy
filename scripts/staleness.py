# Paperboy staleness check (ours, 2026-11-28). Runs inside HA Core via shell_command.paperboy_staleness.
# Exit 0 and print "OK ..." when fresh; exit 1 and print the problem when:
#  - /config/www/eink/current.png (the newest published edition) is older than 150 minutes, or
#  - the public index.json lags the local one by more than 15 minutes.
# The public base URL is read from public_url.txt next to this file (not in any git repo).
import json, os, sys, time, urllib.request
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
LOCAL_PNG = '/config/www/eink/current.png'
LOCAL_IDX = '/config/www/eink/index.json'

def main():
    problems = []
    try:
        age_min = (time.time() - os.path.getmtime(LOCAL_PNG)) / 60
    except OSError:
        print('STALE: no published edition at %s' % LOCAL_PNG); return 1
    if age_min > 150:
        problems.append('newest edition is %d min old (over 2 h 30 m): check the Codex Paperboy schedule' % age_min)
    try:
        base = open(os.path.join(HERE, 'public_url.txt')).read().strip().rstrip('/')
        req = urllib.request.Request(base + '/eink/index.json', headers={'User-Agent': 'ha-paperboy-staleness/1.0'})
        pub = json.load(urllib.request.urlopen(req, timeout=20))
        loc = json.load(open(LOCAL_IDX))
        lag = (datetime.fromisoformat(loc['time']) - datetime.fromisoformat(pub['time'])).total_seconds() / 60
        idx_age = (time.time() - os.path.getmtime(LOCAL_IDX)) / 60
        if lag > 0 and idx_age > 15:
            problems.append('public site shows %s but HA has %s (workbench eink-pull not copying)' % (pub['time'], loc['time']))
    except Exception as e:
        problems.append('public check failed: %s' % type(e).__name__)
    if problems:
        print('STALE: ' + '; '.join(problems)); return 1
    print('OK: newest edition %d min old; public matches' % age_min); return 0

if __name__ == '__main__':
    sys.exit(main())
