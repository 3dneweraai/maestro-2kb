"""Trains the model from nothing.

    python3 model/train.py                 writes model/weights.npz
    python3 model/train.py --tunes my.txt  the same, on melodies of your own
"""

import argparse
import json
import pathlib
import time

import numpy as np

import net
import tunes as T

HERE = pathlib.Path(__file__).parent


def pack(batch):
    long = max(len(rows) for rows in batch)
    rows = np.zeros((len(batch), long, 3), np.int32)
    count = np.zeros((len(batch), long), bool)
    for n, tune in enumerate(batch):
        rows[n, :len(tune)] = tune
        count[n, :len(tune) - 1] = True
    return rows, count


def deal(learn, rng):
    """All the tunes in hands of 32, those of about one length together: less
    is spent on what is after the end of the short ones."""
    size = np.array([len(rows) for rows in learn]) * rng.uniform(0.8, 1.25, len(learn))
    line = np.argsort(size)
    hands = [line[n:n + 32] for n in range(0, len(line), 32)]
    return [hands[n] for n in rng.permutation(len(hands))]


def ended(tunes):
    """Each tune with its end told, so the model learns to stop."""
    out = []
    for _, _, rows in tunes:
        out.append(np.vstack([rows, [[T.END, T.NONE, rows[-1, 2]]]]).astype(np.int32))
    return out


def measure(model, tunes, blind=False):
    pitch = length = notes = 0
    for n in range(0, len(tunes), 32):
        rows, count = pack(tunes[n:n + 32])
        if blind:
            seen = model.forward
            model.forward = lambda r: seen(r, blind=True)
        p, d = model.loss(rows, count)
        if blind:
            del model.forward
        pitch, length, notes = pitch + p * count.sum(), length + d * count.sum(), notes + count.sum()
    return pitch / notes, length / notes


def main():
    o = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    o.add_argument("--tunes", default=str(T.FILE))
    o.add_argument("--out", default=str(HERE / "weights.npz"))
    o.add_argument("--steps", type=int, default=6000)
    o.add_argument("--rate", type=float, default=0.35)
    o.add_argument("--drop", type=float, default=0.2)
    o.add_argument("--decay", type=float, default=0.02)
    o.add_argument("--seed", type=int, default=1)
    for name, value in net.DEFAULT.items():
        o.add_argument(f"--{name}", type=int, default=value)
    o = o.parse_args()
    config = {name: getattr(o, name) for name in net.DEFAULT}

    learn, kept, last = map(ended, T.split(T.load(o.tunes)))
    rng = np.random.default_rng(o.seed)
    p = net.start(config, rng)
    print(f"{len(learn)} tunes to learn from, {len(kept)} to choose by, {len(last)} for the last word; "
          f"{sum(w.size for w in p.values())} weights; {config}", flush=True)
    model = net.Net(config, p, o.drop, rng)
    # What is kept is not the weights of a moment but their mean of late, which
    # is steadier.
    mean = {n: w.copy() for n, w in p.items()}
    judge = net.Net(config, mean)
    first = {n: np.zeros_like(w) for n, w in p.items()}
    second = {n: np.zeros_like(w) for n, w in p.items()}
    best, begun = (9e9, None), time.time()
    order = []
    for step in range(1, o.steps + 1):
        if not order:
            order = deal(learn, rng)
        rows, count = pack([learn[n] for n in order.pop()])
        model.loss(rows, count)
        g = model.backward()
        rate = o.rate * min(1, step / 200) * (0.5 + 0.5 * np.cos(np.pi * step / o.steps)) + 0.002
        size = np.sqrt(sum(float((v * v).sum()) for v in g.values()))
        hold = min(1.0, 0.02 / (size + 1e-9))
        for n in p:
            v = g[n] * hold
            first[n] += 0.1 * (v - first[n])
            second[n] += 0.01 * (v * v - second[n])
            up = first[n] / (1 - 0.9 ** step) / (np.sqrt(second[n] / (1 - 0.99 ** step)) + 1e-8)
            p[n] -= rate * (up + (o.decay * p[n] if p[n].ndim > 1 else 0))
            np.clip(p[n], -127, 127, out=p[n])
            mean[n] += max(0.005, 1 / step) * (p[n] - mean[n])
        if step % 250 == 0 or step == o.steps:
            a, b = measure(judge, kept)
            c, d = measure(judge, learn[:len(kept)])
            print(f"{step:6} {time.time() - begun:5.0f}s  unseen {a + b:.3f} bits a note "
                  f"(pitch {a:.3f}, length {b:.3f})  learned {c + d:.3f}  grad {size:.4f}", flush=True)
            if a + b < best[0]:
                best = (a + b, {n: w.astype(np.int8) for n, w in net.whole(mean).items()})
    np.savez_compressed(o.out, config=json.dumps(config), **best[1])
    judge = net.Net(config, {n: w.astype(np.float32) for n, w in best[1].items()})
    print(f"best {best[0]:.3f}. The last word, on {len(last)} tunes nothing was chosen by: "
          f"{sum(measure(judge, last)):.3f} bits a note, and {sum(measure(judge, last, blind=True)):.3f} "
          "with its attention shut")


if __name__ == "__main__":
    main()
