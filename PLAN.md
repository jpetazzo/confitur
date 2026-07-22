# Confitur — jam session board

Plan document. Review and strike anything that doesn't match how your jams actually run.

---

## 1. What it is

A digital version of the whiteboard. One table: each row is a song, each column is an
instrument, each cell holds a musician's name. Runs on a laptop at the venue, no internet.

Used by **one person, the MC**, on **one browser tab**. That single assumption removes
accounts, login, permissions, live sync, websockets, and conflict resolution from the
project. If musicians ever sign themselves up from their phones, that's a different app —
flag it now if that's the real goal, because it changes the stack.

`up.sh` binds all interfaces, so the board can be opened from another machine on the venue's
trusted LAN — the MC's "laptop" is often a VM reached that way. It is still one MC and no
accounts: the network reach is for that one operator's convenience, not multi-user signup (§7).

## 2. Data model

Three concepts. Nothing else.

**Session** — one night of jamming. One file.

**Song** — title, artist, key, plus a list of slots and a status.

**Slot** — one cell of the whiteboard: an instrument, and optionally the musician filling it.
Slots are a list, not fixed fields, which is what makes "2nd guitar" and "3rd singer" work
without any special-casing.

```yaml
date: 2026-07-21
songs:
  - title: Freddie Freeloader
    artist: Miles Davis
    key: G
    status: open          # open | playing | played  (absent means open)
    slots:
      drums: []
      bass: [ Marcus ]
      guitar: [ Mark, Jim ]
      keys: [ X ]
      vocals: [ Ella ]
      solos: [ Dexter ]
```

The six instruments are fixed and always the same six columns: **drums, bass, guitar, keys,
vocals, solos**. `solos` is the catch-all — harmonica, sax, trumpet, flute all go there. There
is no way to add a seventh column, which is what keeps the board a stable grid.

`drums: []` (or an absent key) means we don't have a drummer yet.

`guitar: [ Mark, Jim ]` is two guitarists. A slot holds as many names as needed; that's how
"2nd guitar" and "3rd singer" work, with no extra concept.

`keys: [ X ]` means we noted that we don't need a pianist. **`X` is a placeholder musician,
not a real one.** It fills a slot so the song can be ready, and it is excluded everywhere a
real name would matter: play counts, the musicians page, and the unknown-name highlight.
Matching is case-insensitive, so `x` works too. `X` is the only such placeholder — no
`NOBODY` synonym, because two spellings is two things to remember and two things to filter.

Notes on choices here:

- **`ready` is not stored.** A song is ready when **every one of the six instruments has at
  least one name**. That's the whole rule — `X` counts as a name, so there are no exceptions
  and no optional slots. Computing it means it can never disagree with the slots. Same for
  play counts.
- **New songs start fully empty.** No slot is prefilled, including `solos`. An earlier version
  prefilled `solos: [ X ]` on the theory that most tunes have their solos taken by players
  already on stage, but a song that silently looks closer to ready than it is costs more than
  the keystroke it saved. The MC marks `X` on solos like any other slot.
- **`status`** is one of `open`, `playing`, `played`, and only the MC sets it — always through
  the row's single action button (§4). It is optional in the file: a song with no `status` is
  open, so a hand-added song is one line of title.
- **At most one song is `playing`.** Starting a song ends whatever was playing, so the
  invariant holds without anything enforcing it separately.
- **Musicians are just strings.** No musician table, no IDs, no registry in the app.
  A separate hand-edited file, `data/musicians.yaml`, lists the regulars **grouped by
  instrument**, using YAML block scalars so each name is a bare line with no leading dash:

  ```yaml
  drums: |
    Art B.
    Elvin J.
  ```

  Parsing that back into `{instrument: [names]}` is one comprehension, so the friendlier
  file format costs no real code. A musician may appear under several instruments.

  The grouping **orders** autocomplete rather than restricting it. Every column offers every
  musician: that instrument's own players first, then a separator, then everyone else
  labelled with what they usually play, and each with how much they have played —
  `Mike [played 1 today, 4 total]`. Who has been waiting is the one thing the MC is
  deciding on at that moment, so it belongs in the list being chosen from rather than
  on a second page. Sitting in on something you're not listed under is
  normal at a jam, so the roster must never be a filter — only a sort order.

  The guest highlight is likewise *not* per-instrument: anyone listed anywhere counts as
  known, so a bassist on guitar is not flagged, while a typo still is. `X` never highlights.

  The app only ever reads this file; adding a regular means typing one line in a text editor,
  which is rare enough that it doesn't justify a CRUD screen.
  Counting is done on a lowercased/trimmed key so `Ella` and `ella ` are one person.

## 3. Storage

One YAML file per session, in `data/sessions/`, named `2026-07-21.yaml`. Readable,
hand-editable, diffable, and if the app is broken at 9pm the MC can still open it in a
text editor.

`data/` holds everything worth keeping. `data/sessions/` holds **only** session files, so
that "every session" is just `data/sessions/*.yaml` with nothing to filter out;
`data/musicians.yaml` sits beside it, outside that directory.

The whole file is rewritten on every save (write to temp file, `os.replace` over the
original — atomic, no half-written file if the laptop dies). A jam is ~30 songs; rewriting
that is microseconds. No append log, no database, no migrations.

Historical play counts come from globbing `data/sessions/*.yaml` and adding up. At a few hundred
files this is still instant.

**Backups:** `data/` is a git repo. `git commit` after each save, or just let the MC commit
at the end of the night. Free history, free undo, no code.

## 4. Screens

**Board** — the main screen and the one that matters. The song table, one row per song, with
ready songs visually marked. A blank row at the bottom to add a song.

**Every song stays in the one list**, whatever its status — played songs keep their position
and are just dimmed. An earlier version moved them into a collapsed section; that hid the
shape of the evening, and it meant "move up" had to skip over invisible rows. Keeping one
list makes reordering a plain swap with the neighbour.

Every song has buttons to move it up/down, so the MC can prepare a tentative "coming next"
order.

### The action button

The list has a **line**: the playing song, or if nothing is playing, the last played song.
Everything above the line is done, the row below the line is what happens next. Each song
carries exactly **one** action button, and which one it is falls out of where the song sits
relative to that line:

| Song | Button | Does |
|---|---|---|
| `open`, not the row just below the line | **next** | moves it to just below the line |
| `open`, already the row just below the line | **play** | marks it `playing`; anything `playing` becomes `played` |
| `playing` | **done** | marks it `played` |
| `played` | **undo** | marks it `open` |

One button per row means there is never a choice to make: the button is whatever that song's
next step obviously is. **next** and **play** are the same gesture applied twice — hit it on
any song and it queues up; hit it again and it starts. If nothing has been played yet the
line sits above the first row, so the top song shows **play**.

Songs are only ever *reordered*, never renumbered into sections, so **next** is a move and
nothing else: the song it displaces stays open and slides down one.

**Filling the last slot promotes the song.** When an edit makes an `open` song ready, it jumps
up past the run of not-ready songs directly above it — it is playable now, so it earns a place
ahead of the ones still waiting on a musician. It stops below the first song that is already
ready, `playing`, or `played`: becoming ready never lets it pass a song that was ready first,
or one already in the run of play. A song that loses a name, or was already ready, stays
exactly where the MC put it.

This replaces the whole idea of abandoning a song. A tune that doesn't happen is just one
that stays open all night, which is already the truth on the whiteboard, and it keeps the
record that Ella asked for it. A row typed by mistake is deleted the way it always was:
by opening the session file in a text editor, which is rare enough not to earn a button.

**Musicians** — a table of names and how many songs they've played, sorted by fewest first,
so the MC can see at a glance who's been waiting. Counts for tonight and all-time, plus the
instruments each one is listed under, so "who hasn't played yet" is directly actionable
("Keith hasn't played and we need a drummer"). The tonight count follows whichever session is
open — view a past night's board and its Musicians page reports that night's counts, not the
calendar's today.

That's it. Two pages — plus a nav strip across the top that links every session on disk, so
the MC can flip back to a past night. Until tonight's file exists it also shows a `+today` link
that starts a fresh board; the file itself isn't created until the first edit, so a jam running
past midnight keeps last night's board until the MC opens today's.

## 5. Editing

The whole board is a single HTML page. Each cell is clickable, making it editable, and
hitting ENTER submits the edit and reloads the page. There is a blank row at the bottom
reading "Click here to add a song!" — typing a title and pressing ENTER creates it. No
button: one text field in a form already submits on ENTER, so a button is a second way to
do the same thing.

When there is already a musician in a slot, the cell also has a little "+" on the right,
used to add a second musician in that slot.

**ENTER walks along the row.** After saving a cell, the next one opens for editing by
itself: title → artist → key → drums → bass → guitar → keys → vocals → solos, stopping at
the end. So a whole song is entered without touching the mouse. The server names the next
cell in the redirect (`?edit=c-3-artist`) and the page opens it on load; the cell ids are
the only coupling between the two.

**TAB skips a cell.** In an *empty* cell, TAB closes it unchanged and opens the next one, so
gaps are quick to leave: type the bass player, TAB TAB past guitar and keys, type the singer.
In a cell you have typed into, TAB is left alone — it must never silently discard what you
wrote, which is what ESC is for. There is one definition of "the next cell", `next_cell()`,
used twice: the server redirects to it after a save, and stamps it on every cell as
`data-next` so TAB can follow the chain with no round trip and no duplicated logic in JS.

**The same person can't be entered twice in one cell.** A repeat is always a slip, so it is
silently ignored rather than rejected with an error — matching is on the same
lowercased/trimmed key used for counting, so `Jimi` and `jimi ` collide as they should.

Status is never typed or picked from a menu — it only ever changes through the row's one
action button (§4).

**How it's built:** each cell is its own tiny `<form>` wrapping an `<input>`. ENTER submits
natively — no JS needed for the save itself, no AJAX, no lost-update handling. The page
reloads and the cell renders as plain text again.

The JavaScript does a few progressive-enhancement jobs — the board works with it off — and is
meant to stay small and simple. The main one is making editing state obvious: clicking a cell
reveals its input with a visible "unsaved" style. The invariant the MC can trust is **if you
can see an input field, it is not saved yet**. ESC cancels and restores the plain text.
Clicking away without pressing ENTER deliberately leaves the input open and still marked
unsaved, because silently discarding a half-typed name is worse than a stray open box.

The other job is autocomplete. The `list=` datalist on each name cell is the no-JS fallback;
with JS a small dropdown draws the roster grouping (this instrument's players, then a
separator, then everyone else, each tagged with what they usually play) and each name's play
counts. It matches on the name only — never the instrument label or the counts, which would
otherwise make every keystroke a hit.

**Key field validation:** a key is well-formed if it matches `^[A-Ga-g](#|b)?( (min|maj))?$` —
a note, optionally followed directly by `#` or `b`, optionally followed by ` min` or ` maj`.
Anything else is highlighted red but **still saved**; red means "check this", never "rejected".
Note this flags spelled-out forms like `Bb minor` and shorthand like `Am` or `F7`. Loosen the
pattern if that turns out to be noisy in practice.

## 6. Stack

| Layer | Choice | Why |
|---|---|---|
| Language | Python 3.11+ | Already on the laptop, no build step |
| Web | Flask | ~50 lines gets both pages; the smallest thing that routes and templates |
| Templates | Jinja2 | Comes with Flask |
| Storage | PyYAML | The one dependency that isn't Flask |
| Frontend | Plain HTML + one CSS file + vanilla JS | Airgapped by construction; no framework, no build |
| Deploy | `flask run`, open `localhost:5000` | No container, no service, no nginx |

Two dependencies total: `flask` and `pyyaml` (Jinja2 and click come in with Flask). Vendored
into a venv or a `pip download`'d wheel dir so the airgapped machine never reaches out.

**Rejected, and why:**

- *React / Vue / any SPA* — a build toolchain and a JSON API to maintain, for two pages of
  tables. Server-rendered HTML is less code and cannot break at runtime.
- *SQLite* — faster and safer at scale, but the file stops being reviewable in a text editor,
  which was an explicit requirement.
- *JSONL append log* — good for immutable events, bad here: signups are edits, and replaying
  a log to see the current board is worse than just reading the board.
- *JSON instead of YAML* — zero dependencies, but noticeably worse to read and hand-edit.
  YAML earns its one dependency.
- *Any auth* — single trusted user on a local machine.

Expected size: **one compact `app.py`**, three templates, one stylesheet, one JS file. Much of
`app.py` is the rationale comments, not logic. If it starts growing a lot without new features
to show for it, something in this plan was wrong.

## 7. Not building

Named here so it's a decision, not an oversight. Each is cheap to add later, expensive to
carry now.

- Song library / setlist database with autocomplete of tunes
- Multi-user signup from phones
- Printing, PDF export, projector display mode
- Timers, set lengths, scheduling
- Instrument templates per genre
- Undo (git covers it)
- Tests beyond one self-check on the ready/count logic

## 8. Decisions (resolved)

Kept as the record of why things are the way they are. All of these are now reflected in the
sections above.

1. **Default instruments** — is `drums, bass, guitar, piano, vocals` the right starting row?
   Should there be a default optional solo slot too?
   → drums, bass, guitar, keys, vocals, solos
2. **Is the MC really the only user?** Everything above collapses if musicians sign up
   themselves.
   → perhaps later we'll add a view-only mode or a way for a musician to submit a song,
   but for now, only the MC will use the app.
3. **Key field** — free text (`G`, `Bb minor`), or does it need structure?
   → free text but highlight in red if it doesn't match key + # or b + optional maj or min
4. **Play counts** — should a musician on an *optional* slot count the same as a core slot?
   → yes
   Does a song count while it's `playing`?
   → yes. The counts answer "who has had a turn", and someone on stage right now has
   had theirs — waiting for the tune to end would show a stale board for its whole
   length, which is exactly when the MC is deciding who plays next.
5. **All-time counts** — over all history, or only the last N sessions? Someone who played a
   lot two years ago probably shouldn't be deprioritized tonight.
   → all history since this will be used for a week, every night during the week
6. **One session per file keyed by date** — do you ever run two jams on one day?
   → no that should work, one per day
