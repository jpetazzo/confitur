# Confitur

This is a tiny web app to manage a jam session. (*Confiture* means *jam* in French.)

It is very strongly opinionated (see below for details), so it will probably
not be useful to you; but I'm publishing it just in case (and to have a backup :)).

## What

These are the rules of the jam session:
- there is a whiteboard looking like a spreadsheet
- each line = one song
- there is one column for the song title, then one column per instrument
  (drums, bass, guitar, keys, vocals, solos; "solos" means other instruments
  like strings, winds...)
- if you want to play a song, you write the song's title on the board,
  and you put yourself in the right slot for that song
- over time, other musicians will add the songs that they want to
  play, and hopefully, will also add themselves to your song
- once a song is full (has at least one person for each instrument),
  it's "ready" and the jam MC can call these musicians on stage
- after the song as been played, it can be erased from the white board
  to make space for other songs

This program basically helps to manage the white board.

It is not designed to be a web app for the participants: only a helper tool
for the jam MC. Therefore, it does not replace the white board. I expect
that we'll still need the whiteboard, but I'll use the tool to keep track
of who plays what; and in particular, which musicians didn't get to play
much (e.g. because they were too shy to write up their names on the board).

## Running the app

```sh
python -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/flask run
```

Then open <http://localhost:5000>. It redirects to the most recent jam session.

The app doesn't use any external dependency (no CDN, no fonts, no analytics).
After installing the dependencies with `pip`, you don't need internet access
anymore to run the app.

## Files

| Path | What |
|---|---|
| `app.py` | The whole app |
| `data/sessions/2026-07-21.yaml` | One session per night. Hand-editable. |
| `data/musicians.yaml` | The regulars, by instrument, for autocomplete and typo-catching. Hand-edited. |
| `templates/`, `static/` | Two pages, one stylesheet, minimal amount of CSS and JS |

## Using it

Click any cell to edit it, ENTER saves, ESC cancels. **If you can see an input box, it is
not saved yet.** To add a musician to a cell, click on the `+` in that cell.

ENTER also opens the next cell along the row — title, artist, key, then each instrument in
turn — so a whole song goes in without touching the mouse. The bottom row adds a song: type
a title, press ENTER, and it lands you on the artist field.

TAB in an empty cell skips it and opens the next one, so you can leave gaps: type the bass
player, TAB TAB past guitar and keys, type the singer. TAB in a cell you've typed into does
nothing special — it won't throw away what you wrote. Use ESC for that.

The same person can't be put in the same cell twice; a repeat is ignored.

Put `X` in a slot to mean "nobody needed here" — that's how a song with no pianist becomes
ready. New songs start with every slot empty.

A song is ready when every instrument has at least one name. Ready songs are highlighted.
Filling a song's last empty slot bumps it up ahead of the songs still missing someone, so
what's ready floats toward the front of the queue on its own.

Names shown in red aren't in `data/musicians.yaml` — either a guest or a typo. Autocomplete
offers everyone in every column, with that instrument's players listed first and the rest
below a separator, so sitting in on something you don't usually play takes one extra scroll
and is never flagged.

To add a regular, edit `data/musicians.yaml`: one name per line under the right instrument, no
dash, two-space indent. The same name can appear under several instruments.

## Backups

`data/` is worth keeping in git; commit at the end of the night and you get free history
and free undo.

## Test

```sh
.venv/bin/python test_confitur.py
```

## AI disclosure

An initial design document was written by hand, then submitted to Claude Code.
After iterating on the design document, Claude Code generated a first version
of the app. Then multiple changes happened over the course of ~15 sessions,
sometimes to fix bugs, sometimes to add new features or amend the original
design document. Many of these sessions happened in parallel. At the end,
a last session reconciled the design document with the current state of the
code. That design doc is stored in PLAN.md.

The code was generated mostly by Claude Code, but documentation was often
authored or edited by humans before shipping this to GitHub.

This is the cost corresponding to the first release pushed to GitHub.
Note that it looks like the output of the `/usage` command, but since
that command only reports usage from a single session, this was computed
by a script tallying up usage across all sessions for that project.
We hope it's accurate :)

```
Total cost: $34.76
  Usage by model:
    claude-opus-4-8: 912 input, 277,784 output, 29,022,796 cache read, 1,329,481 cache write
```
