# Changes from David's Paperboy kit

What this house changed in the kit files, described in words. Only lines we added are quoted; David's own text
stays his and goes in when he chooses.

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
- The town and timezone placeholders are filled with a metro area and America/Chicago.

## edition-prompt.md: no household details, period fidelity

- The household is described only by its metro area. In place of the family and location sentence: "Use no family
  names, neighbourhood or street names, and no personal details."
- REPORTING reads no calendars: "Independently check for U.S. and Texas holidays on the issue date. Read no calendars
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
- A failed calendar read never reaches the page (issue #20), all year. Where REPORTING covers lookups, add: "A failed
  calendar read never appears on the page: no "calendar unavailable" or other error text. Leave the calendar block
  out and give its space to other content. Name the failure in the chat response and in the log line as `GAP:
  calendar`. With calendars unknown, never claim there are no events or birthdays." An error box on the wall reads
  like a broken page; a `GAP:` tag in the log is easy to grep and alert on. This house reads no calendars today, so
  the rule matters only if a calendar is added later; it costs nothing until then.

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

## publish.py: two-hour slots

The only code change is the edition check. It now also accepts the slot names, even hours only:
`re.fullmatch(r'am|pm|h(?:0[02468]|1[02468]|2[02])', sys.argv[2])`, with the usage text updated to match. Naming,
dithering and archiving are unchanged.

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
- State: validated field by field (anything off starts fresh), written with mkstemp + fsync + rename under an flock.
- Tests: `python3 scripts/test_pick.py` (stdlib, temp files).
