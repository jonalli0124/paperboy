"""Tests for pick.py (the Paperboy rotation deck). Run: python3 test_pick.py   (stdlib, temp files only)."""
import json
import os
import pathlib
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
Intro prose.
## Formats
### Paper A
Format: A paper.
Composition notes: Lead big.
### Paper B
Format: B paper.
Composition notes: Lead small,
  over two lines.
### Paper C
Format: C paper.
Composition notes: Two columns.
### Inset ads (optional, small)
Ads.
## Inspirations
Prose before the groups.
### Pop culture
- Alpha
- Beta
- Gamma
- Delta
- Epsilon
### Seasons and holidays (use around the date)
- Fall harvest and Thanksgiving
- Christmas village and North Pole workshop
- Christmas morning by the tree
## Topics
x
## Worlds (about one edition in four)
Prose about worlds.

- World One: first world,
  continued.
- World Two: second world.
- World Three: third world.
## How Paperboy picks
1. x
"""


class Base(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.menu = os.path.join(self.d, 'menu.md')
        self.state = os.path.join(self.d, 'rotation.json')
        self.write_menu(MENU)
        self.rng = random.Random(7)

    def tearDown(self):
        shutil.rmtree(self.d)

    def read_state(self):
        with open(self.state) as f:
            return json.load(f)

    def write_menu(self, text):
        with open(self.menu, 'w') as f:
            f.write(text)

    def run_pick(self, date='2026-11-29', slot='h00', holiday=None):
        return pick.pick(date, slot, holiday, self.state, self.menu, self.rng)

    def day(self, date, holiday=None):
        return [self.run_pick(date, 'h%02d' % (2 * k), holiday) for k in range(12)]


class Menu(Base):
    def test_parse(self):
        f, i, s, w, fav = pick.parse_menu(MENU)
        self.assertEqual(list(f), ['Paper A', 'Paper B', 'Paper C'])          # inset ads excluded
        self.assertEqual(f['Paper B']['composition_notes'], 'Lead small, over two lines.')
        self.assertEqual(i, ['Alpha', 'Beta', 'Gamma', 'Delta', 'Epsilon'])    # seasonal kept apart
        self.assertEqual(len(s), 3)
        self.assertEqual(list(w), ['World One', 'World Two', 'World Three'])
        self.assertEqual(w['World One'], 'World One: first world, continued.')
        self.assertEqual(fav, set())

    def test_real_menu_parses(self):
        real = os.path.join(HERE, 'menu.md')
        if not os.path.exists(real):
            self.skipTest('no menu.md next to pick.py')
        f, i, s, w, fav = pick.parse_menu(pathlib.Path(real).read_text(encoding='utf-8'))
        self.assertGreaterEqual(len(f), 3)
        self.assertGreaterEqual(len(i), 10)
        self.assertGreaterEqual(len(w), 3)

    def test_bullet_styles_and_bold_labels(self):
        f, i, s, w, _ = pick.parse_menu(MENU.replace('- Beta', '* Beta').replace('- Gamma', '   - Gamma')
                                        .replace('Format: A paper.', '**Format:** A paper.'))
        self.assertEqual(i, ['Alpha', 'Beta', 'Gamma', 'Delta', 'Epsilon'])
        self.assertEqual(f['Paper A']['format_line'], 'A paper.')

    def test_no_topics_section_does_not_leak_worlds(self):
        f, i, s, w, _ = pick.parse_menu(MENU.replace('## Topics\nx\n', ''))
        self.assertEqual(len(s), 3)
        self.assertEqual(len(w), 3)

    def test_extra_section_after_worlds_is_not_worlds(self):
        _, _, _, w, _ = pick.parse_menu(MENU + '## Notes\n- Not a world: really not.\n')
        self.assertNotIn('Not a world', w)

    def test_heading_before_formats_is_not_a_format(self):
        f, *_ = pick.parse_menu(MENU.replace('Intro prose.\n', 'Intro prose.\n### Stray heading\nFormat: x\n'))
        self.assertNotIn('Stray heading', f)

    def test_malformed_menus_raise(self):
        bad = {
            'world without colon': MENU.replace('- World Two: second world.', '- World Two second world.'),
            'no worlds section': MENU.replace('## Worlds (about one edition in four)', '## Wurlds'),
            'empty worlds': MENU.split('- World One')[0] + '## How Paperboy picks\n',
            'no inspirations': MENU.replace('## Inspirations', '## Ideas'),
            'empty group': MENU.replace('- Alpha\n- Beta\n- Gamma\n- Delta\n- Epsilon\n', ''),
            'format without Format line': MENU.replace('Format: C paper.\n', ''),
            'prose among bullets': MENU.replace('- Gamma\n', '- Gamma\nstray prose\n'),
            'two formats sections': MENU + '## Formats\n### Z\nFormat: z\nComposition notes: z\n',
        }
        for why, text in bad.items():
            with self.assertRaises(pick.MenuError, msg=why):
                pick.parse_menu(text)

    def test_cli_reports_menu_errors_for_fallback(self):
        self.write_menu(MENU.replace('## Worlds', '## Wurlds'))
        self.assertEqual(pick.main(['--date', '2026-11-29', '--slot', 'h02', '--menu', self.menu, '--state', self.state]), 1)
        self.assertFalse(os.path.exists(self.state))           # nothing dealt


class Decks(Base):
    def test_no_repeats_until_deck_empty(self):
        insp = [r['inspiration'] for d in ('2026-11-20', '2026-11-21') for r in self.day(d) if r['kind'] == 'inspiration']
        self.assertEqual(sorted(insp[:5]), ['Alpha', 'Beta', 'Delta', 'Epsilon', 'Gamma'])
        self.assertEqual(sorted(insp[5:10]), ['Alpha', 'Beta', 'Delta', 'Epsilon', 'Gamma'])

    def test_new_cycle_never_repeats_the_last_card(self):
        for seed in range(30):
            self.rng = random.Random(seed)
            if os.path.exists(self.state):
                os.remove(self.state)
            fmts = [r['format'] for d in ('2026-11-20', '2026-11-21', '2026-11-22') for r in self.day(d)]
            for a, b in zip(fmts, fmts[1:]):
                self.assertNotEqual(a, b, 'seed %d: %s twice in a row' % (seed, a))

    def test_world_every_fourth_and_never_twice_a_day(self):
        rs = self.day('2026-11-29')
        self.assertEqual([r['kind'] for r in rs], (['inspiration'] * 3 + ['world']) * 3)
        worlds = [r['world'] for r in rs if r['kind'] == 'world']
        self.assertEqual(len(worlds), len(set(worlds)))

    def test_more_world_slots_than_worlds(self):
        self.write_menu(MENU.replace('- World Three: third world.\n', '').replace('- World Two: second world.\n', ''))
        rs = self.day('2026-11-29')                            # 3 world slots, 1 world: must not raise
        self.assertEqual(sum(r['kind'] == 'world' for r in rs), 1)
        nxt = self.run_pick('2026-11-30', 'h00')               # still due: the next date opens with the world
        self.assertEqual(nxt['kind'], 'world')

    def test_menu_changes_join_and_drop(self):
        self.run_pick()
        self.write_menu(MENU.replace('- Epsilon\n', '- Zeta\n'))
        seen = {r.get('inspiration') for d in ('2026-11-20', '2026-11-21') for r in self.day(d)} - {None}
        self.assertNotIn('Epsilon', seen)
        self.assertIn('Zeta', seen)

    def test_favourites_twice_per_cycle_never_adjacent(self):
        self.write_menu(MENU.replace('- Beta\n', '- Beta [favourite]\n'))
        for seed in range(20):
            self.rng = random.Random(seed)
            if os.path.exists(self.state):
                os.remove(self.state)
            got = [r['inspiration'] for d in ('2026-12-01', '2026-12-02', '2026-12-03', '2026-12-04')
                   for r in self.day(d) if r['kind'] == 'inspiration']
            self.assertEqual(sorted(set(got[:6])), ['Alpha', 'Beta', 'Delta', 'Epsilon', 'Gamma'])
            self.assertEqual(got[:6].count('Beta'), 2)
            for a, b in zip(got, got[1:]):
                self.assertFalse(a == b == 'Beta', 'seed %d' % seed)
            self.assertNotIn('[favourite]', ' '.join(got))


class Holidays(Base):
    def test_matches_rotate_and_other_slots_are_normal(self):
        rs = self.day('2026-12-25', 'Christmas Day')
        hol = [r for r in rs if r['kind'] == 'holiday']
        self.assertEqual([rs.index(r) for r in hol], [0, 3, 6, 9])          # first slot, then every 3rd
        self.assertEqual(len({r['inspiration'] for r in hol}), 2)           # both Christmas entries used
        self.assertTrue(all('Christmas' in r['inspiration'] for r in hol))
        self.assertTrue(all('Christmas Day' in r['holiday_note'] for r in rs if r['kind'] != 'holiday'))

    def test_no_match_passes_the_name_through(self):
        r = self.run_pick('2026-12-26', 'h00', 'Boxing Day')
        self.assertEqual((r['kind'], r['inspiration']), ('holiday', 'Boxing Day'))
        r = self.run_pick('2027-03-10', 'h00', 'Eid al-Fitr')
        self.assertEqual(r['inspiration'], 'Eid al-Fitr')

    def test_holiday_uses_no_inspiration_card(self):
        self.run_pick('2026-11-25', 'h00')
        before = self.read_state()['decks']['inspirations']
        self.run_pick('2026-11-26', 'h00', 'Thanksgiving Day')
        self.assertEqual(self.read_state()['decks']['inspirations'], before)


class State(Base):
    def test_missing_and_corrupt_state(self):
        self.assertIn('fresh decks', self.run_pick()['note'])
        with open(self.state, 'w') as f:
            f.write('{not json')
        self.assertIn('unreadable', self.run_pick(slot='h02')['note'])
        self.read_state()                            # rewritten valid

    def test_partly_corrupt_state_starts_fresh(self):
        self.run_pick()
        good = self.read_state()
        breakages = [
            lambda s: s['decks'].update(formats='oops'),
            lambda s: s.update(dealt=['x']),
            lambda s: s['dealt'].update(worlds=[1]),
            lambda s: s.update(worlds_by_date={'2026-11-29': 'World One'}),
            lambda s: s.update(holidays_by_date={'2026-11-29': '1'}),
            lambda s: s.update(recent_subjects=['pie']),
            lambda s: s.update(recent_subjects=[{'kinds': 'pie'}]),
            lambda s: s.update(since_world='2'),
            lambda s: s.update(since_world=True),
            lambda s: s.update(last=[]),
        ]
        for n, brk in enumerate(breakages):
            st = json.loads(json.dumps(good))
            brk(st)
            with open(self.state, 'w') as f:
                json.dump(st, f)
            r = self.run_pick(slot='h%02d' % (2 * (n % 12)))
            self.assertIn('invalid', r.get('note', ''), n)
            self.assertTrue(pick.valid_state(self.read_state()), n)
            pick.record('2026-11-29', 'h02', 'pie', self.state)     # record must not raise either

    def test_atomic_write_leaves_no_temp_files(self):
        self.run_pick()
        self.assertEqual(sorted(f for f in os.listdir(self.d) if f.endswith('.tmp')), [])

    def test_recent_subjects_feed_avoid_list(self):
        pick.record('2026-11-29', 'h00', 'Seagull, pie', self.state)
        pick.record('2026-11-29', 'h02', 'tuba', self.state)
        self.assertEqual(self.run_pick(slot='h04')['avoid_subjects'], ['pie', 'seagull', 'tuba'])
        for k in range(6):
            pick.record('2026-11-29', 'h%02d' % (6 + 2 * k), 'dragon', self.state)
        self.assertEqual(self.run_pick(slot='h20')['avoid_subjects'], ['dragon'])   # only the last 6 editions


class Cli(Base):
    def test_slot_and_date_validation(self):
        args = ['--state', self.state, '--menu', self.menu]
        self.assertEqual(pick.main(['--date', 'bad', '--slot', 'h00'] + args), 2)
        for bad in ('h01', 'h24', 'h99', 'h2', 'noon'):
            self.assertEqual(pick.main(['--date', '2026-11-29', '--slot', bad] + args), 2, bad)
        for good in ('h00', 'h12', 'h22', 'am', 'pm'):
            self.assertEqual(pick.main(['--date', '2026-11-29', '--slot', good] + args), 0, good)

    def test_check_menu(self):
        self.assertEqual(pick.main(['--check-menu', '--menu', self.menu]), 0)


NO_WORLDS = MENU[:MENU.index('## Worlds')] + MENU[MENU.index('## How Paperboy picks'):]


class WorldsOff(Base):
    """--world-every 0: no world editions, and a menu with no Worlds section parses."""
    def run_off(self, date, slot, holiday=None):
        return pick.pick(date, slot, holiday, self.state, self.menu, self.rng, world_every=0)

    def test_menu_without_worlds_parses_when_off(self):
        self.write_menu(NO_WORLDS)
        f, i, s, w, fav = pick.parse_menu(NO_WORLDS, 0)
        self.assertEqual(w, {})
        self.assertEqual(len(i), 5)
        with self.assertRaises(pick.MenuError):                 # the default still needs the section
            pick.parse_menu(NO_WORLDS)

    def test_bad_worlds_section_is_not_read_when_off(self):
        bad = MENU.replace('- World Two: second world.', 'not a bullet')
        self.assertEqual(pick.parse_menu(bad, 0)[3], {})
        with self.assertRaises(pick.MenuError):
            pick.parse_menu(bad)

    def test_no_world_dealt_with_or_without_the_section(self):
        for text in (NO_WORLDS, MENU):
            self.write_menu(text)
            if os.path.exists(self.state):
                os.remove(self.state)
            rs = [self.run_off(d, s) for d in ('2026-12-01', '2026-12-02', '2026-12-03', '2026-12-04')
                  for s in ('am', 'pm')] + [self.run_off('2026-12-05', 'h%02d' % (2 * k)) for k in range(12)]
            self.assertEqual({r['kind'] for r in rs}, {'inspiration'})
            self.assertFalse(any('note' in r for r in rs[1:]))
            st = self.read_state()
            self.assertEqual((st['since_world'], st['worlds_by_date'], st['decks']['worlds']), (0, {}, []))

    def seed_world_history(self):
        st = pick.fresh_state()
        st.update(since_world=2, worlds_by_date={'2026-11-28': ['World One'], '2026-11-29': ['World Two', 'World One']})
        st['decks']['worlds'], st['dealt']['worlds'], st['last']['worlds'] = ['World Two'], ['World One'], 'World One'
        with open(self.state, 'w') as f:
            json.dump(st, f)
        return st

    def world_fields(self, st):
        return (st['since_world'], st['worlds_by_date'], st['decks']['worlds'], st['dealt']['worlds'],
                st['last'].get('worlds'))

    def test_world_history_kept_when_off(self):
        for text in (NO_WORLDS, MENU):
            self.write_menu(text)
            before = self.world_fields(self.seed_world_history())
            rs = [self.run_off('2026-12-01', s) for s in ('am', 'pm')] + [self.run_off('2026-11-29', 'h20')]
            self.assertEqual({r['kind'] for r in rs}, {'inspiration'})
            self.assertNotIn('note', rs[0])                     # the seeded file was read, not replaced
            self.assertEqual(self.world_fields(self.read_state()), before)

    def test_world_history_kept_when_off_on_a_holiday(self):
        self.write_menu(NO_WORLDS)
        before = self.world_fields(self.seed_world_history())
        self.run_off('2026-11-26', 'am', 'Thanksgiving')
        self.run_off('2026-11-26', 'pm', 'Thanksgiving')
        self.assertEqual(self.world_fields(self.read_state()), before)

    def test_world_history_kept_by_record_when_off(self):
        before = self.world_fields(self.seed_world_history())
        self.run_off('2026-12-01', 'am')
        pick.record('2026-12-01', 'am', 'seagull, pie', self.state)
        st = self.read_state()
        self.assertEqual(self.world_fields(st), before)
        self.assertEqual(st['recent_subjects'][-1]['kinds'], ['seagull', 'pie'])

    def test_default_still_prunes_old_world_dates(self):
        self.seed_world_history()
        self.run_pick('2026-12-01', 'h00')
        self.assertEqual(self.read_state()['worlds_by_date'], {})

    def test_holiday_when_off(self):
        self.write_menu(NO_WORLDS)
        a, b = self.run_off('2026-11-26', 'am', 'Thanksgiving'), self.run_off('2026-11-26', 'pm', 'Thanksgiving')
        self.assertEqual(a['kind'], 'holiday')
        self.assertEqual(b['kind'], 'inspiration')
        self.assertIn('holiday_note', b)

    def test_default_still_deals_worlds(self):
        rs = self.day('2026-11-29')
        self.assertEqual([r['kind'] for r in rs], (['inspiration'] * 3 + ['world']) * 3)

    def test_other_rates(self):
        rs = [pick.pick('2026-11-29', 'h%02d' % (2 * k), None, self.state, self.menu, self.rng, world_every=2)
              for k in range(6)]
        self.assertEqual([r['kind'] for r in rs], ['inspiration', 'world'] * 3)

    def test_cli(self):
        self.write_menu(NO_WORLDS)
        args = ['--menu', self.menu, '--state', self.state]
        self.assertEqual(pick.main(['--check-menu', '--world-every', '0'] + args), 0)
        self.assertEqual(pick.main(['--check-menu'] + args), 1)
        self.assertEqual(pick.main(['--date', '2026-12-01', '--slot', 'am', '--world-every', '0'] + args), 0)
        self.assertEqual(self.read_state()['since_world'], 0)
        self.assertEqual(pick.main(['--date', '2026-12-01', '--slot', 'pm', '--world-every', '-1'] + args), 2)


if __name__ == '__main__':
    unittest.main()
