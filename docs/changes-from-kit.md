# Changes from @fatherdoctor's Paperboy kit

What this house changed in the kit files, described in words. Only lines we added are quoted; @fatherdoctor's own text
stays theirs and goes in when @fatherdoctor chooses.

## starter-prompt.md: every two hours, no Home Assistant action

- The schedule runs every two hours on the even hour instead of 04:00, 10:00, 16:00 and 22:00. Each run makes the
  edition for its own two-hour slot, named `<YYYY-MM-DD>-hNN.png`: "the even hour at or just before now (a run fired
  by hand at another time counts as that slot)". There is no catch-up logic; a published slot ends the run with
  "slot already published".
- The edition label on the page stays Morning or Evening, "add the slot time (for example "2 PM") where the format
  has room".
- Step 5 (publish) no longer calls a Home Assistant action, because in "Ask for approval" mode a scheduled run would
  wait on that question. It now reads: "Do not call any Home Assistant action. After saving the PNG, wait 60 seconds,
  then read /share/chatgpt/paperboy/last-publish.txt for this date and edition ... Home Assistant publishes the file
  by itself when it appears in incoming."
- The town and timezone placeholders stay in the prompt; their values come from `fields.md` (see the next section).

## fields.md: household facts stay local (issue #17)

The prompt files hold only the format and the rules, so they can go public as they are. Every fact about the
household lives in `fields.md`, which stays on the box: today that is the metro area, the timezone and the state
whose holidays count. `fields.md` gains one entry for them:

```markdown
## Household

Metro: <metro area>
Timezone: <IANA timezone, for example America/New_York>
State: <state for local holidays>
```

- The prompts keep the placeholders `[metro]`, `[timezone]` and `[state]` and never their values. The starter prompt
  gains, before it reads anything else: "Read the Household entry in /share/chatgpt/paperboy/fields.md. Wherever a
  prompt says [metro], [timezone] or [state], use its value from that entry. If the entry is missing or a value is
  empty, name it in the chat response and the log line as `GAP: household` and use no local detail in its place."
- Two lines in this file change to match: the starter prompt's town and timezone now come from `fields.md`, and
  the REPORTING line below checks for "U.S. and [state] holidays".
- `fields.md` never goes into a repo: `scripts/prompts_sync.py` already refuses it (#27). When the kit files go public,
  only an empty template of it goes with them.

## edition-prompt.md: no household details, period fidelity

- The household is described only by its metro area. In place of the family and location sentence: "Use no family
  names, neighbourhood or street names, and no personal details."
- REPORTING reads no calendars: "Independently check for U.S. and [state] holidays on the issue date. Read no calendars
  and use no household events." Where a format mentions the calendar, "use that space for the sky readings or a small
  invented item instead."
- The BIRTHDAYS section is removed. The lead is a holiday, otherwise an invented premise. The secondary item is "a
  verified [metro] weather or sky detail", or an original playful piece on a holiday.
- New section after FORMAT AND ART DIRECTION:

  > PERIOD FIDELITY
  >
  > Make the whole page look like a real artifact printed in the inspiration's era, as if found in an archive. Use only
  > typefaces, ornaments, rules and illustration methods that existed then: for the 1800s, wood type, blackletter and
  > Didone faces, steel engravings and woodcuts, hand-set columns. Use the era's vocabulary, spelling, prices and units,
  > and write the headlines in its voice. Leave out anything later than the era: no sans-serif UI fonts, flat vector
  > icons, gradients, emoji-like symbols, QR codes, modern logos, phone or screen shapes, or modern clothing and objects.
  > Keep weather and sky values legible, but present them the period's way: a woodcut almanac box, or barometer and
  > moon engravings. Never use a modern info panel. Achieve legibility with size and contrast, not with modern styling.
- The full-size inspection gains: "Look for anachronisms against PERIOD FIDELITY; if any appear, regenerate before
  delivery."
- Real local weather, always (2026-11-29). Every edition, game-world and period formats included, carries the REAL
  weather for the home metro on the issue date, looked up during the run: conditions, the day's high and the night's
  low in °F, the rain chance if any, and sunrise and sunset in local time, each value verified and never invented. A
  world or period format may dress the box in its own style, but the numbers are the real ones and the box carries a
  small town label; if the weather can't be verified, the box says "weather unavailable" in the format's voice. The
  full-size inspection compares every weather value with the verified ones and regenerates on any mismatch. (A world
  edition had printed its own invented weather because world editions were told to use "its weather".)
- Calendar items with a pinned quip dose (issue #11). Where the prompt describes the calendar items, use: "Line 1 of
  each calendar item: the local time and the item in a few words ('<start time> · <item>' or '<start> to <end> ·
  <item>'); an all-day item says 'All day' in place of the time. Vary the items: some give the start time only, some
  the start and end. A second line with a short quip in the edition's voice (ten words at most) goes on one third of
  the calendar items shown on the page, rounded to the nearest whole item and never fewer than one (1 to 4 items: 1
  quip; 5 to 7: 2; 8 to 10: 3). That number is also the most: any tag line, aside or joke line under or beside a
  calendar item counts as a quip, also when the item is shown as a story, a box or a notice. Never zero when the page
  shows any items, and the list never repeats one pattern all the way down. A quip never restates the title, place
  or time, and never invents facts about real people." A quip on every line read as repetitive, and "about a third"
  drifted from run to run, so the count is pinned; a single item still gets its quip. This house reads no calendars
  today, so the rule matters only if a calendar is added later.
- A failed calendar read never reaches the page (issue #20), all year. Where REPORTING covers lookups, add: "A failed
  calendar read never appears on the page: no 'calendar unavailable' or other error text. Leave the calendar block
  out and give its space to other content. Name the failure in the chat response and in the log line as `GAP:
  calendar`. With calendars unknown, never claim there are no events or birthdays." An error box on the wall reads
  like a broken page; a `GAP:` tag in the log is easy to grep and alert on. This house reads no calendars today, so
  the rule matters only if a calendar is added later; it costs nothing until then.
- A third story, as a short brief, when the page has room (issue #12). After the FEATURED ITEMS paragraphs, add:
  "In a newspaper-style format (every 'Newspaper front page' entry on the menu, and the tabloid), add a third story
  when the page still has room after the lead, the secondary item and the weather. Make it one brief of one or two
  sentences under its own small headline: an original playful piece. The body type may be a little smaller to fit the
  third story, but it must stay easy to read on the panel from a few feet away; if it would not, leave the third story
  out." The sending house's line also waits for the calendar and allows a second calendar item as the brief; both
  are left out here, because this prompt reads no calendars.

## menu.md: printing details and a new theme section

- The three dated newspaper formats each gain a printing detail at the end of the Format line. The 1890s format gets
  "printed by letterpress on newsprint with ink spread and slight misregistration". The 1940s format gets "cast in
  Linotype hot metal and printed on a rotary press, with coarse halftone dots and gray ink on newsprint". The 1980s
  format gets "phototypeset and printed by web offset on newsprint, with spot-color process screens and slight color
  misregistration".
- A new inspirations section, `### Oil and gas, markets, AI and more`, with twenty one-line entries:
  - oil and gas: the Spindletop gusher, 1901; a local early-1900s oil boomtown; an offshore platform in a Gulf storm;
    Permian pumpjacks at sunrise; a refinery at night; an LNG tanker leaving port; a pipeline crew; a 1950s gas station;
  - markets: a 1980s trading floor; a ticker-tape parade on Wall Street, 1929; a bank vault heist caper; a stock-chart
    rollercoaster;
  - AI and tech: a robot butler's first day; a server farm at midnight; a retro-futurist AI help desk; a chess match
    against a room-sized computer;
  - others: NASA mission control, 1969; a mountaintop weather station; a diner at 3 a.m.; a Gulf Coast
    hurricane-season watch.
- "How Paperboy picks" gains rule 5: "About one edition in three should come from the Oil and gas, markets, AI and
  more section."
- For the third story (issue #12), two Composition notes gain a closing line. The 1890s format: "Room permitting, run
  a third story as a short brief under a one-deck headline." The 1940s format: "Room permitting, add a third story as
  a one-column brief beside it." The 1980s format's grid already holds a third story.

## publish.py: two-hour slots

The first code change is the edition check. It now also accepts the slot names, even hours only:
`re.fullmatch(r'am|pm|h(?:0[02468]|1[02468]|2[02])', sys.argv[2])`, with the usage text updated to match. Naming,
dithering and archiving are unchanged.

### Full-tone web copy, without dithering (issue #13)

The panel needs the dithered six-ink image; a web page does not. So the publish script saves a second copy just
before the dither step: the fitted 1200 x 1600 RGB image, as it is, to `web.png` in the publish folder (saved with
`format='PNG'` and `optimize=True`; written to `.web.png.tmp`, then renamed). The save must pass `format='PNG'`:
Pillow picks the format from the file extension, and `.tmp` names none, so without it the save fails, the
`try/except` below hides the failure, and `web.png` never appears. `web.png` is the copy for the web page;
the panel still gets the dithered `current.png`, made from the same fitted image right after. The whole save sits in
`try/except`, so a failure in the web copy skips that copy and never stops the panel publish. Naming, dithering and
archiving are unchanged.

This house's `workbench/check_frame.py` is unchanged: it accepts only the six-ink dithered frame, so it refuses
`web.png`. Sending the web copy through the workbench needs its own reviewed change to that check.

Done when each publish leaves `web.png` next to `current.png`, it holds the page without a dither pattern, and a forced
failure in that step (for example `raise RuntimeError` as its first line) still publishes the panel image.

### Small phone copy next to the web copy (issue #19)

The full-tone web copy is 2 to 3 MB, heavy on a phone over cellular. Right after the web copy is saved, the publish
script also saves `web-small.jpg` from the same fitted image, so a web page can give phones the small copy and
desktops the full one. It tries 1200 x 1600 at quality 82, then 72, then 900 x 1200 at 72, then 60, and keeps the
first one at or under 600 KB (else the last). Pillow only; temp file, then rename. The whole step sits in
`try/except`, so it can never stop the panel publish. These are the added lines, placed after the web copy and
before the panel dither (`import io` joins the imports). They use the publish script's own names: `img` is the
fitted RGB image, `W` x `H` its 1200 x 1600 size, `base` the publish folder:

```python
    # A reduced copy for phones, same 3:4 shape, soft target ~500 KB. JPEG; tries 1200x1600 then 900x1200 at
    # falling quality and keeps the first one at or under 600 KB (else the last).
    try:   # never let the small copy stop the panel publish
        buf = None
        for side, q in ((1200, 82), (1200, 72), (900, 72), (900, 60)):
            im = (img if side == W else img.resize((side, side * H // W), Image.LANCZOS)).convert('RGB')
            buf = io.BytesIO()
            im.save(buf, 'JPEG', quality=q, optimize=True, progressive=True)
            if buf.tell() <= 600 * 1024:
                break
        small_tmp = base + '/.web-small.jpg.tmp'
        with open(small_tmp, 'wb') as f:
            f.write(buf.getvalue())
        os.replace(small_tmp, base + '/web-small.jpg')
    except Exception as e:
        print('web-small.jpg skipped: %s' % e, file=sys.stderr)
```

Done when each publish leaves `web-small.jpg` next to the web copy, and a forced failure in that step (for example
`raise RuntimeError` as its first line) still publishes the panel image. Sample output from the sending house: a
1200 x 1600 page came out at about 550 KB.

### Wait until the incoming file stops growing (issue #10)

`folder_watcher` sends `created` as soon as a plain write starts, before the data is complete, and the automation
reacts to `created` too. The fixed `delay: 00:00:05` before the publish step guesses how long a write takes; a slow
or large write can outlast it, and the publish script then reads a half-written PNG. So the publish script waits
for the file itself: before it opens the incoming PNG, it reads the file size every 2 seconds and goes on once two
reads match and the size is above zero. Home Assistant stops a `shell_command` after 60 seconds, so the wait ends
40 seconds after the script starts. That leaves time for the fit, dither and archive, and lets the error text reach
the automation's warning step. A file still growing then is an error: the script exits non-zero and leaves the
file where it is, so the `closed` event of the same write starts a run that publishes it. That second run needs the
automation in `mode: queued` (for example with `max: 4`): in Home Assistant's default `mode: single`, a `closed` that
arrives while the first run is still active is skipped, and the file is not published. These are the added
lines (`time` joins the imports). `START` and `STABLE_WAIT` go at the top of the script; the loop goes after the
check that the incoming file exists and before it is opened, inside `main()`, where `src_path` is its path:

```python
START = time.time()
# Home Assistant stops a shell_command at 60 s; end the wait early enough that the fit, dither and archive
# still finish and an ERROR line reaches the automation.
STABLE_WAIT = 40   # seconds from process start
```

```python
    # "created" can arrive before a plain write ends. Go on once the size holds still for one 2 s check.
    last, deadline = -1, START + STABLE_WAIT
    while True:
        try:
            size = os.path.getsize(src_path)
        except OSError as e:   # the file went away during the wait
            print('ERROR incoming file gone during the wait: %s' % e)
            return 1
        if size == last and size > 0:
            break
        if time.time() >= deadline:
            print('ERROR still growing %d s after start: %s (%d bytes)' % (time.time() - START, src_path, size))
            return 1
        last = size
        time.sleep(2)
```

The wait adds about 2 seconds to a finished file. A writer that stops for more than 2 seconds mid-write can still
pass the check; the run that the write's `closed` event starts then publishes the whole file. The
`delay: 00:00:05` in the automation can stay; it is no longer what keeps a half-written file off the panel.

Done when a PNG written slowly into the incoming folder (for example copied in chunks over 20 seconds) publishes
whole, with no broken or cut-off panel image, and one still growing at 40 seconds logs the ERROR line and is then
published by the run its `closed` event starts.

## Rotation deck (ours, 2026-11-29): scripts/pick.py

- `scripts/pick.py` picks each edition's format and inspiration (or world) from shuffled decks built from `menu.md`,
  dealing every item before any repeats; a world every 4th edition, never the same world twice a day; `--holiday`
  picks a matching seasonal inspiration without using up the deck; items marked `[favourite]` in the menu come up twice
  per cycle. State lives in `rotation.json` next to it (written atomically; a missing or corrupt file starts fresh).
- It also returns `avoid_subjects`, the subject kinds of the last 6 editions; the edition prompt's new VARIETY rule
  forbids reusing them, and the run records its own kinds with `pick.py --record`.
- The starter prompt runs it in step 2; if it fails, the run falls back to the menu's "How Paperboy picks" rules and
  logs "pick.py failed: <reason>".
- The menu parser is strict: sections are found by their `## ` heading names, bullets may be `-` or `*` and indented,
  worlds must be "Name: description", and a missing or empty section or a stray line is an error, so the run falls back
  instead of mis-picking. `--check-menu` prints what it parses.
- Holidays: `--holiday` goes on every slot of the day; the first slot and every 3rd after it are holiday editions,
  rotating among the matching seasonal inspirations (the holiday's own name if none match); the rest are normal picks
  with a `holiday_note`. If every world already ran that day, a world slot gets an inspiration and the world stays due.
- The world rate is a setting (issue #18): `--world-every N` makes every Nth edition a world (default 4, as before),
  and `--world-every 0` turns worlds off. With 0, the Worlds section is not read (the menu may leave it out), every
  edition is an inspiration or a holiday edition, and the world count, decks and dates in `rotation.json` stay as
  they were, so turning worlds back on resumes where it left off. A negative number is refused. To use it, add
  `--world-every <N>` to the `pick.py` line in the starter prompt.
- State: validated field by field (anything off starts fresh), written with mkstemp + fsync + rename under an flock.
- Tests: `python3 scripts/test_pick.py` (stdlib, temp files).
