# Paperboy

An illustrated page every two hours for a colour e-ink frame (1200 x 1600, six inks), made by Codex inside
Home Assistant and published to a small public web page.

Based on @fatherdoctor's Paperboy kit (2026-11).

## How this house runs it

1. **Codex makes the page.** The Codex add-on for Home Assistant has a scheduled run (`0 */2 * * *`, in Home
   Assistant's time zone, "Ask for approval"). Its prompt says only: read `starter-prompt.md` and follow it. Each
   run picks a format and an inspiration from the menu, has the image generator draw the page, and saves it as
   `/media/eink/incoming/<YYYY-MM-DD>-hNN.png`. The run calls no Home Assistant action.
2. **Home Assistant publishes it.** A `folder_watcher` on `/media/eink/incoming` fires the automation in
   [`ha/packages/paperboy.yaml`](ha/packages/paperboy.yaml). It checks the file name strictly, runs the kit's
   `publish.py` (fit to 1200 x 1600, dither to the six inks, atomic swap onto `/media/eink/current.png`, archive,
   `last-publish.txt`), and copies the result to `/config/www/eink/` so the LAN sees it at `/local/eink/current.png`.
   [`scripts/make_index.py`](scripts/make_index.py) writes a small `index.json` (time, format, inspiration) from
   the run's log line every 5 minutes. Archived editions older than 30 days are pruned nightly.
   Optional: [`scripts/staleness.py`](scripts/staleness.py) with the "staleness guard" automation shows a Home Assistant
   notification when the newest edition is over 2 h 30 m old or the public page lags behind; it reads `<site>` from a
   local `public_url.txt` that is never committed.
3. **A workbench copies it to the public page.** [`workbench/pull_eink.py`](workbench/pull_eink.py) runs
   every 5 minutes ([`workbench/systemd/`](workbench/systemd/)); a conditional GET returns 304 when nothing changed, so a new
   edition is public within about 5 minutes. It fetches the image and `index.json` from
   Home Assistant on the LAN and refuses anything that isn't a 1200 x 1600 PNG made only of the six inks. It
   re-encodes the image as a plain palette PNG, checks it again with [`workbench/check_frame.py`](workbench/check_frame.py),
   and rsyncs both files to the web server. That server serves only `<site>/eink/current.png` and
   `<site>/eink/index.json`.

Placeholders: `<site>` is the public web site, `<ha-host>` the Home Assistant host on the LAN, and `<public-vm>`
the web server. Nothing here holds a token, a password or a household detail.

## Publishing

Paperboy is complete without a web server: it makes the picture (and `index.json`) on its own. To show the
output on a web page, one option is the `edition` module of
[web-host](https://github.com/jonalli0124/web-host/tree/main/modules/edition), a small static web host that runs at
home only or in public behind Cloudflare. Any other static server works too: serve `current.png` and `index.json`
from one folder.

## Picking styles

[`scripts/pick.py`](scripts/pick.py) is an optional rotation deck for the edition's format and inspiration; see
[`docs/changes-from-kit.md`](docs/changes-from-kit.md).

## What is not here yet

@fatherdoctor's kit files (`starter-prompt.md`, `edition-prompt.md`, `menu.md`, an empty `fields.md` template,
`publish.py`, `prep_image.py`) go in once @fatherdoctor is happy for them to be public. **The licence for them is
@fatherdoctor's to choose.** What this house changed in them is described in [`docs/changes-from-kit.md`](docs/changes-from-kit.md).

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md): issue first, a branch and a pull request with `Closes #n`, never a push to `main`.
Pushes from the HA add-on can't run git hooks; run `python3 guard/push_guard.py` by hand before every push.

`guard/` is the push guard from @fatherdoctor's MIT-licensed whole_home_agent starter kit (see `guard/NOTICE.md`),
installed as this clone's pre-push hook. It refuses pushes that look like they hold a secret or a household detail.
