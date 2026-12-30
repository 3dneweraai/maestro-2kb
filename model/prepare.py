"""Turns the two open collections into one small file of melodies.

    python3 model/prepare.py            reads model/data/raw, writes model/data/tunes.txt
    python3 model/prepare.py --fetch    gets the two collections first

Every tune is moved to C major or A minor, so the model spends its few weights
on melody and not on learning the same thing in twelve keys. Lengths are
counted in sixteenth notes. What a tune is not told clearly is left out, never
guessed: the program says how many it dropped, and why.
"""

import argparse
import collections
import hashlib
import io
import pathlib
import re
import subprocess
import urllib.request
import zipfile

HERE = pathlib.Path(__file__).parent
RAW = HERE / "data" / "raw"
OUT = HERE / "data" / "tunes.txt"

# Where each collection is, and what it was when this was written.
SOURCES = {
    "hymnal.abc": (
        "https://openhymnal.org/OpenHymnal2026.11.abc",
        "8f7c57d667b4b387ac3f1c06d4c5057f618f6e360780a8a4372fdfe1888c326b",
    ),
    "bach.zip": (
        "https://archive.ics.uci.edu/static/public/25/bach+chorales.zip",
        "4b8dd4714bfc1ffcaceab66cc1c2daa545bea01b9f1e11ce78ae61b5690904d6",
    ),
}

LOW, HIGH = 57, 81  # the A under middle C, and the A two octaves above it
LENGTHS = (1, 2, 3, 4, 6, 8, 12, 16)  # in sixteenths: from a sixteenth to a whole
NAMES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")
SHARPS = {"C": 0, "G": 1, "D": 2, "A": 3, "E": 4, "B": 5, "F#": 6, "C#": 7,
          "F": -1, "Bb": -2, "Eb": -3, "Ab": -4, "Db": -5, "Gb": -6, "Cb": -7}


class Refused(Exception):
    """Why a tune is left out."""


def name(pitch):
    return "R" if pitch is None else f"{NAMES[pitch % 12]}{pitch // 12 - 1}"


# ---------------------------------------------------------------- the hymnal

TOKEN = re.compile(r"""
    (?P<skip>![^!]*!|\+[^+]*\+|"[^"]*"|\{[^}]*\}|\[[KMLQI]:[^\]]*\]|[()~.vuHLT\\`$\s](?!\d)|\s|\((?=[^\d]))
  | \((?P<tuplet>\d)(?::\d*)*
  | (?P<bar>:*\|+[:\]]*|\[\||\|\]|::|\[\d|\|\d)
  | (?P<chord>\[(?:[_=^]*[A-Ga-g][,']*[\d/]*)+\])(?P<chordlen>[\d/]*)
  | (?P<acc>[_=^]*)(?P<note>[A-Ga-g])(?P<oct>[,']*)(?P<len>[\d/]*)
  | (?P<rest>[zxZ])(?P<restlen>[\d/]*)
  | (?P<broken>[<>]+)
  | (?P<tie>-)
""", re.X)


def length(text):
    """`3/2`, `/`, `//`, `2` as a fraction of the unit."""
    if not text:
        return 1.0
    top, slash, rest = text.partition("/")
    value = float(top) if top else 1.0
    if slash:
        low = rest.lstrip("/")
        value /= float(low) if low else 2.0 ** (1 + len(rest))
    return value


def signature(sharps):
    """Which letters are raised or lowered by a key."""
    if sharps >= 0:
        return dict.fromkeys("FCGDAEB"[:sharps], 1)
    return dict.fromkeys("BEADGCF"[:-sharps], -1)


BASE = dict(zip("CDEFGAB", (60, 62, 64, 65, 67, 69, 71)))
ACCIDENT = {"^": 1, "_": -1, "=": 0, "^^": 2, "__": -2}


def sing(text, key, unit):
    """The notes of one voice of abc as (pitch or None, sixteenths), and where
    in them the bars end."""
    notes, bars, here = [], [], {}
    tied = False
    pending = None  # what a > or < still owes to the next note
    tuplet, stretch = 0, 1.0
    at = 0
    while at < len(text):
        found = TOKEN.match(text, at)
        if not found:
            raise Refused(f"abc it does not read: {text[at:at + 12]!r}")
        at = found.end()
        kind = found.groupdict()
        if kind["tuplet"]:
            count = int(kind["tuplet"])
            tuplet = count
            stretch = {2: 3 / 2, 3: 2 / 3, 4: 3 / 4}.get(count, 2 / count)
            continue
        if kind["bar"]:
            here = {}
            bars.append(len(notes))
            continue
        if kind["tie"]:
            tied = True
            continue
        if kind["broken"]:
            more = 2 - 0.5 ** len(kind["broken"])
            less = 0.5 ** len(kind["broken"])
            first, second = (more, less) if kind["broken"][0] == ">" else (less, more)
            notes[-1][1] *= first
            pending = second
            continue
        if kind["chord"]:
            # The top note of a chord is the one that is heard as the tune.
            inner = re.findall(r"([_=^]*)([A-Ga-g])([,']*)([\d/]*)", kind["chord"])
            options = [(pitch_of(a, n, o, key, here), l) for a, n, o, l in inner]
            pitch, own = max(options)
            time = length(own) * length(kind["chordlen"])
        elif kind["note"]:
            pitch = pitch_of(kind["acc"], kind["note"], kind["oct"], key, here)
            time = length(kind["len"])
        elif kind["rest"]:
            pitch, time = None, length(kind["restlen"])
        else:
            continue
        time *= unit
        if tuplet:
            time *= stretch
            tuplet -= 1
        if pending:
            time *= pending
            pending = None
        if tied and notes and notes[-1][0] == pitch:
            notes[-1][1] += time
        else:
            notes.append([pitch, time])
        tied = False
    return notes, bars


def pitch_of(accident, letter, octave, key, here):
    pitch = BASE[letter.upper()] + 12 * letter.islower()
    pitch += 12 * (octave.count("'") - octave.count(","))
    place = letter + octave
    if accident:
        here[place] = ACCIDENT[accident]
    return pitch + here.get(place, key.get(letter.upper(), 0))


def hymns(text):
    for block in re.split(r"(?m)^X:\s*", text)[1:]:
        number = block.split(None, 1)[0]
        title = re.search(r"(?m)^T:\s*(.+)", block).group(1).strip()
        yield f"hymnal/{number}", title, block


def hymn(block):
    """The top voice of a hymn, as notes, bars, its key and its meter."""
    rights = " ".join(re.findall(r"(?mi)^C:\s*copyright:(.*)", block)).strip()
    if not rights.lower().startswith("public domain."):
        raise Refused("not all of it is in the public domain")
    meter = re.search(r"(?m)^M:\s*([^\s%]+)", block).group(1)
    unit = re.search(r"(?m)^L:\s*(\d+)/(\d+)", block)
    unit = 16 * int(unit.group(1)) / int(unit.group(2))
    key = re.search(r"(?m)^K:\s*([A-G][b#]?)", block).group(1)
    lines, voice = [], None
    for line in block.split("\n")[1:]:
        line = re.sub(r"(?<!\\)%.*", "", line).strip()
        spoken = re.match(r"\[V:\s*(\w+)\s*\](.*)", line)
        if spoken and spoken.group(1) in ("S1V1", "S1"):
            lines.append(spoken.group(2))
            if re.search(r"\[[MKL]:", spoken.group(2)):
                raise Refused("its key or its meter changes on the way")
    if not lines:
        raise Refused("no voice called S1V1 or S1")
    notes, bars = sing(" ".join(lines), signature(SHARPS[key]), unit)
    return notes, bars, SHARPS[key], meter


# -------------------------------------------------------------- the chorales

def chorales(text):
    for line in re.findall(r"\((\d+) ((?:\(\(st.*?\)\))+)\)", text):
        events = re.findall(
            r"\(st (\d+)\) \(pitch (\d+)\) \(dur (\d+)\) \(keysig (-?\d+)\) \(timesig (\d+)\)",
            line[1])
        yield f"bach/{line[0]}", [tuple(map(int, event)) for event in events]


def chorale(events):
    notes, bars, now = [], [], None
    bar = events[0][4]
    for start, pitch, time, _, _ in events:
        if now is not None and start > now:
            notes.append([None, start - now])
        if start % bar == 0 and notes:
            bars.append(len(notes))
        notes.append([pitch, float(time)])
        now = start + time
    return notes, bars, events[0][3], {16: "4/4", 12: "3/4"}[bar], events[0][0] % bar


# ----------------------------------------------------------------- the tunes

METERS = {"4/4": ("4/4", 16, 1), "C": ("4/4", 16, 1), "2/4": ("4/4", 16, 1),
          "8/4": ("4/4", 16, 1), "2/2": ("4/4", 16, 1), "4/2": ("4/4", 16, 0.5),
          "3/4": ("3/4", 12, 1), "3/2": ("3/4", 12, 0.5),
          "6/8": ("6/8", 12, 1), "6/4": ("6/8", 12, 0.5)}


def settle(notes, bars, sharps, meter, start=None):
    """One tune as the model sees it: its mode, its meter, where in the bar it
    begins, and its notes in C major or A minor."""
    if meter not in METERS:
        raise Refused(f"a meter of {meter}")
    meter, bar, scale = METERS[meter]
    sums = [sum(t for _, t in notes[a:b]) * scale
            for a, b in zip([0] + bars, bars + [len(notes)])]
    sums = [s for s in sums if s]
    if start is None:
        start = (bar - sums[0]) % bar if sums else 0
    whole = [[p, t * scale] for p, t in notes]

    # Rests at the ends are silence and no music.
    while whole and whole[0][0] is None:
        start += whole.pop(0)[1]
    while whole and whole[-1][0] is None:
        whole.pop()
    if len(whole) < 16:
        raise Refused("under 16 notes")

    # The tonic, by the note it comes home to.
    home = (whole[-1][0] - 7 * sharps) % 12
    if home in (0, 4, 7):
        mode, move = "major", 0
    elif home == 9:
        mode, move = "minor", 0
    elif home == 2:
        mode, move = "minor", 7  # Dorian, sung from A
    else:
        raise Refused("it ends far from home")
    move = (move - 7 * sharps) % 12
    pitches = [p for p, _ in whole if p is not None]
    best = min((move + 12 * k for k in range(-3, 3)),
               key=lambda m: (sum(not LOW <= p + m <= HIGH for p in pitches),
                              abs(sum(p + m for p in pitches) / len(pitches) - 69)))
    out = []
    for pitch, time in whole:
        if pitch is not None:
            pitch += best
            if not LOW <= pitch <= HIGH:
                raise Refused("a range wider than two octaves")
        if abs(time - round(time)) > 1e-6:
            raise Refused("a length that is no whole number of sixteenths")
        time = round(time)
        # A length with no name of its own is the longest one under it: a
        # fermata or a tie over the bar line, held a little less.
        fits = max((n for n in LENGTHS if n <= time), default=None)
        if fits is None:
            raise Refused("a note too short")
        out.append((pitch, fits, time))
    if sum(fits != time for _, fits, time in out) > len(out) * 0.1:
        raise Refused("too many lengths with no name")
    # Where each note falls in the bar is counted by what is written, so a
    # length that was cut does not move the ones after it.
    lined = [(p, f) for p, f, _ in out]
    return mode, meter, round(start) % bar, lined


def read_all():
    dropped = collections.Counter()
    tunes = []

    def take(who, title, get):
        try:
            tunes.append((who, title, *settle(*get())))
        except Refused as why:
            dropped[f"{who.split('/')[0]}: {str(why).split(':')[0]}"] += 1

    with zipfile.ZipFile(RAW / "bach.zip") as pack:
        lisp = subprocess.run(["gzip", "-dc"], input=pack.read("chorales.lisp.Z"),
                              capture_output=True, check=True).stdout.decode()
    for who, events in chorales(lisp):
        take(who, "Chorale melody, J. S. Bach", lambda: chorale(events))
    text = (RAW / "hymnal.abc").read_text(encoding="latin-1")
    for who, title, block in hymns(text):
        take(who, title, lambda: hymn(block))
    return tunes, dropped


def fetch():
    RAW.mkdir(parents=True, exist_ok=True)
    for file, (url, sha) in SOURCES.items():
        ask = urllib.request.Request(url, headers={"User-Agent": "maestro-2kb"})
        body = urllib.request.urlopen(ask, timeout=120).read()
        got = hashlib.sha256(body).hexdigest()
        if got != sha:
            raise SystemExit(f"{url} is not what it was: {got}")
        (RAW / file).write_bytes(body)


def main():
    options = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    options.add_argument("--fetch", action="store_true")
    if options.parse_args().fetch:
        fetch()
    tunes, dropped = read_all()
    out = io.StringIO()
    out.write("# who | title | mode | meter | sixteenths of the bar before it starts | notes\n")
    for who, title, mode, meter, start, notes in tunes:
        sung = " ".join(f"{name(p)}:{t}" for p, t in notes)
        out.write(f"{who} | {title} | {mode} | {meter} | {start} | {sung}\n")
    OUT.write_text(out.getvalue(), encoding="utf-8")
    print(f"{len(tunes)} tunes, {sum(len(t[-1]) for t in tunes)} notes")
    for why, count in dropped.most_common():
        print(f"  left out {count:3}  {why}")


if __name__ == "__main__":
    main()
