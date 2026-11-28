# Paperboy index for the Edition page (not part of @fatherdoctor's kit; added 2026-11-28).
# Runs inside HA Core via shell_command.paperboy_index (packages/paperboy.yaml), every 5 minutes.
# Reads the current edition's slot from last-publish.txt and that slot's format and inspiration from log.md
# (Codex's line), and writes /config/www/eink/index.json atomically: {"time", "format", "inspiration"}.
# Writes nothing (keeps the old file) unless the current edition is OK, its log line is found and the content changed.
# Always exits 0 ("nothing to write yet" is normal), so Home Assistant doesn't log an error every 5 minutes.
import json, os, re, sys
from datetime import datetime
from zoneinfo import ZoneInfo

DIR = '/share/chatgpt/paperboy'
OUT = '/config/www/eink/index.json'

def clean(s):
    s = re.sub(r'[^\x20-\x7e -ɏ‘-”–—…]', '', s).strip()
    return s[:120]

def main():
    try:
        with open(os.path.join(DIR, 'last-publish.txt'), encoding='utf-8') as f:
            last = f.read()
    except OSError:
        print('index: no last-publish.txt yet'); return 0
    m = re.search(r'(\d{4}-\d{2}-\d{2}) (am|pm|h(?:0[02468]|1[02468]|2[02])) OK placed', last)
    if not m:
        print('index: no OK edition in last-publish.txt'); return 0
    day, ed = m.group(1), m.group(2)
    try:
        with open(os.path.join(DIR, 'log.md'), encoding='utf-8') as f:
            lines = f.read().splitlines()
    except OSError:
        lines = []
    fmt = insp = None
    for line in reversed(lines[-200:]):
        parts = [p.strip() for p in line.split('|')]
        if len(parts) >= 4 and parts[0].startswith(day) and parts[1] == ed:
            fmt, insp = clean(parts[2]), clean(parts[3]); break
    if not fmt:
        print('index: no log line for %s %s yet' % (day, ed)); return 0
    hour = int(ed[1:]) if ed.startswith('h') else (6 if ed == 'am' else 18)
    t = datetime(*map(int, day.split('-')), hour, 0, tzinfo=ZoneInfo('America/Chicago')).isoformat()
    doc = {'time': t, 'format': fmt, 'inspiration': insp}
    body = json.dumps(doc, ensure_ascii=False)
    try:
        with open(OUT, encoding='utf-8') as f:
            if f.read() == body:
                print('index: unchanged'); return 0
    except OSError:
        pass
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    tmp = OUT + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        f.write(body)
    os.replace(tmp, OUT)
    print('index: %s' % json.dumps(doc, ensure_ascii=False)); return 0

if __name__ == '__main__':
    sys.exit(main())
