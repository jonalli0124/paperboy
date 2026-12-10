"""Tests for prompts_sync.py: one commit per sync with the reason, no commit when nothing changed, --check drift,
and the refusal of images, logs and paths. Standard library only; each test uses a throwaway git repo.

Run: python3 -m unittest scripts/test_prompts_sync.py   (from the repository root)
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import prompts_sync  # noqa: E402


class Sync(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.repo, self.live = os.path.join(self.tmp, 'repo'), os.path.join(self.tmp, 'live')
        os.makedirs(self.repo)
        os.makedirs(self.live)
        for args in (['init', '-q'], ['config', 'user.email', 'test@example.invalid'], ['config', 'user.name', 'test'],
                     ['commit', '-q', '--allow-empty', '-m', 'start']):
            subprocess.run(['git', '-C', self.repo] + args, check=True)
        self.cfg = os.path.join(self.tmp, 'prompts_sync.json')
        self.write_cfg(['edition-prompt.md', 'menu.md'])
        self.put('edition-prompt.md', 'one\n')
        self.put('menu.md', 'menu\n')

    def write_cfg(self, files):
        with open(self.cfg, 'w', encoding='utf-8') as f:
            json.dump({'live': self.live, 'repo': self.repo, 'dest': 'kit', 'files': files}, f)

    def put(self, name, text):
        with open(os.path.join(self.live, name), 'w', encoding='utf-8') as f:
            f.write(text)

    def commits(self):
        out = subprocess.run(['git', '-C', self.repo, 'log', '--format=%B%x00'], check=True, capture_output=True,
                             text=True).stdout
        return [c.strip() for c in out.split('\x00') if c.strip()]

    def run_sync(self, *args):
        return prompts_sync.main(['--config', self.cfg, *args])

    def test_sync_commits_once_with_reason(self):
        self.assertEqual(self.run_sync('--reason', 'a user asked: shorter quips'), 0)
        log = self.commits()
        self.assertEqual(len(log), 2)
        self.assertIn('a user asked: shorter quips', log[0])
        self.assertTrue(os.path.isfile(os.path.join(self.repo, 'kit', 'menu.md')))

    def test_no_change_no_commit(self):
        self.run_sync('--reason', 'first')
        self.assertEqual(self.run_sync('--reason', 'again'), 0)
        self.assertEqual(len(self.commits()), 2)

    def test_check_reports_drift_and_writes_nothing(self):
        self.run_sync('--reason', 'first')
        self.assertEqual(self.run_sync('--check'), 0)
        self.put('edition-prompt.md', 'two\n')
        self.assertEqual(self.run_sync('--check'), 1)
        with open(os.path.join(self.repo, 'kit', 'edition-prompt.md'), encoding='utf-8') as f:
            self.assertEqual(f.read(), 'one\n')
        self.assertEqual(len(self.commits()), 2)

    def test_reason_required(self):
        with self.assertRaises(SystemExit):
            self.run_sync()

    def test_only_listed_paths_committed(self):
        with open(os.path.join(self.repo, 'other.txt'), 'w', encoding='utf-8') as f:
            f.write('staged by hand\n')
        subprocess.run(['git', '-C', self.repo, 'add', 'other.txt'], check=True)
        self.run_sync('--reason', 'first')
        files = subprocess.run(['git', '-C', self.repo, 'show', '--name-only', '--format=', 'HEAD'], check=True,
                               capture_output=True, text=True).stdout.split()
        self.assertEqual(sorted(files), ['kit/edition-prompt.md', 'kit/menu.md'])

    def test_refuses_images_logs_and_paths(self):
        for bad in (['current.png'], ['log.md'], ['last-publish.txt'], ['../secret.txt'], ['sub/menu.md'],
                    ['edition-prompt.md.bak'], ['fields.md'], ['Fields.MD']):
            self.write_cfg(bad)
            with self.assertRaises(SystemExit, msg=bad):
                self.run_sync('--check')

    def test_dest_must_stay_in_repo(self):
        with open(self.cfg, 'w', encoding='utf-8') as f:
            json.dump({'live': self.live, 'repo': self.repo, 'dest': '../out', 'files': ['menu.md']}, f)
        with self.assertRaises(SystemExit):
            self.run_sync('--check')

    def test_refuses_this_public_repo(self):
        with open(self.cfg, 'w', encoding='utf-8') as f:
            json.dump({'live': self.live, 'repo': prompts_sync.ROOT, 'files': ['menu.md']}, f)
        with self.assertRaises(SystemExit):
            self.run_sync('--check')

    def test_missing_live_file_is_drift(self):
        self.run_sync('--reason', 'first')
        os.remove(os.path.join(self.live, 'menu.md'))
        self.assertEqual(self.run_sync('--check'), 1)

    def test_non_string_entry_refused(self):
        self.write_cfg([3])
        with self.assertRaises(SystemExit):
            self.run_sync('--check')


if __name__ == '__main__':
    unittest.main()
