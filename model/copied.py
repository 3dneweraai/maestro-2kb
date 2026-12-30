"""Whether it composes or copies.

    python3 model/copied.py

For each of 100 tunes it composes, the longest stretch, the same notes with the
same lengths, that is also in some tune it learned from. Beside it, the same
for the real tunes it never saw: melodies of one kind share stretches, whoever
writes them.
"""

import multiprocessing

import numpy as np

import maestro
import tunes as T


def compose(number):
    model = maestro.Maestro()
    model.heat = 14
    return [(p, d) for p, d, *_ in model.tune(number)]


def stretches(notes, size):
    return {tuple(notes[n:n + size]) for n in range(len(notes) - size + 1)}


def longest(tunes, known):
    out = []
    for notes in tunes:
        size = 0
        while size + 1 in known and stretches(notes, size + 1) & known[size + 1]:
            size += 1
        out.append(size)
    return np.array(out)


def copied():
    learn, _, last = [[[tuple(map(int, r[:2])) for r in rows[1:]] for *_, rows in side]
                      for side in T.split(T.load())]
    known = {size: set().union(*(stretches(notes, size) for notes in learn)) for size in range(1, 60)}
    with multiprocessing.Pool() as pool:
        own = longest(pool.map(compose, range(1, 101)), known)
    real = longest(last, known)
    return {"copied_median": int(np.median(own)), "copied_most": int(own.max()),
            "copied_real_median": int(np.median(real)), "copied_real_most": int(real.max())}


if __name__ == "__main__":
    for name, value in copied().items():
        print(f"{name:20} {value}")
