"""Tests for pick.py (the Paperboy rotation deck). Run: python3 test_pick.py   (stdlib, temp files only)."""
import json
import os
import random
import shutil
import tempfile
import unittest

import importlib.util
HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location('pick', os.path.join(HERE, 'pick.py'))
pick = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pick)

MENU = """# menu
## Formats
### Paper A
Format: A paper.
Composition notes: Lead big.
### Paper B
Format: B paper.
Composition notes: Lead small.
### Paper C
Format: C paper.
Composition notes: Two columns.
### Inset ads (optional, small)
Ads.
## Inspirations
### Pop culture
- Alpha
- Beta
- Gamma
- Delta
- Epsilon
### Seasons and holidays (use around the date)
- Fall harvest and Thanksgiving
- Christmas village and North Pole workshop
## Topics
x
## Worlds (about one edition in four)
- World One: first world.
- World Two: second world.
- World Three: third world.
## How Paperboy picks
1. x
"""


class Deck(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.menu = os.path.join(self.d, 'menu.md')
        self.state = os.path.join(self.d, 'rotation.json')
        with open(self.menu, 'w') as f:
            f.write(MENU)
        self.rng = random.Random(7)

    def tearDown(self):
        shutil.rmtree(self.d)

    def run_pick(self, date='2026-11-29', slot='h00', holiday=None):
        return pick.pick(date, slot, holiday, self.state, self.menu, self.rng)

    def test_menu_parse(self):
        f, i, s, w = pick.parse_menu(MENU)
        self.assertEqual(list(f), ['Paper A', 'Paper B', 'Paper C'])          # inset ads excluded
        self.assertEqual(i, ['Alpha', 'Beta', 'Gamma', 'Delta', 'Epsilon'])    # seasonal kept apart
        self.assertEqual(len(s), 2)
        self.assertEqual(list(w), ['World One', 'World Two', 'World Three'])

    def test_no_repeats_until_deck_empty(self):
        insp = [r['inspiration'] for r in (self.run_pick(slot='h%02d' % (2 * k % 24), date='2026-11-%02d' % (20 + k // 12))
                                           for k in range(20)) if r['kind'] == 'inspiration']
        first5 = insp[:5]
        self.assertEqual(sorted(first5), ['Alpha', 'Beta', 'Delta', 'Epsilon', 'Gamma'])   # each once before any repeat
        self.assertEqual(sorted(insp[5:10]), ['Alpha', 'Beta', 'Delta', 'Epsilon', 'Gamma'])

    def test_world_every_fourth_and_never_twice_a_day(self):
        kinds, worlds_today = [], []
        for k in range(12):                                   # one date, 12 slots
            r = self.run_pick(slot='h%02d' % (2 * k))
            kinds.append(r['kind'])
            if r['kind'] == 'world':
                worlds_today.append(r['world'])
        self.assertEqual(kinds, ['inspiration'] * 3 + ['world'] + ['inspiration'] * 3 + ['world'] + ['inspiration'] * 3 + ['world'])
        self.assertEqual(len(worlds_today), len(set(worlds_today)))   # 3 worlds, all different on one date

    def test_holiday_skips_deck_and_world(self):
        for k in range(3):
            self.run_pick(slot='h%02d' % (2 * k))                # next would be a world
        before = json.load(open(self.state))['decks']['inspirations']
        r = self.run_pick(slot='h06', holiday='Thanksgiving Day')
        self.assertEqual(r['kind'], 'holiday')
        self.assertIn('Thanksgiving', r['inspiration'])
        self.assertEqual(json.load(open(self.state))['decks']['inspirations'], before)   # not consumed

    def test_missing_and_corrupt_state(self):
        r = self.run_pick()
        self.assertIn('fresh decks', r['note'])
        with open(self.state, 'w') as f:
            f.write('{not json')
        r = self.run_pick(slot='h02')
        self.assertIn('unreadable', r['note'])
        json.load(open(self.state))                            # rewritten valid
        with open(self.state, 'w') as f:
            json.dump({'decks': {'formats': 'oops'}}, f)
        self.assertIn('unreadable', self.run_pick(slot='h04')['note'])

    def test_atomic_write_leaves_no_tmp(self):
        self.run_pick()
        self.assertFalse(os.path.exists(self.state + '.tmp'))

    def test_menu_changes_join_and_drop(self):
        self.run_pick()
        with open(self.menu, 'w') as f:
            f.write(MENU.replace('- Epsilon\n', '- Zeta\n'))
        seen = {self.run_pick(slot='h%02d' % (2 * k), date='2026-11-%02d' % (20 + k)).get('inspiration')
                for k in range(1, 12)} - {None}
        self.assertNotIn('Epsilon', seen)
        self.assertIn('Zeta', seen)

    def test_cli_errors_cleanly(self):
        self.assertEqual(pick.main(['--date', 'bad', '--slot', 'h00']), 2)

    def test_favourites_twice_per_cycle_but_all_covered(self):
        with open(self.menu, 'w') as f:
            f.write(MENU.replace('- Beta\n', '- Beta [favourite]\n'))
        got = []
        for k in range(40):
            r = self.run_pick(slot='h%02d' % (2 * (k % 12)), date='2026-12-%02d' % (1 + k // 12))
            if r['kind'] == 'inspiration':
                got.append(r['inspiration'])
        cycle = got[:6]                                       # 5 items + Beta again
        self.assertEqual(sorted(set(cycle)), ['Alpha', 'Beta', 'Delta', 'Epsilon', 'Gamma'])
        self.assertEqual(cycle.count('Beta'), 2)
        self.assertNotIn('[favourite]', ' '.join(got))

    def test_recent_subjects_feed_avoid_list(self):
        pick.record('2026-11-29', 'h00', 'Seagull, pie', self.state)
        pick.record('2026-11-29', 'h02', 'tuba', self.state)
        r = self.run_pick(slot='h04')
        self.assertEqual(r['avoid_subjects'], ['pie', 'seagull', 'tuba'])
        for k in range(6):
            pick.record('2026-11-29', 'h%02d' % (6 + 2 * k), 'dragon', self.state)
        self.assertEqual(self.run_pick(slot='h20')['avoid_subjects'], ['dragon'])   # only the last 6 editions


if __name__ == '__main__':
    unittest.main()
