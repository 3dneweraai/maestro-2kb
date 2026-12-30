"""How well it knows what comes next in tunes it never saw.

    python3 model/score.py

In bits a note, pitch and length together: one bit less is to be twice as sure
of what the composer wrote. The 43 tunes are ones nothing was learned from and
nothing was chosen by. Beside it are the best table of counts there is for the
same tunes, and the same model trained from nothing with an attention that can
look at no note but the last.
"""

import argparse
import json
import pathlib

import numpy as np

import markov
import net
import train
import tunes as T

HERE = pathlib.Path(__file__).parent


def judge(file, tunes, blind=False):
    kept = np.load(file)
    weights = {n: kept[n].astype(np.float32) for n in kept.files if n != "config"}
    return float(sum(train.measure(net.Net(json.loads(str(kept["config"])), weights), tunes, blind)))


def score():
    learn, kept, last = map(train.ended, T.split(T.load()))
    tried = [(markov.bits(learn, kept, way, order)[0], way, order)
             for way in markov.WAYS for order in range(1, 5)]
    _, way, order = min(tried)
    return {
        "bits": judge(HERE / "weights.npz", last),
        "bits_shut": judge(HERE / "weights.npz", last, blind=True),
        "bits_without": judge(HERE / "without_attention.npz", last),
        "bits_markov": markov.bits(learn, last, way, order)[0],
        "tunes": len(learn) + len(kept) + len(last),
        "tunes_learned": len(learn),
        "tunes_last": len(last),
        "notes_learned": sum(len(rows) - 2 for rows in learn),
    }


def main():
    o = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    o.add_argument("--at-most", type=float, help="fails if it takes more bits than this")
    o = o.parse_args()
    found = score()
    for name, value in found.items():
        print(f"{name:14} {value:.3f}" if isinstance(value, float) else f"{name:14} {value}")
    if o.at_most and found["bits"] > o.at_most:
        raise SystemExit(f"it takes more than {o.at_most} bits a note")


if __name__ == "__main__":
    main()
