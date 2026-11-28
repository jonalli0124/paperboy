# Paperboy staleness check. Runs inside Home Assistant Core via shell_command.paperboy_staleness, every 15 minutes.
# Prints one line, "OK: ..." or "STALE: ...", and always exits 0 (a nonzero exit makes Home Assistant log an error;
# the automation branches on the text instead). STALE when:
#  - the newest published edition (/config/www/eink/current.png) is older than 150 minutes, or
#  - the public index.json names an older edition than the local one, and the local edition has been out for more
#    than 15 minutes (so the workbench pull has had time to copy it).
# The public base URL is read from public_url.txt next to this file (never committed). It must be https, and the
# whole check has a 30 s wall-clock deadline and reads at most 4096 bytes, so a slow server can't hold it past
# Home Assistant's 60 s shell_command limit.
import json
import os
import signal
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
LOCAL_PNG = '/config/www/eink/current.png'
LOCAL_IDX = '/config/www/eink/index.json'
URL_FILE = os.path.join(HERE, 'public_url.txt')
MAX_EDITION_AGE_MIN = 150
PUBLISH_GRACE_MIN = 15
DEADLINE_S = 30
MAX_BYTES = 4096
# Our own error texts; anything else from the remote side is reported by exception type only, because Home Assistant
# renders notification text as markdown and the server must not be able to put text there.
TOO_LARGE = 'public index.json too large'
OFF_HTTPS = 'redirect leaves https'
OWN_MESSAGES = {TOO_LARGE, OFF_HTTPS}


class Deadline(BaseException):
    """Raised by the SIGALRM handler; a BaseException so no `except Exception` can swallow it."""
    pass


class HttpsOnlyRedirects(urllib.request.HTTPRedirectHandler):
    """Follow a redirect only if it stays on https."""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if urllib.parse.urlsplit(newurl).scheme != 'https':
            raise ValueError(OFF_HTTPS)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def read_base_url(path):
    try:
        with open(path, encoding='utf-8') as f:
            base = f.read().strip()
    except OSError:
        base = ''
    if not base:
        return None, 'public_url.txt missing or empty'
    parts = urllib.parse.urlsplit(base)
    if parts.scheme != 'https' or not parts.hostname:
        return None, 'public_url.txt is not an https URL with a host'
    return base.rstrip('/'), None


def fetch_public_index(base, max_bytes=MAX_BYTES):
    opener = urllib.request.build_opener(HttpsOnlyRedirects)
    req = urllib.request.Request(base + '/eink/index.json', headers={'User-Agent': 'ha-paperboy-staleness/1.1'})
    with opener.open(req, timeout=10) as r:
        body = r.read(max_bytes + 1)
    if len(body) > max_bytes:
        raise ValueError(TOO_LARGE)
    return json.loads(body.decode('utf-8'))


def check(now=None, local_png=LOCAL_PNG, local_idx=LOCAL_IDX, url_file=URL_FILE, fetch=fetch_public_index):
    now = time.time() if now is None else now
    try:
        edition_age = (now - os.path.getmtime(local_png)) / 60
    except OSError:
        return 'STALE: no published edition yet (%s missing)' % local_png
    problems = []
    if edition_age > MAX_EDITION_AGE_MIN:
        problems.append('newest edition is %d min old (over 2 h 30 m): check the Codex Paperboy schedule' % edition_age)
    try:
        with open(local_idx, encoding='utf-8') as f:
            local = json.load(f)
    except (OSError, ValueError):
        local = None
        problems.append('local index.json missing or unreadable')
    base, err = read_base_url(url_file)
    if err:
        problems.append(err)
    elif local is not None:
        try:
            public = fetch(base)
            lag_min = (datetime.fromisoformat(local['time']) - datetime.fromisoformat(public['time'])).total_seconds() / 60
            if lag_min > 0 and edition_age > PUBLISH_GRACE_MIN:
                problems.append('public page shows %s but Home Assistant has %s (workbench eink-pull not copying)'
                                % (public['time'], local['time']))
        except Exception as e:  # any network or format problem counts as stale, said plainly
            reason = str(e) if str(e) in OWN_MESSAGES else type(e).__name__
            problems.append('public index.json could not be checked (%s)' % reason)
    if problems:
        return 'STALE: ' + '; '.join(problems)
    return 'OK: newest edition %d min old; public page matches' % edition_age


def _on_alarm(signum, frame):
    raise Deadline()


def main(deadline_s=DEADLINE_S):
    signal.signal(signal.SIGALRM, _on_alarm)
    signal.alarm(deadline_s)
    try:
        line = check()
    except Deadline:
        line = 'STALE: the check ran past its %d s deadline (public page slow or unreachable)' % deadline_s
    finally:
        signal.alarm(0)
    print(line)
    return 0


if __name__ == '__main__':
    sys.exit(main())
