"""Whether the two buttons change what it composes, and which way.

    python3 tests/taste.py

Three listeners who are programs, each with a taste of its own, hear it play
and press "more" when the last eight notes were to their taste and "less" when
they were not, 60 times. Each does it to eight chips, that play different
tunes. Then nobody presses anything, and each chip plays the same 40 tunes as
one that was never taught. It ends in failure if a taste did not move the music
its way, by more than twice what chance explains.
"""

import multiprocessing
import pathlib
import sys

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent / "model"))
import maestro  # noqa: E402
import tunes as T  # noqa: E402

CHIPS, PRESSES, TUNES = 8, 60, 40


def height(notes):
    sung = [p + T.LOW for p, *_ in notes if p < T.PITCHES]
    return float(np.mean(sung)) if sung else 69.0


def breath(notes):
    return float(np.mean([T.LENGTHS[d] for _, d, *_ in notes]))


LISTENERS = {
    "likes it high": (height, 1, 70, "the mean note, as MIDI counts them"),
    "likes it low": (height, -1, 70, "the mean note, as MIDI counts them"),
    "likes long notes": (breath, 1, 4.6, "the mean length, in sixteenths"),
}


def teach(model, hears, way, middle, number):
    presses = 0
    while presses < PRESSES:
        number += 1
        model.start(number)
        heard = []
        for note in model.compose():
            heard.append(note)
            if len(heard) % 8 == 0 and presses < PRESSES:
                model.learn(1 if (hears(heard[-8:]) - middle) * way > 0 else -1)
                presses += 1


def play(model, hears):
    return np.array([hears(model.tune(number)) for number in range(1, TUNES + 1)])


def moved(job):
    """How far each tune moved on one chip, and where they were before."""
    name, chip = job
    hears, way, middle, _ = LISTENERS[name]
    model = maestro.Maestro()
    model.heat = 14
    before = play(model, hears)
    teach(model, hears, way, middle, 5000 + 2000 * chip)
    return before, play(model, hears) - before


def main():
    jobs = [(name, chip) for name in LISTENERS for chip in range(CHIPS)]
    with multiprocessing.Pool() as pool:
        found = dict(zip(jobs, pool.map(moved, jobs, chunksize=1)))
    is_right = True
    for name, (_, way, _, what) in LISTENERS.items():
        before = found[name, 0][0].mean()
        chips = np.array([found[name, chip][1].mean() for chip in range(CHIPS)])
        error = chips.std(ddof=1) / CHIPS ** 0.5
        is_right &= chips.mean() * way > 2 * error
        print(f"{name}: {what}, went from {before:.2f} to {before + chips.mean():.2f}, give or take "
              f"{error:.2f}; the right way on {(chips * way > 0).sum()} chips of {CHIPS}")
    if not is_right:
        raise SystemExit("a taste did not move the music its way")


if __name__ == "__main__":
    main()
