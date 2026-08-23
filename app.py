"""Confitur — jam session board. See PLAN.md for the design and its rationale."""

import collections
import datetime
import glob
import os
import re
import tempfile

import yaml
from flask import Flask, abort, redirect, render_template, request, url_for

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data", "sessions")
MUSICIANS = os.path.join(HERE, "data", "musicians.yaml")

INSTRUMENTS = ["vocals", "solos", "keys", "guitar", "bass", "drums"]
FIELDS = ["title", "artist", "key"]
CELL_ORDER = FIELDS + INSTRUMENTS  # the order ENTER walks along a row
PLACEHOLDER = "x"  # a slot holding "X" is deliberately unfilled: nobody needed here

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
KEY_RE = re.compile(r"^[A-Ga-g](#|b)?( (min|maj))?$")

app = Flask(__name__)


# --- names -------------------------------------------------------------------

def norm(name):
    """Counting key: 'Ella' and 'ella ' are one person."""
    return name.strip().lower()


def is_placeholder(name):
    return norm(name) == PLACEHOLDER


def parse_roster(raw):
    """{'drums': 'Ringo\\nKeith\\n'} -> {'drums': ['Ringo', 'Keith']}

    The roster file uses YAML block scalars (`drums: |`) so each musician is a bare
    line with no leading dash. splitlines, not split, so two-word names survive.
    """
    return {instrument: [n.strip() for n in (names or "").strip().splitlines() if n.strip()]
            for instrument, names in raw.items()}


def known_musicians():
    """{instrument: [names]}. Absent file is fine — then everyone reads as a guest."""
    try:
        with open(MUSICIANS) as f:
            return parse_roster(yaml.safe_load(f) or {})
    except FileNotFoundError:
        return {}


def all_known_names():
    """Every name on the roster, whatever instrument it was listed under."""
    return [name for names in known_musicians().values() for name in names]


def suggestions(roster):
    """{instrument: (its own players, [(name, their instrument), ...])}

    Every musician is offered in every column — a bassist does sometimes sit in on
    guitar — but the ones who actually play that instrument come first. Both groups
    read alphabetically, so a name is where you expect it however musicians.yaml
    happens to be ordered.
    """
    result = {}
    for instrument in INSTRUMENTS:
        own = sorted(roster.get(instrument, []), key=norm)
        seen = {norm(n) for n in own}
        others = []
        for other, names in roster.items():
            if other == instrument:
                continue
            for name in names:
                if norm(name) not in seen:
                    seen.add(norm(name))
                    others.append((name, other))
        result[instrument] = (own, sorted(others, key=lambda pair: norm(pair[0])))
    return result


# --- storage -----------------------------------------------------------------

def path_for(date):
    # The date comes straight from the URL, so it never gets to pick an arbitrary path.
    if not DATE_RE.match(date):
        abort(404)
    return os.path.join(DATA, date + ".yaml")


def today():
    return datetime.date.today().isoformat()


def all_dates():
    names = (os.path.basename(p)[:-5] for p in glob.glob(os.path.join(DATA, "*.yaml")))
    return sorted(n for n in names if DATE_RE.match(n))


def load(date):
    """Read a session, filling in anything a hand-edit may have left out."""
    try:
        with open(path_for(date)) as f:
            session = yaml.safe_load(f) or {}
    except FileNotFoundError:
        session = {}
    session.setdefault("date", date)
    session.setdefault("songs", [])
    for song in session["songs"]:
        song.setdefault("status", "open")
        slots = song.setdefault("slots", {})
        for instrument in INSTRUMENTS:
            slots.setdefault(instrument, [])
    return session


def save(date, session):
    """Whole-file rewrite, atomically: a dead laptop can't leave half a board behind."""
    target = path_for(date)
    os.makedirs(DATA, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=DATA, suffix=".tmp")
    try:
        with os.fdopen(fd, "w") as f:
            # default_flow_style=None keeps slots on one line: `bass: [Marcus]`
            yaml.safe_dump(session, f, sort_keys=False, allow_unicode=True,
                           default_flow_style=None)
        os.replace(tmp, target)
    except BaseException:
        os.unlink(tmp)
        raise


# --- derived state -----------------------------------------------------------

def is_ready(song):
    """Every instrument has at least one name. X is a name, so there are no exceptions."""
    return all(song["slots"][instrument] for instrument in INSTRUMENTS)


def line(session):
    """Index of the playing song, else of the last played one, else -1.

    The line the board is read against: everything up to it is done, and the row
    right after it is what happens next. -1 means nothing has been played yet, so
    the line sits above the first row.
    """
    songs = session["songs"]
    for i, song in enumerate(songs):
        if song["status"] == "playing":
            return i
    return max((i for i, s in enumerate(songs) if s["status"] == "played"), default=-1)


def action(song, i, ln):
    """The one button song `i` shows, given the line at `ln`. See PLAN.md §4.

    One definition, used twice: the template labels the button with it, and `act`
    decides what to do from it — so the button can never mean something the server
    disagrees with, however stale the page the MC clicked on was.
    """
    if song["status"] == "playing":
        return "done"
    if song["status"] == "played":
        return "undo"
    return "play" if i == ln + 1 else "next"


def queue_next(session, i):
    """Move the song at `i` to just below the line. Returns its new index.

    Taking the song out from *above* the line shifts the line itself up one, so a
    song coming from above lands on `ln`, and one coming from below on `ln + 1`.
    """
    songs = session["songs"]
    ln = line(session)
    j = ln if i < ln else ln + 1
    songs.insert(j, songs.pop(i))
    return j


def promote(session, i):
    """Move the song at `i` above the run of not-ready songs it sits behind.

    A song that has just filled up is playable now, so it jumps the queue of songs
    still waiting on a musician. It stops below the first song that is ready or is
    no longer open: becoming ready earns a place ahead of the unfinished songs,
    never ahead of one that was ready first. Returns its new index.
    """
    songs = session["songs"]
    j = i
    while j > 0 and songs[j - 1]["status"] == "open" and not is_ready(songs[j - 1]):
        j -= 1
    songs.insert(j, songs.pop(i))
    return j


def play_counts(session):
    """{normalized name: songs played} for one session.

    A song counts from the moment it starts, not when it ends: the question the counts
    answer is "who has had a turn", and someone on stage right now has had theirs. The
    status is matched explicitly so a typo in a hand-edited file counts as nothing
    rather than silently counting as a play.
    """
    counts = collections.Counter()
    for song in session["songs"]:
        if song["status"] not in ("playing", "played"):
            continue
        # A set, so playing two instruments on one song still counts as one song.
        counts.update({norm(n) for names in song["slots"].values() for n in names
                       if not is_placeholder(n)})
    return counts


def alltime_counts():
    """Play counts summed over every session on disk.

    Re-read on each board render rather than cached: a jam is a few hundred files at
    the very most, and a cache would be one more thing that can be wrong at 9pm.
    """
    total = collections.Counter()
    for date in all_dates():
        total.update(play_counts(load(date)))
    return total


# --- routes ------------------------------------------------------------------

def next_cell(song, i, current):
    """DOM id of the cell after `current` in song `i`, or None at the end of the row.

    One definition of "the next cell", used twice: the server redirects here after a
    save, and stamps it on each cell as data-next so TAB can skip along without asking.
    """
    position = CELL_ORDER.index(current) + 1
    if position >= len(CELL_ORDER):
        return None  # end of the row: stop rather than guess where to go
    following = CELL_ORDER[position]
    if following in FIELDS:
        return "c-%d-%s" % (i, following)
    # Land on a slot's trailing blank cell, which is the one that adds a name.
    return "c-%d-%s-%d" % (i, following, len(song["slots"][following]))


def mutate(date, change):
    """Apply `change`; it returns the cell to open next, or None."""
    session = load(date)
    focus = change(session)
    save(date, session)
    url = url_for("board", date=date)
    return redirect("%s?edit=%s" % (url, focus) if focus else url)


def song_at(session, i):
    try:
        return session["songs"][i]
    except IndexError:
        abort(404)


@app.route("/")
def index():
    # The latest session, not today's: a jam that runs past midnight is still last
    # night's board, and the MC should land back on it rather than on a blank one.
    dates = all_dates()
    return redirect(url_for("board", date=dates[-1] if dates else today()))


@app.route("/<date>")
def board(date):
    # `known` is the union across instruments on purpose: a bass player who sits in on
    # guitar is still a known musician, so only the autocomplete is per-instrument.
    session = load(date)
    roster = known_musicians()  # read once, used for both the guest set and the suggestions
    return render_template("board.html", date=date, session=session,
                           known={norm(n) for names in roster.values() for n in names},
                           today_counts=play_counts(session),
                           alltime_counts=alltime_counts(),
                           suggest=suggestions(roster))


@app.route("/<date>/musicians")
def musicians(date):
    tonight = play_counts(load(date))
    alltime = collections.Counter()
    display = {}  # normalized -> the spelling we show
    plays = {}    # normalized -> instruments they are listed under
    for instrument, names in known_musicians().items():
        for name in names:
            display.setdefault(norm(name), name)
            plays.setdefault(norm(name), []).append(instrument)
    for other in all_dates():
        session = load(other)
        alltime.update(play_counts(session))
        for song in session["songs"]:
            for names in song["slots"].values():
                for name in names:
                    if not is_placeholder(name):
                        display.setdefault(norm(name), name.strip())
    known = {norm(n) for n in all_known_names()}
    rows = [{"name": display.get(key, key), "tonight": tonight[key],
             "alltime": alltime[key], "guest": key not in known,
             "instruments": plays.get(key, [])}
            for key in set(display) | set(alltime) | set(tonight)]
    # Fewest plays first: that is the whole point of the page.
    rows.sort(key=lambda r: (r["tonight"], r["alltime"], r["name"].lower()))
    return render_template("musicians.html", date=date, rows=rows)


@app.post("/<date>/add")
def add_song(date):
    title = request.form["value"].strip()

    def change(session):
        if not title:
            return None
        song = {"title": title, "artist": "", "key": "", "status": "open",
                "slots": {i: [] for i in INSTRUMENTS}}
        session["songs"].append(song)
        return next_cell(song, len(session["songs"]) - 1, "title")

    return mutate(date, change)


@app.post("/<date>/<int:i>/field/<field>")
def set_field(date, i, field):
    if field not in FIELDS:
        abort(404)
    value = request.form["value"].strip()

    def change(session):
        song = song_at(session, i)
        song[field] = value
        return next_cell(song, i, field)

    return mutate(date, change)


@app.post("/<date>/<int:i>/slot/<instrument>/<int:j>")
def set_slot(date, i, instrument, j):
    if instrument not in INSTRUMENTS:
        abort(404)
    value = request.form["value"].strip()

    def change(session):
        song = song_at(session, i)
        names = song["slots"][instrument]
        was_ready = is_ready(song)
        # Nobody plays the same instrument twice on one song, so a repeat is a slip.
        duplicate = any(norm(n) == norm(value) for k, n in enumerate(names) if k != j)
        if value and duplicate:
            pass  # already in this cell; leave the slot alone
        elif j < len(names):
            if value:
                names[j] = value
            else:
                del names[j]  # clearing a name removes it from the slot
        elif value:
            names.append(value)
        # Only on the transition: a song already ready keeps wherever the MC put it,
        # and losing a name leaves the song where it is rather than pushing it back down.
        at = i
        if not was_ready and is_ready(song) and song["status"] == "open":
            at = promote(session, i)
        return next_cell(song, at, instrument)

    return mutate(date, change)


@app.post("/<date>/<int:i>/act")
def act(date, i):
    """The row's one action button. Which action it is is derived here, not posted."""
    at = i

    def change(session):
        nonlocal at
        songs = session["songs"]
        song = song_at(session, i)
        ln = line(session)
        what = action(song, i, ln)
        if what == "next":
            at = queue_next(session, i)
        elif what == "play":
            # Starting a song ends the one before it, which is what keeps "at most one
            # song is playing" true without anything having to check it.
            for other in songs:
                if other["status"] == "playing":
                    other["status"] = "played"
            song["status"] = "playing"
        else:
            song["status"] = "played" if what == "done" else "open"

    mutate(date, change)
    # Same as `move`: come back to the row the song is on rather than the top.
    return redirect("%s#c-%d-title" % (url_for("board", date=date), at))


@app.post("/<date>/<int:i>/move/<direction>")
def move(date, i, direction):
    j = i - 1 if direction == "up" else i + 1

    def change(session):
        nonlocal j
        songs = session["songs"]
        song_at(session, i)
        # Every song stays in the one list, so this is a plain swap with the neighbour.
        if 0 <= j < len(songs):
            songs[i], songs[j] = songs[j], songs[i]
        else:
            j = i  # already at one end: the song stayed where it was

    mutate(date, change)
    # Jump the reloaded board to the row the song landed on, so a move part-way down a
    # long list doesn't drop the MC back at the top. Plain fragment, no JS: the browser
    # scrolls that row to the top of the window itself.
    return redirect("%s#c-%d-title" % (url_for("board", date=date), j))


app.jinja_env.globals.update(
    instruments=INSTRUMENTS,
    next_cell=next_cell,
    action=action,
    line=line,
    is_ready=is_ready,
    is_placeholder=is_placeholder,
    norm=norm,
    key_ok=lambda key: bool(KEY_RE.match((key or "").strip())),
    today=today,
    all_dates=all_dates,
)
