"""Self-check for the two things that are actually logic: ready, and play counts.

Run it with:  python test_confitur.py
"""

from app import (INSTRUMENTS, KEY_RE, action, is_ready, line, next_cell, norm,
                 parse_roster, play_counts, promote, queue_next, suggestions)

FULL = {"drums": ["Al"], "bass": ["Bo"], "guitar": ["Cy"],
        "keys": ["Ed"], "vocals": ["Di"], "solos": ["Fay"]}


def song(status="played", **slots):
    return {"title": "t", "status": status, "slots": dict(FULL, **slots)}


# --- ready: every instrument has at least one name, and X counts as a name ---

assert is_ready(song())
assert not is_ready(song(drums=[]))
assert is_ready(song(keys=["X"])), "X fills a slot"
assert is_ready(song(keys=["x "])), "placeholder is case- and space-insensitive"
assert not is_ready(song(solos=[])), "solos is not special: an empty slot blocks"
assert is_ready(song(guitar=["Cy", "Zed"])), "extra players never block"
assert set(FULL) == set(INSTRUMENTS), "FULL must cover every instrument"

# --- play counts ---

counts = play_counts({"songs": [song(), song(status="playing"), song(status="open")]})
assert counts["al"] == 2, "the song on stage counts now, not once it ends"
assert counts["x"] == 0, "the placeholder is never a musician"

assert play_counts({"songs": [song(status="open")]})["al"] == 0, "an open song is not a turn"
assert play_counts({"songs": [song(status="typo")]})["al"] == 0, \
    "an unknown status counts as nothing rather than as a play"

counts = play_counts({"songs": [song(), song()]})
assert counts["al"] == 2

counts = play_counts({"songs": [song(guitar=["Al"])]})
assert counts["al"] == 1, "two instruments on one song is still one song played"

counts = play_counts({"songs": [song(vocals=["  AL "])]})
assert counts["al"] == 1, "names are matched loosely"
assert norm("  Ella ") == norm("ELLA")

# --- key field ---

for good in ["G", "Bb", "F#", "C min", "Eb maj", "a", "g# min"]:
    assert KEY_RE.match(good), good
for bad in ["Bb minor", "Am", "F7", "H", "", "C Min", "D dorian"]:
    assert not KEY_RE.match(bad), bad

# --- roster: block scalars give one bare name per line ---

roster = parse_roster({"drums": "Ringo\nKeith\n", "bass": "Jaco\n"})
assert roster == {"drums": ["Ringo", "Keith"], "bass": ["Jaco"]}
assert parse_roster({"keys": "Jean Michel\n"}) == {"keys": ["Jean Michel"]}, "two-word names"
assert parse_roster({"keys": "  Ray  \n"}) == {"keys": ["Ray"]}, "stray indent is trimmed"
assert parse_roster({"keys": "A\n\n\nB\n"}) == {"keys": ["A", "B"]}, "blank lines dropped"
assert parse_roster({"keys": None}) == {"keys": []}, "an empty section is not a crash"

# --- ENTER walks along the row ---

s = song(guitar=["Cy", "Zed"])
assert next_cell(s, 0, "title") == "c-0-artist"
assert next_cell(s, 0, "artist") == "c-0-key"
assert next_cell(s, 0, "key") == "c-0-drums-1", "lands on the slot's blank cell"
assert next_cell(s, 0, "guitar") == "c-0-keys-1", "'key' the field != 'keys' the instrument"
assert next_cell(s, 0, "drums") == "c-0-bass-1"
assert next_cell(s, 0, "solos") is None, "end of the row stops"
assert next_cell(s, 7, "title") == "c-7-artist", "the row index is carried through"

empty = {"slots": {i: [] for i in INSTRUMENTS}}
assert next_cell(empty, 0, "key") == "c-0-drums-0"

# --- a song that filled up jumps the queue of songs still missing someone ---

def queue(*specs):
    """('A', True), ('B', False) -> a session of open songs, ready or not."""
    songs = []
    for title, ready in specs:
        s = song(status="open") if ready else song(status="open", drums=[])
        s["title"] = title
        songs.append(s)
    return {"songs": songs}


def titles(session):
    return [s["title"] for s in session["songs"]]


sess = queue(("A", True), ("B", False), ("C", False), ("D", True))
assert promote(sess, 3) == 1, "D lands just under A"
assert titles(sess) == ["A", "D", "B", "C"], "it passes B and C, never A"

sess = queue(("A", False), ("B", False), ("C", True))
assert promote(sess, 2) == 0 and titles(sess) == ["C", "A", "B"], "all the way to the top"

sess = queue(("A", False), ("B", False), ("C", True))
sess["songs"][1]["status"] = "played"
assert promote(sess, 2) == 2, "a played song is a floor: C does not pass it"
assert titles(sess) == ["A", "B", "C"]

sess = queue(("A", False), ("B", True))
sess["songs"][0]["status"] = "playing"
assert promote(sess, 1) == 1, "a playing song is a floor too"

sess = queue(("A", True), ("B", True))
assert promote(sess, 1) == 1 and titles(sess) == ["A", "B"], "nothing to pass"
assert promote(queue(("A", True)), 0) == 0, "the first song has nowhere to go"

# --- the line, and the one action button each row shows ---

def board(*statuses):
    """('played', 'open') -> songs A, B with those statuses."""
    songs = []
    for n, status in enumerate(statuses):
        s = song(status=status)
        s["title"] = chr(ord("A") + n)
        songs.append(s)
    return {"songs": songs}


def buttons(session):
    ln = line(session)
    return [action(s, i, ln) for i, s in enumerate(session["songs"])]


assert line(board("open", "open")) == -1, "nothing played yet: the line is above the top"
assert line(board("played", "played", "open")) == 1, "the last played song"
assert line(board("played", "playing", "open")) == 1, "the playing song"
assert line(board("open", "playing", "played")) == 1, "playing wins wherever it sits"
assert line(board()) == -1, "an empty board is not a crash"

assert buttons(board("open", "open")) == ["play", "next"], "the top song starts the night"
assert buttons(board("played", "playing", "open", "open")) == \
    ["undo", "done", "play", "next"], "one button each, straight down the board"
assert buttons(board("played", "open", "open")) == ["undo", "play", "next"], \
    "with nothing playing, the row after the last played one is next up"
assert buttons(board("open", "played")) == ["next", "undo"], \
    "an undone song sits above the line, so its button moves it back down"

# --- 'next' puts a song just below the line, from either side of it ---

sess = board("played", "open", "open", "open")
assert queue_next(sess, 3) == 1 and titles(sess) == ["A", "D", "B", "C"], "up from below"

sess = board("open", "played", "played")
assert queue_next(sess, 0) == 2 and titles(sess) == ["B", "C", "A"], "down from above"

sess = board("open", "open")
assert queue_next(sess, 1) == 0 and titles(sess) == ["B", "A"], "to the top when nothing is done"

# --- autocomplete: own instrument first, then everyone else, no duplicates ---

roster = {"drums": ["Ringo"], "bass": ["Jaco", "Ray"], "keys": ["Ray", "Elton"]}
own, others = suggestions(roster)["bass"]
assert own == ["Jaco", "Ray"]
assert [n for n, _ in others] == ["Elton", "Ringo"], "alphabetical; Ray is above, not repeated"
assert dict(others)["Ringo"] == "drums", "others are labelled with what they play"

own, others = suggestions(roster)["solos"]
assert own == [], "an instrument with nobody listed still offers everyone else"
assert sorted(n for n, _ in others) == ["Elton", "Jaco", "Ray", "Ringo"]

print("ok")
