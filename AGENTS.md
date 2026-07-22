# Notes for agents

Read [PLAN.md](PLAN.md) before changing anything. It records not just what the app does but
what was deliberately left out and why — most "missing" features are decisions, not gaps.

## Running the app

**Use `./up.sh`. Do not start `flask` by hand.**

```sh
./up.sh            # start, or restart if already running
PORT=8080 ./up.sh  # on another port
```

It creates the venv on first run, kills any previous instance, binds all interfaces, waits
until the server actually answers, and returns non-zero if it failed to come up. Logs go to
`confitur.log`, the pid to `.confitur.pid`.

Bespoke variants (`flask run --host=...`, backgrounding it yourself, `pkill -f flask`) leave
the pidfile inconsistent and orphan processes that hold port 5000. If you need a change in
how the app starts, edit `up.sh` rather than working around it.

To stop it: `kill $(cat .confitur.pid)`.

## Tests

```sh
.venv/bin/python test_confitur.py
```

Plain asserts, no framework, prints `ok`. It covers the only real logic in the app: the ready
rule, play counts, the key regex, roster parsing, and the line/action rules behind the row's
one button. Add to it when you touch those; don't introduce pytest for it.

## Shape of the code

Everything is in `app.py` (~410 lines), plus three templates and two static files. This is
intentional — see PLAN.md §6. Before adding a module, a class, or a dependency, check the
plan; the answer is usually that it was already considered and rejected.

Two things that look like they could be simplified but cannot:

- **`{% for song in session.songs %}{% if ... %}` in `board.html`** is not the same as
  `{% for song in session.songs if ... %}`. The inline form renumbers `loop.index0` over the
  filtered sequence, and that index is what every edit URL uses to address a song. Filtering
  inside the body keeps the real index.
- **`X` is a placeholder musician**, not a sentinel value in a separate field. It fills a slot
  so a song with no pianist can be ready. It must stay excluded from play counts, the
  musicians page, and the unknown-name highlight.

## Data

`data/sessions/*.yaml` is one session per night; `data/musicians.yaml` is the hand-edited roster, grouped by
instrument, read-only to the app. Both are meant to be opened in a text editor by a human
mid-jam — keep them readable and never write a format that only the app can parse.
