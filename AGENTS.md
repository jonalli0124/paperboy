# AGENTS.md

## What this is

Paperboy for one house: the Home Assistant package, the index script and the workbench publisher that turn a
Codex-drawn page into a public e-ink image every two hours. It's based on @fatherdoctor's Paperboy kit; see
README.md. This repo is public.

## Commands

- Guard before every push: `python3 guard/push_guard.py --repo . --remote origin` (exit 0 is clean).
- Hook check: `git config core.hooksPath hooks && python3 guard/selftest.py --check-hook --repo . --remote origin`.
- Syntax check: `python3 -m py_compile scripts/*.py workbench/*.py guard/*.py`.
- Tests: `python3 -m unittest scripts/test_staleness.py scripts/test_prompts_sync.py` and `python3 scripts/test_pick.py`.
- Menu check: `python3 scripts/pick.py --check-menu --menu <path to menu.md>` prints what the rotation deck parses.

## Layout

- `ha/packages/paperboy.yaml`: the Home Assistant package (watcher automation, shell commands, pruning).
- `scripts/make_index.py`: writes `index.json` (time, format, inspiration) for the Edition page.
- `scripts/staleness.py`, `scripts/test_staleness.py`: the optional staleness guard and its tests.
- `scripts/pick.py`, `scripts/test_pick.py`: the rotation deck for formats, inspirations and worlds, and its tests.
- `scripts/prompts_sync.py`, `scripts/test_prompts_sync.py`: optional sync of the live prompt files into a separate
  private git repo with a reason, plus a `--check` drift mode; its settings are local (`prompts_sync.json`, git-ignored).
- `workbench/`: `pull_eink.py`, `check_frame.py` and the systemd units that publish the image.
- `docs/changes-from-kit.md`: what this house changed in @fatherdoctor's kit, in words.
- `guard/`, `hooks/`: the push guard (MIT, from @fatherdoctor's whole_home_agent kit) and its pre-push hook.

## Rules

- Open an issue first, then make a pull request whose description says `Closes #n`. Later work stays open with the
  `backlog` label.
- Every pull request is reviewed by an agent run that did not write it. Each finding is fixed, or declined in
  writing in the pull request.
- Merge by squash.
- Nothing real from a home: no address, IP, hostname, person's name, token or photo. Use placeholders only
  (`<site>`, `<ha-host>`, `<public-vm>`, `<workbench>`).
- @fatherdoctor's kit files (prompts, menu, `publish.py`, `prep_image.py`) stay out until @fatherdoctor agrees. The licence for
  them is @fatherdoctor's choice.
- Commit messages end with a `Co-Authored-By:` line only, never a session link.
- Never push past the guard, and never use `--no-verify`.
- US English. Comments say why, not what.

## Do not touch

- `guard/push_guard.py`, `guard/selftest.py`: upstream files. Update them from the kit, don't edit them here.
- `guard/names.txt`: the private household names list. It is git-ignored and never committed.
