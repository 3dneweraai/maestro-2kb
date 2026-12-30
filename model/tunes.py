"""The melodies as numbers, and which of them the model never sees."""

import pathlib
import zlib

import numpy as np

HERE = pathlib.Path(__file__).parent
FILE = HERE / "data" / "tunes.txt"

LOW, HIGH = 57, 81
LENGTHS = (1, 2, 3, 4, 6, 8, 12, 16)
METERS = {"4/4": (0, 16), "3/4": (16, 12), "6/8": (28, 12)}

# What a pitch can be: the notes from A3 to A5, a rest, the end of the tune,
# and the two ways a tune begins, which are only ever given and never told.
PITCHES = HIGH - LOW + 1
REST, END = PITCHES, PITCHES + 1
MAJOR, MINOR = PITCHES + 2, PITCHES + 3
P_IN, P_OUT = PITCHES + 4, PITCHES + 2
# A length, or none yet, which is what a beginning has.
D_IN, D_OUT = len(LENGTHS) + 1, len(LENGTHS)
NONE = len(LENGTHS)
PLACES = 40  # sixteenths of a bar: 16 in 4/4, 12 in 3/4 and 12 in 6/8

NAMES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")


def name(pitch):
    return {REST: "rest", END: "end", MAJOR: "major", MINOR: "minor"}.get(
        pitch, f"{NAMES[(pitch + LOW) % 12]}{(pitch + LOW) // 12 - 1}")


def number(text):
    if text == "R":
        return REST
    return NAMES.index(text[:-1]) + 12 * (int(text[-1]) + 1) - LOW


def walk(mode, meter, start, notes):
    """A tune as what goes in, row by row: a pitch, a length, and the place in
    the bar where the note after it falls."""
    first, bar = METERS[meter]
    rows = [(MAJOR if mode == "major" else MINOR, NONE, first + start)]
    at = start
    for pitch, length in notes:
        at = (at + LENGTHS[length]) % bar
        rows.append((pitch, length, first + at))
    return np.array(rows, dtype=np.int32)


def load(file=FILE):
    out = []
    for line in open(file, encoding="utf-8"):
        if line.startswith("#"):
            continue
        who, title, mode, meter, start, sung = line.rstrip("\n").split(" | ")
        notes = [n.split(":") for n in sung.split()]
        notes = [(number(p), LENGTHS.index(int(t))) for p, t in notes]
        out.append((who, title, walk(mode, meter, int(start), notes)))
    return out


def grams(rows, size=7):
    steps = np.diff(rows[1:, 0])
    return {tuple(steps[i:i + size]) for i in range(len(steps) - size + 1)}


def split(tunes):
    """Those to learn from, a tenth to choose among models with, and a tenth
    for the last word, which nothing is ever chosen by. The two collections
    have melodies in common, and one that is on two sides would make a memory
    look like a model: tunes that share steps go to the same side."""
    all_grams = [grams(rows) for _, _, rows in tunes]
    group = list(range(len(tunes)))

    def root(n):
        while group[n] != n:
            n = group[n]
        return n

    where = {}
    for n, mine in enumerate(all_grams):
        for gram in mine:
            where.setdefault(gram, []).append(n)
    shared = {}
    for holders in where.values():
        for a in holders:
            for b in holders:
                if a < b:
                    shared[a, b] = shared.get((a, b), 0) + 1
    for (a, b), count in shared.items():
        if count >= 4:
            group[root(b)] = root(a)
    sides = [], [], []
    for n, tune in enumerate(tunes):
        side = zlib.crc32(tunes[root(n)][0].encode()) % 10
        sides[{0: 2, 1: 1}.get(side, 0)].append(tune)
    return sides
