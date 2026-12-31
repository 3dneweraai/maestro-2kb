"""The reference: maestro.c again, in Python, note by note.

    python3 model/maestro.py 42              the notes of tune 42
    python3 model/maestro.py 42 --heat 8     the same, stricter
    python3 model/maestro.py 42 --wav a.wav  to listen to

It is written from the same description as the firmware and not from its code,
with whole numbers only. tests/proof.py asks both for the same tunes, and every
note, every length and every chance has to be the same.
"""

import argparse
import json
import pathlib
import struct
import wave

import numpy as np

import tunes as T

HERE = pathlib.Path(__file__).parent
CURVE = [round(2047 * 2 ** (-n / 16)) for n in range(16)]
# (major or minor, where its meter is among the places, its bar, where it starts)
OPENINGS = (
    [(T.MAJOR, 0, 16, 0)] * 4 + [(T.MAJOR, 0, 16, 12)] * 4
    + [(T.MAJOR, 16, 12, 0)] + [(T.MAJOR, 16, 12, 8)] * 2 + [(T.MAJOR, 28, 12, 10)]
    + [(T.MINOR, 0, 16, 0)] + [(T.MINOR, 0, 16, 12)] * 2 + [(T.MINOR, 16, 12, 8)])
FEWEST = 12  # notes in a tune before it may end


def fit(v):
    return np.clip(v, -127, 127)


def toward_zero(a, b):
    """Division as C does it."""
    return np.sign(a) * (np.abs(a) // b)


def weigh(behind):
    return 0 if behind >= 176 else CURVE[behind & 15] >> (behind >> 4)


def softmax(scores):
    best = max(scores)
    weights = [weigh(best - s) >> 3 for s in scores]
    total = sum(weights)
    return np.array([w * 255 // total for w in weights])


class Maestro:
    def __init__(self, file=HERE / "weights.npz"):
        kept = np.load(file)
        self.c = json.loads(str(kept["config"]))
        self.w = {n: kept[n].astype(np.int64) for n in kept.files if n != "config"}
        self.taste = np.zeros(self.c["width"], np.int64)
        self.trail = np.zeros(self.c["width"], np.int64)
        self.heat = 16

    def row(self, name, x):
        return x @ self.w[name] + 32 >> 6

    # ------------------------------------------------------------ the model

    def think(self, pitch, length, place):
        c, w = self.c, self.w
        x = fit(w["pitch"][pitch] + w["length"][length] + w["place"][place])
        for n in range(c["layers"]):
            question = fit(self.row(f"q{n}", x))
            self.labels[n].insert(0, fit(self.row(f"k{n}", x)))
            self.tales[n].insert(0, fit(self.row(f"v{n}", x)))
            del self.labels[n][c["window"]:], self.tales[n][c["window"]:]
            heard, self.look = [], np.zeros(len(self.labels[n]), np.int64)
            for h in range(c["heads"]):
                part = slice(h * c["head"], (h + 1) * c["head"])
                score = [(int(question[part] @ label[part]) >> 6) + int(w[f"near{n}"][h, age])
                         for age, label in enumerate(self.labels[n])]
                share = softmax(score)
                self.look += share // c["heads"]
                heard.append(share @ np.array([t[part] for t in self.tales[n]]) + 128 >> 8)
            x = fit(x + fit(self.row(f"o{n}", np.concatenate(heard))))
            neurons = np.clip(self.row(f"up{n}", x) + w[f"lift{n}"], 0, 127)
            x = fit(x + fit(self.row(f"down{n}", neurons)))
        self.x = fit(x + (self.taste >> 4))

    # ----------------------------------------------------------- the choice

    def roll(self):
        d = self.dice
        d ^= d << 7 & 0xFFFF
        d ^= d >> 9
        d ^= d << 8 & 0xFFFF
        self.dice = d
        return d

    def choose(self, name, banned=None):
        score = [int(s) for s in self.row(name, self.x) + self.w[name + "_b"]]
        best = max(s for n, s in enumerate(score) if n != banned)
        cold = 256 // self.heat
        weights = [0 if n == banned else weigh(min(best - s, 1000) * cold >> 4)
                   for n, s in enumerate(score)]
        total = sum(weights)
        at = self.roll() * total >> 16
        chosen = 0
        while at >= weights[chosen]:
            at -= weights[chosen]
            chosen += 1
        self.odds = np.array([w * 255 // total for w in weights])
        return chosen, weights[chosen] * 100 // total

    # --------------------------------------------------------- the learning

    def regret(self, name, chosen, pull):
        w = self.w[name]
        return fit(pull + (255 * w[:, chosen] - w @ self.odds >> 9))

    def remember(self, pull):
        self.trail += pull - toward_zero(self.trail, 8)

    def learn(self, reward):
        self.taste = np.clip(self.taste + reward * self.trail, -1023, 1023)

    # ------------------------------------------------------------- the tune

    def open(self, opening):
        mode, self.first, self.bar, self.at = opening
        self.labels = [[] for _ in range(self.c["layers"])]
        self.tales = [[] for _ in range(self.c["layers"])]
        self.trail[:] = 0
        self.think(mode, T.NONE, self.first + self.at)

    def follow(self, pitch, length):
        self.at = (self.at + T.LENGTHS[length]) % self.bar
        self.think(pitch, length, self.first + self.at)

    def start(self, tune):
        self.dice = (tune * 40503 ^ 0x2B5D) & 0xFFFF or 1
        for _ in range(3):
            self.roll()
        self.open(OPENINGS[self.roll() >> 12])

    def compose(self, longest=250):
        """Goes on with the tune, a note at a time: its pitch, its length and
        how likely each was, in percent. It learns from a note once it was heard,
        which is when it is asked for the next."""
        for count in range(longest):
            pull = np.zeros(self.c["width"], np.int64)
            pitch, likely = self.choose("say", T.END if count < FEWEST else None)
            pull = self.regret("say", pitch, pull)
            self.x = fit(self.x + self.w["pitch"][pitch])
            length, sure = self.choose("last")
            pull = self.regret("last", length, pull)
            if pitch == T.END:
                return
            yield pitch, length, likely, sure
            self.remember(pull)
            self.follow(pitch, length)

    def tune(self, number):
        self.start(number)
        return list(self.compose())


def sound(notes, file, beat=0.125, rate=22050):
    """A square wave, as the buzzer has it, a little softer."""
    out = []
    for pitch, length, *_ in notes:
        count = int(T.LENGTHS[length] * beat * rate)
        time = np.arange(count) / rate
        wave_ = np.zeros(count)
        if pitch < T.PITCHES:
            hertz = 440 * 2 ** ((pitch + T.LOW - 69) / 12)
            wave_ = np.where(time * hertz % 1 < 0.5, 0.2, -0.2)
            wave_[-int(0.03 * rate):] = 0
        out.append(wave_)
    body = (np.concatenate(out) * 32767).astype("<i2").tobytes()
    with wave.open(str(file), "wb") as f:
        f.setparams((1, 2, rate, 0, "NONE", ""))
        f.writeframes(body)


def main():
    o = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    o.add_argument("tune", type=int, nargs="+")
    o.add_argument("--heat", type=int, default=14, help="sixteenths: 16 is as it learned")
    o.add_argument("--weights", default=str(HERE / "weights.npz"))
    o.add_argument("--wav")
    o = o.parse_args()
    maestro = Maestro(o.weights)
    maestro.heat = o.heat
    for number in o.tune:
        notes = maestro.tune(number)
        print(f"tune {number}:", " ".join(f"{T.name(p)}:{T.LENGTHS[d]}" for p, d, *_ in notes))
        if o.wav:
            sound(notes, o.wav)


if __name__ == "__main__":
    main()
