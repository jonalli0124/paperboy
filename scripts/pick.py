#!/usr/bin/env python3
"""Paperboy rotation deck: picks the format and the inspiration (or world) for one edition so every style comes up
before any repeats. Ours (2026-11-29), not part of @fatherdoctor's kit. Stdlib only.

    python3 pick.py --date 2026-11-29 --slot h02 [--holiday "Thanksgiving"] [--state rotation.json] [--menu menu.md]
    python3 pick.py --record --date 2026-11-29 --slot h02 --subjects "seagull, pie, tuba"   (after the edition)

Prints one JSON object: {"kind": "world"|"inspiration"|"holiday", "format": ..., "format_line": ..., "composition_notes":
..., "style_notes": ..., "world": ...}. fields.md entries are applied by the starter prompt BEFORE calling this.
Rules:
- Decks (formats, inspirations, worlds) are shuffled once and dealt without repeats; a deck reshuffles only when empty.
- Every 4th edition is a WORLD edition (3 non-world editions, then a world), and the same world never runs twice on
  one date (a world already used that day is skipped and stays in the deck).
- --holiday: a seasonal inspiration that matches the holiday name, no world; the inspiration deck is not consumed.
- The menu is the source: items added to menu.md join the remaining deck, removed ones drop out.
- Favourites (menu lines marked "[favourite]") are dealt twice per deck cycle: a light weighting, everything still
  comes up every cycle.
- Variety: the output carries "avoid_subjects", the subject kinds of the last 6 editions (birds, pies, music...),
  which the edition must not repeat; the run records its own subjects afterwards with --record.
- State is written atomically (tmp file, then rename). A missing or corrupt state starts fresh decks (reported).
"""
import argparse
import json
import os
import random
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
WORLD_EVERY = 4
RECENT_EDITIONS = 6
FAV = '[favourite]'


def parse_menu(text):
    fm = text.split('## Inspirations')[0]
    formats = {}
    for block in re.split(r'^### ', fm, flags=re.M)[1:]:
        name, body = block.split('\n', 1)
        name = name.strip()
        if name.lower().startswith('inset ads'):
            continue
        fav = FAV in name
        name = name.replace(FAV, '').strip()
        fl = re.search(r'^Format: (.+?)(?=^Composition notes:|\Z)', body, re.S | re.M)
        cn = re.search(r'^Composition notes: (.+?)(?=^### |^## |\Z)', body, re.S | re.M)
        formats[name] = {'format_line': ' '.join(fl.group(1).split()) if fl else name,
                         'composition_notes': ' '.join(cn.group(1).split()) if cn else '', 'favourite': fav}
    insp_part = text.split('## Inspirations', 1)[1].split('## Topics', 1)[0]
    inspirations, seasonal, section = [], [], ''
    for line in insp_part.splitlines():
        if line.startswith('### '):
            section = line[4:].lower()
        elif line.startswith('- '):
            (seasonal if 'season' in section or 'holiday' in section else inspirations).append(line[2:].strip())
    favs = {x.replace(FAV, '').strip() for x in inspirations if FAV in x}
    inspirations = [x.replace(FAV, '').strip() for x in inspirations]
    worlds = {}
    if '## Worlds' in text:
        wpart = text.split('## Worlds', 1)[1].split('## How Paperboy picks', 1)[0]
        for m in re.finditer(r'^- (.+?):(.+?)(?=^- |^\S|\Z)', wpart, re.S | re.M):
            worlds[m.group(1).strip()] = ' '.join((m.group(1) + ':' + m.group(2)).split())
    favs |= {n for n, f in formats.items() if f.get('favourite')}
    parse_menu.favourites = favs
    return formats, inspirations, seasonal, worlds


parse_menu.favourites = set()


def fresh_state():
    return {'version': 1, 'decks': {'formats': [], 'inspirations': [], 'worlds': []},
            'since_world': 0, 'worlds_by_date': {}, 'recent_subjects': []}


def load_state(path):
    try:
        with open(path, encoding='utf-8') as f:
            st = json.load(f)
        assert isinstance(st, dict) and isinstance(st.get('decks'), dict)
        for k in ('formats', 'inspirations', 'worlds'):
            assert isinstance(st['decks'].get(k), list) and all(isinstance(x, str) for x in st['decks'][k])
        assert isinstance(st.get('since_world'), int) and isinstance(st.get('worlds_by_date'), dict)
        if not isinstance(st.get('recent_subjects'), list):
            st['recent_subjects'] = []
        return st, None
    except FileNotFoundError:
        return fresh_state(), 'no state file: fresh decks'
    except Exception:
        return fresh_state(), 'state file unreadable: fresh decks'


def save_state(path, st):
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(st, f, indent=1, ensure_ascii=False)
    os.replace(tmp, path)   # atomic on the same filesystem


def deal(st, key, names, rng, skip=()):
    """Next item from a deck (reshuffled only when empty); items in `skip` are passed over but stay in the deck."""
    deck = [x for x in st['decks'][key] if x in names]          # drop items no longer in the menu
    known = set(deck) | set(st.get('dealt', {}).get(key, []))
    new = [x for x in names if x not in known]                  # items added to the menu join the remaining deck
    new += [x for x in new if x in parse_menu.favourites]       # favourites twice per cycle, from the first deal on
    rng.shuffle(new)
    deck += new
    for _ in range(2):
        for i, x in enumerate(deck):
            if x not in skip:
                deck.pop(i)
                st['decks'][key] = deck
                st.setdefault('dealt', {}).setdefault(key, []).append(x)
                return x
        # deck empty (or only skipped items left): reshuffle a full deck, keeping skipped ones at the back
        full = list(names) + [x for x in names if x in parse_menu.favourites]   # favourites twice per cycle
        rng.shuffle(full)
        deck = [x for x in full if x not in skip] + [x for x in deck if x in skip and x not in full]
        st.setdefault('dealt', {})[key] = []
    raise RuntimeError('no %s available' % key)


def pick(date, slot, holiday=None, state_path=None, menu_path=None, rng=None):
    rng = rng or random.Random()
    state_path = state_path or os.path.join(HERE, 'rotation.json')
    menu_path = menu_path or os.path.join(HERE, 'menu.md')
    with open(menu_path, encoding='utf-8') as f:
        formats, inspirations, seasonal, worlds = parse_menu(f.read())
    if not formats or not inspirations:
        raise RuntimeError('menu has no formats or inspirations')
    st, note = load_state(state_path)
    # only today's worlds matter (never the same world twice on one date)
    st['worlds_by_date'] = {date: st['worlds_by_date'].get(date, [])} if st['worlds_by_date'].get(date) else {}
    res = {'date': date, 'slot': slot}
    if holiday:
        words = [w for w in re.findall(r'[a-z]+', holiday.lower()) if len(w) > 3]
        match = [s for s in seasonal if any(w in s.lower() for w in words)]
        res.update(kind='holiday', inspiration=(match or seasonal or inspirations)[0])
        fmt = deal(st, 'formats', list(formats), rng)
        res['style_notes'] = res['inspiration']
    elif worlds and st['since_world'] >= WORLD_EVERY - 1:
        used_today = st['worlds_by_date'].get(date, [])
        w = deal(st, 'worlds', list(worlds), rng, skip=set(used_today))
        st['worlds_by_date'][date] = used_today + [w]
        st['since_world'] = 0
        fmt = deal(st, 'formats', list(formats), rng)
        res.update(kind='world', world=w, style_notes=worlds[w])
    else:
        st['since_world'] += 1
        fmt = deal(st, 'formats', list(formats), rng)
        ins = deal(st, 'inspirations', inspirations, rng)
        res.update(kind='inspiration', inspiration=ins, style_notes=ins)
    res.update(format=fmt, format_line=formats[fmt]['format_line'], composition_notes=formats[fmt]['composition_notes'])
    res['avoid_subjects'] = sorted({k for e in st['recent_subjects'][-RECENT_EDITIONS:] for k in e.get('kinds', [])})
    if note:
        res['note'] = note
    save_state(state_path, st)
    return res


def record(date, slot, subjects, state_path=None):
    # After an edition: remember the kinds of subject it used (e.g. "seagull, pie, tuba") for the variety rule.
    state_path = state_path or os.path.join(HERE, 'rotation.json')
    st, note = load_state(state_path)
    kinds = [re.sub(r'[^a-z -]', '', k.strip().lower())[:30] for k in subjects.split(',') if k.strip()][:8]
    st['recent_subjects'] = (st['recent_subjects'] + [{'date': date, 'slot': slot, 'kinds': kinds}])[-RECENT_EDITIONS:]
    save_state(state_path, st)
    return {'recorded': kinds, 'note': note} if note else {'recorded': kinds}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--date', required=True)
    ap.add_argument('--slot', required=True)
    ap.add_argument('--holiday', default=None)
    ap.add_argument('--state', default=None)
    ap.add_argument('--menu', default=None)
    ap.add_argument('--record', action='store_true')
    ap.add_argument('--subjects', default='')
    a = ap.parse_args(argv)
    if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', a.date) or not re.fullmatch(r'h\d{2}', a.slot):
        print(json.dumps({'error': 'use --date YYYY-MM-DD --slot hNN'}))
        return 2
    try:
        if a.record:
            print(json.dumps(record(a.date, a.slot, a.subjects, a.state), ensure_ascii=False))
            return 0
        print(json.dumps(pick(a.date, a.slot, a.holiday, a.state, a.menu), ensure_ascii=False))
        return 0
    except Exception as e:
        print(json.dumps({'error': '%s: %s' % (type(e).__name__, str(e)[:120])}))
        return 1


if __name__ == '__main__':
    sys.exit(main())
