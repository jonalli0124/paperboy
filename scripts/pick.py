#!/usr/bin/env python3
"""Paperboy rotation deck: picks the format and the inspiration (or world) for one edition so every style comes up
before any repeats. Ours (2026-11-29), not part of @fatherdoctor's kit. Stdlib only.

    python3 pick.py --date 2026-11-29 --slot h02 [--holiday "Thanksgiving"] [--state rotation.json] [--menu menu.md]
    python3 pick.py --record --date 2026-11-29 --slot h02 --subjects "seagull, pie, tuba"   (after the edition)
    python3 pick.py --check-menu                                                            (parse only, print counts)
    add --world-every 0 to any of these for no world editions (the menu then needs no Worlds section)

Prints one JSON object: {"kind": "world"|"inspiration"|"holiday", "format": ..., "format_line": ..., "composition_notes":
..., "style_notes": ..., "avoid_subjects": [...], ...}, or {"error": ...} with a non-zero exit, after which the run uses
the menu's fallback rules. fields.md entries are applied by the starter prompt BEFORE calling this.
Rules:
- Decks (formats, inspirations, worlds) are shuffled and dealt without repeats; a deck reshuffles only when empty, and a
  fresh deck never starts with the item dealt last.
- Every 4th edition is a WORLD edition (3 non-world editions, then a world), and the same world never runs twice on
  one date. If every world already ran that date, the slot gets an inspiration and the world stays due.
  --world-every N changes the 4; 0 turns worlds off: the Worlds section is not read (it may be missing) and every
  edition is an inspiration or a holiday edition. The world state (count, decks, dates) is kept as it was.
- --holiday (passed on every slot of a holiday): the first slot that date and every 3rd after it is a holiday edition
  (rotating among the seasonal inspirations that match the name; with no match, the holiday name itself is the
  inspiration). The other slots that date are normal deck picks carrying "holiday_note". Holiday editions use no
  inspiration card from the deck.
- The menu is the source: items added to menu.md join the remaining deck, removed ones drop out. The menu parser is
  strict: a missing or empty section or a malformed line is an error, so the fallback runs rather than a silent mis-pick.
- Favourites (menu lines marked "[favourite]") are dealt twice per deck cycle, never back to back.
- Variety: "avoid_subjects" lists the subject kinds of the last 6 editions; the run records its own with --record.
- State: read and written under an flock on rotation.json.lock, written atomically (mkstemp in the same folder, fsync,
  rename). A missing or invalid state (any field of the wrong shape) starts fresh decks and says so in "note".
"""
import argparse
import json
import os
import random
import re
import sys
import tempfile
from contextlib import contextmanager

HERE = os.path.dirname(os.path.abspath(__file__))
WORLD_EVERY = 4
HOLIDAY_EVERY = 3
RECENT_EDITIONS = 6
FAV = '[favourite]'
SLOT_RE = r'h(?:0[02468]|1[02468]|2[02])|am|pm'
BULLET = re.compile(r'^\s*[-*]\s+(\S.*)$')
LABEL = re.compile(r'^\s*(?:\*\*|__)?(Format|Composition notes)(?:\*\*|__)?\s*:\s*(?:\*\*|__)?\s*(.*)$', re.I)


class MenuError(ValueError):
    pass


# ---------------------------------------------------------------- menu

def _sections(text, level):
    """Split on every heading of exactly `level` hashes: [(title, body)]. Text before the first heading is dropped."""
    out = []
    parts = re.split(r'^%s (?!#)(.*)$' % ('#' * level), text, flags=re.M)
    for i in range(1, len(parts), 2):
        out.append((parts[i].strip(), parts[i + 1]))
    return out


def _section(secs, prefix):
    hits = [b for t, b in secs if t.lower().startswith(prefix)]
    if len(hits) != 1:
        raise MenuError('menu needs exactly one "## %s..." section (found %d)' % (prefix.title(), len(hits)))
    return hits[0]


def _bullets(body, where):
    """Bullet items ('-' or '*', any indent), joining indented continuation lines. Prose is allowed only before the
    first bullet; unindented prose after it is malformed."""
    items, started = [], False
    for line in body.splitlines():
        if not line.strip():
            continue
        m = BULLET.match(line)
        if m:
            items.append(m.group(1).strip())
            started = True
        elif started and line[:1] in (' ', '\t'):
            items[-1] += ' ' + line.strip()
        elif started:
            raise MenuError('%s: line is not a bullet: %r' % (where, line.strip()[:60]))
    return items


def parse_menu(text, world_every=WORLD_EVERY):
    """Returns (formats, inspirations, seasonal, worlds, favourites). Raises MenuError on anything unexpected.
    With world_every 0 the Worlds section is not read and worlds is empty."""
    secs = _sections(text, 2)
    formats = {}
    for name, body in _sections(_section(secs, 'formats'), 3):
        if name.lower().startswith('inset ads'):
            continue
        fav = FAV in name
        name = name.replace(FAV, '').strip()
        fields, cur = {}, None
        for line in body.splitlines():
            m = LABEL.match(line)
            if m:
                cur = m.group(1).lower()
                fields[cur] = m.group(2).strip()
            elif cur and line.strip():
                fields[cur] += ' ' + line.strip()
        if not fields.get('format') or not fields.get('composition notes'):
            raise MenuError('format "%s" needs a "Format:" and a "Composition notes:" line' % name)
        formats[name] = {'format_line': ' '.join(fields['format'].replace('**', '').split()),
                         'composition_notes': ' '.join(fields['composition notes'].replace('**', '').split()),
                         'favourite': fav}
    if not formats:
        raise MenuError('the Formats section has no formats')

    inspirations, seasonal = [], []
    subs = _sections(_section(secs, 'inspirations'), 3)
    if not subs:
        raise MenuError('the Inspirations section has no "### " groups')
    for title, body in subs:
        items = _bullets(body, 'Inspirations / ' + title)
        if not items:
            raise MenuError('inspiration group "%s" is empty' % title)
        t = title.lower()
        (seasonal if 'season' in t or 'holiday' in t else inspirations).extend(items)
    if not inspirations:
        raise MenuError('no non-seasonal inspirations')

    worlds = _parse_worlds(secs) if world_every else {}
    favs = {n for n, f in formats.items() if f['favourite']}
    favs |= {x.replace(FAV, '').strip() for x in inspirations + list(worlds) if FAV in x}
    inspirations = [x.replace(FAV, '').strip() for x in inspirations]
    worlds = {k.replace(FAV, '').strip(): v.replace(FAV, '').strip() for k, v in worlds.items()}
    return formats, inspirations, seasonal, worlds, favs


def _parse_worlds(secs):
    worlds = {}
    for item in _bullets(_section(secs, 'worlds'), 'Worlds'):
        m = re.match(r'^([^:]{2,80}?):\s+(\S.*)$', item)
        if not m:
            raise MenuError('world line must be "Name: description": %r' % item[:60])
        worlds[m.group(1).strip()] = '%s: %s' % (m.group(1).strip(), m.group(2).strip())
    if not worlds:
        raise MenuError('the Worlds section has no worlds')
    return worlds


# ---------------------------------------------------------------- state

def fresh_state():
    return {'version': 2, 'decks': {'formats': [], 'inspirations': [], 'worlds': []},
            'dealt': {'formats': [], 'inspirations': [], 'worlds': []}, 'last': {},
            'since_world': 0, 'worlds_by_date': {}, 'holidays_by_date': {}, 'recent_subjects': []}


def _strs(x):
    return isinstance(x, list) and all(isinstance(i, str) for i in x)


def valid_state(st):
    keys = ('formats', 'inspirations', 'worlds')
    try:
        return (isinstance(st, dict)
                and isinstance(st.get('decks'), dict) and all(_strs(st['decks'].get(k)) for k in keys)
                and isinstance(st.get('dealt'), dict) and all(_strs(st['dealt'].get(k)) for k in keys)
                and isinstance(st.get('last'), dict) and all(isinstance(v, str) for v in st['last'].values())
                and type(st.get('since_world')) is int and st['since_world'] >= 0
                and isinstance(st.get('worlds_by_date'), dict) and all(_strs(v) for v in st['worlds_by_date'].values())
                and isinstance(st.get('holidays_by_date'), dict)
                and all(type(v) is int for v in st['holidays_by_date'].values())
                and isinstance(st.get('recent_subjects'), list)
                and all(isinstance(e, dict) and _strs(e.get('kinds')) for e in st['recent_subjects']))
    except Exception:
        return False


def load_state(path):
    try:
        with open(path, encoding='utf-8') as f:
            st = json.load(f)
    except FileNotFoundError:
        return fresh_state(), 'no state file: fresh decks'
    except Exception:
        return fresh_state(), 'state file unreadable: fresh decks'
    if not valid_state(st):
        return fresh_state(), 'state file invalid: fresh decks'
    return st, None


def save_state(path, st):
    fd, tmp = tempfile.mkstemp(prefix='.rotation-', suffix='.tmp', dir=os.path.dirname(os.path.abspath(path)))
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            json.dump(st, f, indent=1, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)                                     # atomic on the same filesystem
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


@contextmanager
def state_lock(path):
    """Serialise runs on the state file; works without locking where fcntl or the lock file is unavailable."""
    try:
        import fcntl
        f = open(path + '.lock', 'a')
    except Exception:
        yield
        return
    try:
        fcntl.flock(f, fcntl.LOCK_EX)
        yield
    finally:
        f.close()


# ---------------------------------------------------------------- dealing

def _spread(deck, prev=None):
    """Reorder (keeping the shuffle where possible) so no card follows the same card, starting from `prev`, the card
    dealt last: no back-to-back favourites, and a new cycle never opens with the card that closed the last one."""
    pool, out = list(deck), []
    while pool:
        counts = {x: pool.count(x) for x in pool}
        heavy = [x for x in pool if x != prev and counts[x] * 2 > len(pool)]
        nxt = heavy[0] if heavy else next((x for x in pool if x != prev), pool[0])
        pool.remove(nxt)
        out.append(nxt)
        prev = nxt
    return out


def deal(st, key, names, rng, favourites=frozenset(), skip=()):
    """Next item from a deck (reshuffled only when empty); items in `skip` are passed over but stay in the deck.
    Returns None if every item is in `skip`."""
    deck = [x for x in st['decks'][key] if x in names]           # drop items no longer in the menu
    known = set(deck) | set(st['dealt'][key])
    new = [x for x in names if x not in known]                   # items added to the menu join the remaining deck
    new += [x for x in new if x in favourites]                   # favourites twice per cycle
    rng.shuffle(new)
    deck = _spread(deck + new, st['last'].get(key))
    for attempt in range(2):
        for i, x in enumerate(deck):
            if x not in skip:
                deck.pop(i)
                st['decks'][key] = deck
                st['dealt'][key].append(x)
                st['last'][key] = x
                return x
        if attempt:
            break
        # every remaining card is skipped (or the deck is empty): start a new cycle; skipped cards keep their place
        full = list(names) + [x for x in names if x in favourites]
        rng.shuffle(full)
        deck = _spread(deck + [x for x in full if x not in deck], st['last'].get(key))
        st['dealt'][key] = []
    st['decks'][key] = deck
    return None


def slot_index(slot):
    return int(slot[1:]) // 2 if slot.startswith('h') else (0 if slot == 'am' else 6)


def pick(date, slot, holiday=None, state_path=None, menu_path=None, rng=None, world_every=WORLD_EVERY):
    rng = rng or random.Random()
    state_path = state_path or os.path.join(HERE, 'rotation.json')
    menu_path = menu_path or os.path.join(HERE, 'menu.md')
    with open(menu_path, encoding='utf-8') as f:
        formats, inspirations, seasonal, worlds, favs = parse_menu(f.read(), world_every)
    with state_lock(state_path):
        st, note = load_state(state_path)
        if world_every:                                             # off: the world history stays as it was
            st['worlds_by_date'] = {date: st['worlds_by_date'][date]} if date in st['worlds_by_date'] else {}
        st['holidays_by_date'] = {date: st['holidays_by_date'][date]} if date in st['holidays_by_date'] else {}
        res = {'date': date, 'slot': slot}
        kind = None
        if holiday:
            n = st['holidays_by_date'].get(date, 0)                 # editions so far on this holiday date
            st['holidays_by_date'][date] = n + 1
            if n % HOLIDAY_EVERY == 0:
                words = [w for w in re.findall(r'[a-z]+', holiday.lower()) if len(w) >= 3
                         and w not in ('day', 'the', 'and', 'eve', 'national')]
                match = [s for s in seasonal if any(re.search(r'\b%s' % re.escape(w), s.lower()) for w in words)]
                insp = match[(n // HOLIDAY_EVERY) % len(match)] if match else holiday.strip()[:80]
                kind = 'holiday'
                res.update(kind=kind, holiday=holiday, inspiration=insp, style_notes=insp)
            else:
                res['holiday_note'] = 'Today is %s; a small nod to it is welcome.' % holiday.strip()[:80]
        if kind is None and world_every and st['since_world'] >= world_every - 1:
            used_today = st['worlds_by_date'].get(date, [])
            w = deal(st, 'worlds', list(worlds), rng, favs, skip=set(used_today))
            if w is not None:
                st['worlds_by_date'][date] = used_today + [w]
                st['since_world'] = 0
                kind = 'world'
                res.update(kind=kind, world=w, style_notes=worlds[w])
            # else: every world already ran today; an inspiration now, the world stays due
        if kind is None:
            if world_every:                                         # off: the world count stays as it was
                st['since_world'] = min(st['since_world'] + 1, world_every - 1)
            ins = deal(st, 'inspirations', inspirations, rng, favs)
            kind = 'inspiration'
            res.update(kind=kind, inspiration=ins, style_notes=ins)
        fmt = deal(st, 'formats', list(formats), rng, favs)
        res.update(format=fmt, format_line=formats[fmt]['format_line'],
                   composition_notes=formats[fmt]['composition_notes'])
        res['avoid_subjects'] = sorted({k for e in st['recent_subjects'][-RECENT_EDITIONS:] for k in e['kinds']})
        if note:
            res['note'] = note
        save_state(state_path, st)
    return res


def record(date, slot, subjects, state_path=None):
    """After an edition: remember the kinds of subject it used (e.g. "seagull, pie, tuba") for the variety rule."""
    state_path = state_path or os.path.join(HERE, 'rotation.json')
    with state_lock(state_path):
        st, note = load_state(state_path)
        kinds = [re.sub(r'[^a-z -]', '', k.strip().lower())[:30] for k in subjects.split(',') if k.strip()][:8]
        kinds = [k for k in kinds if k.strip()]
        st['recent_subjects'] = (st['recent_subjects'] + [{'date': date, 'slot': slot, 'kinds': kinds}])[-RECENT_EDITIONS:]
        save_state(state_path, st)
    return {'recorded': kinds, 'note': note} if note else {'recorded': kinds}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--date')
    ap.add_argument('--slot')
    ap.add_argument('--holiday', default=None)
    ap.add_argument('--state', default=None)
    ap.add_argument('--menu', default=None)
    ap.add_argument('--record', action='store_true')
    ap.add_argument('--subjects', default='')
    ap.add_argument('--check-menu', action='store_true')
    ap.add_argument('--world-every', type=int, default=WORLD_EVERY)
    a = ap.parse_args(argv)
    if a.world_every < 0:
        print(json.dumps({'error': 'use --world-every 0 (no worlds) or a positive number'}))
        return 2
    try:
        if a.check_menu:
            with open(a.menu or os.path.join(HERE, 'menu.md'), encoding='utf-8') as f:
                fm, ins, sea, wo, fav = parse_menu(f.read(), a.world_every)
            print(json.dumps({'formats': list(fm), 'inspirations': len(ins), 'seasonal': sea, 'worlds': list(wo),
                              'world_every': a.world_every, 'favourites': sorted(fav)}, ensure_ascii=False))
            return 0
        if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', a.date or '') or not re.fullmatch(SLOT_RE, a.slot or ''):
            print(json.dumps({'error': 'use --date YYYY-MM-DD --slot h00..h22 (even hours)'}))
            return 2
        if a.record:
            print(json.dumps(record(a.date, a.slot, a.subjects, a.state), ensure_ascii=False))
        else:
            print(json.dumps(pick(a.date, a.slot, a.holiday, a.state, a.menu, world_every=a.world_every),
                             ensure_ascii=False))
        return 0
    except Exception as e:
        print(json.dumps({'error': '%s: %s' % (type(e).__name__, str(e)[:160])}))
        return 1


if __name__ == '__main__':
    sys.exit(main())
