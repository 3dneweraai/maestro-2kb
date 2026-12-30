"""What tables of counts do on the same tunes, to know what attention is worth.

    python3 model/markov.py

A Markov chain tells the next note from the last ones, by how often it came
after them. Its longest contexts lean on the shorter ones for what they never
saw (Witten and Bell's way). It has as much memory as it likes: no chip is
asked to hold it. Every chain here knows the place in the bar, as the model
does. Several ways of leaning are tried, the tunes to choose by say which is
the best, and that one is what the model is compared with.
"""

import collections
import math

import train
import tunes as T


class Chain:
    def __init__(self, choices):
        self.choices = choices
        self.seen = collections.defaultdict(collections.Counter)

    def add(self, contexts, what):
        for context in contexts:
            self.seen[context][what] += 1

    def chance(self, contexts, what):
        p = 1 / self.choices
        for context in contexts:
            counts = self.seen.get(context)
            if counts:
                kinds, total = len(counts), sum(counts.values())
                p = (counts[what] + kinds * p) / (total + kinds)
        return p


# How the contexts of a pitch are laid from the least to the most: `last(k)` is
# the last k pitches.
WAYS = {
    "place, then pitches": lambda place, last, order:
        [(), (place,)] + [last(k) for k in range(1, order + 1)]
        + [(place, last(k)) for k in range(1, order + 1)],
    "pitches, place with one": lambda place, last, order:
        [(), last(1), (place, last(1))] + [last(k) for k in range(2, order + 1)],
    "pitches, place with each": lambda place, last, order:
        [()] + [c for k in range(1, order + 1) for c in (last(k), (place, last(k)))],
}


def steps(rows, way, order):
    """For each note: the contexts of its pitch, and of its length."""
    rows = [tuple(map(int, row)) for row in rows]
    for n in range(len(rows) - 1):
        place = rows[n][2]
        pitch, length = rows[n + 1][:2]
        of = lambda what: lambda k: tuple(r[what] for r in rows[max(0, n - k + 1):n + 1])  # noqa: E731
        a = WAYS[way](place, of(0), order)
        b = [(), (place,), (place, of(1)(1))] + [(place, pitch, of(1)(k)) for k in range(1, order + 1)]
        yield list(enumerate(a)), pitch, list(enumerate(b)), length


def bits(learn, kept, way, order):
    pitches, lengths = Chain(T.P_OUT), Chain(T.D_OUT)
    for rows in learn:
        for a, pitch, b, length in steps(rows, way, order):
            pitches.add(a, pitch)
            if pitch != T.END:
                lengths.add(b, length)
    total = notes = 0
    for rows in kept:
        for a, pitch, b, length in steps(rows, way, order):
            total -= math.log2(pitches.chance(a, pitch))
            if pitch != T.END:
                total -= math.log2(lengths.chance(b, length))
            notes += 1
    return total / notes, sum(len(c) for chain in (pitches, lengths) for c in chain.seen.values())


def main():
    learn, kept, last = map(train.ended, T.split(T.load()))
    tried = []
    for way in WAYS:
        for order in range(1, 5):
            tried.append((bits(learn, kept, way, order)[0], way, order))
            print(f"{way}, order {order}: {tried[-1][0]:.3f} bits a note on the tunes to choose by")
    _, way, order = min(tried)
    cost, held = bits(learn, last, way, order)
    print(f"The best chain: {way}, order {order}. The last word, on {len(last)} tunes nothing was "
          f"chosen by: {cost:.3f} bits a note, with {held} counts kept")


if __name__ == "__main__":
    main()
