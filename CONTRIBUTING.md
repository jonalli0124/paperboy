# Contributing

1. **Open an issue first**, or use the one that already exists for the change.
2. **Work on a branch** and open a pull request into `main`: one change per pull request. Never push to `main`.
3. **The pull request description says `Closes #n`**, so the issue closes when it merges.
4. **Work wanted later stays open** as an issue with the `backlog` label.

## Push guard

Before your first push from a clone, turn on the guard:

```sh
git config core.hooksPath hooks
```

`hooks/pre-push` runs `guard/push_guard.py` on everything the push sends and refuses it if it finds a secret or a
household detail. Never push past a refusal and never use `--no-verify`; fix the file instead. Pushes from the
Home Assistant add-on can't run git hooks; run `python3 guard/push_guard.py` by hand before every push.
