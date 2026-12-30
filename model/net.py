"""The transformer, in the arithmetic of the chip.

Every number here is a whole number, the same one the ATmega328P has at the
same moment, only kept in a float so that numpy is quick. Training runs this
very arithmetic forward, with its rounding and its overflow stops, and learns
through it backward by looking past the rounding. So nothing is converted at
the end: what was trained is what runs.
"""

import numpy as np

import tunes as T

TOP = 2047.0  # what the most likely choice weighs, before the shares are made
CURVE = np.round(TOP * 2.0 ** (-np.arange(16) / 16))
LN2_16 = np.float32(np.log(2) / 16)  # a unit of a logit is a sixteenth of a bit
SHIFT = 6  # a weight of 64 is 1.0

DEFAULT = dict(width=32, heads=2, head=4, layers=2, inner=64, window=32)


def shapes(c):
    d, k = c["width"], c["heads"] * c["head"]
    out = {"pitch": (T.P_IN, d), "length": (T.D_IN, d), "place": (T.PLACES, d)}
    for n in range(c["layers"]):
        out |= {f"q{n}": (d, k), f"k{n}": (d, k), f"v{n}": (d, k), f"o{n}": (k, d),
                f"near{n}": (c["heads"], c["window"]),
                f"up{n}": (d, c["inner"]), f"lift{n}": (c["inner"],), f"down{n}": (c["inner"], d)}
    out |= {"say": (d, T.P_OUT), "say_b": (T.P_OUT,), "last": (d, T.D_OUT), "last_b": (T.D_OUT,)}
    return out


def start(c, rng):
    p = {}
    for name, shape in shapes(c).items():
        if name[:4] in ("near", "lift") or name.endswith("_b"):
            p[name] = np.zeros(shape, np.float32)
        elif name in ("pitch", "length", "place"):
            p[name] = rng.normal(0, 14, shape).astype(np.float32)
        else:
            size = 64 / np.sqrt(shape[0]) * (0.4 if name[0] in "o" or name[:4] == "down" else 1.0)
            p[name] = rng.normal(0, size, shape).astype(np.float32)
    return p


def whole(p):
    """The weights as they go in flash: a byte each."""
    return {n: np.clip(np.round(w), -127, 127).astype(np.float32) for n, w in p.items()}


def fit(x):
    return np.clip(x, -127, 127)


def scaled(x):
    """A sum of products brought back to a byte: rounded, as (sum + 32) >> 6."""
    return np.floor((x + 32) / 64)


def shares(z):
    """Softmax, in whole numbers and base two. A score 16 lower weighs half."""
    e = z.max(-1, keepdims=True) - z
    e = np.where(np.isfinite(e), e, 1e6)
    e = np.minimum(e, 16 * 11).astype(np.int32)
    w = np.floor(np.floor(CURVE[e & 15] / 2.0 ** (e >> 4)) / 8)
    return np.floor(w * 255 / w.sum(-1, keepdims=True)).astype(np.float32)


class Net:
    def __init__(self, config, params, drop=0.0, rng=None):
        self.c, self.p, self.drop, self.rng = config, params, drop, rng

    def mask(self, shape):
        if not self.drop:
            return None
        keep = 1 - self.drop
        return (self.rng.random(shape) < keep).astype(np.float32) / np.float32(keep)

    def forward(self, rows, blind=False):
        """`rows` is (tunes, notes, 3). Answers the logits of the pitch and the
        length of what comes next. `blind` lets each note look at itself only."""
        c, w = self.c, whole(self.p)
        B, N, _ = rows.shape
        self.w, self.tape = w, []
        self.rows = rows
        raw = w["pitch"][rows[..., 0]] + w["length"][rows[..., 1]] + w["place"][rows[..., 2]]
        x = fit(raw)
        self.in_ok = np.abs(raw) <= 127
        age = np.arange(N)[:, None] - np.arange(N)[None]
        seen = (age >= 0) & (age < (1 if blind else c["window"]))
        self.age = np.clip(age, 0, c["window"] - 1)
        self.seen = seen
        self.looks = []
        H, K = c["heads"], c["head"]
        for n in range(c["layers"]):
            t = {"x": x}
            for name in "qkv":
                raw = scaled(x @ w[name + str(n)])
                t[name + "ok"] = np.abs(raw) <= 127
                t[name] = fit(raw)
            q, k, v = (t[s].reshape(B, N, H, K).transpose(0, 2, 1, 3) for s in "qkv")
            z = np.floor(q @ k.transpose(0, 1, 3, 2) / 64) + w[f"near{n}"][:, self.age]
            a = shares(np.where(seen, z, -np.inf))
            self.looks.append(a)
            t["a"] = a
            got = np.floor((a @ v + 128) / 256)
            t["got"] = got = got.transpose(0, 2, 1, 3).reshape(B, N, H * K)
            raw = scaled(got @ w[f"o{n}"])
            t["ook"] = np.abs(raw) <= 127
            t["om"] = m = self.mask(raw.shape)
            y = fit(raw) if m is None else fit(raw) * m
            t["aok"] = np.abs(x + y) <= 127
            x = t["mid"] = fit(x + y)
            raw = scaled(x @ w[f"up{n}"]) + w[f"lift{n}"]
            t["uok"] = (raw > 0) & (raw <= 127)
            t["h"] = h = np.clip(raw, 0, 127)
            raw = scaled(h @ w[f"down{n}"])
            t["dok"] = np.abs(raw) <= 127
            t["dm"] = m = self.mask(raw.shape)
            y = fit(raw) if m is None else fit(raw) * m
            t["bok"] = np.abs(x + y) <= 127
            x = fit(x + y)
            self.tape.append(t)
        self.x = x
        self.zp = scaled(x @ w["say"]) + w["say_b"]
        # The length is told knowing the pitch: the one that did come.
        told = np.zeros(rows.shape[:2], np.int32)
        told[:, :-1] = rows[:, 1:, 0]
        self.told = told
        raw = x + w["pitch"][told]
        self.lok = np.abs(raw) <= 127
        self.x2 = fit(raw)
        self.zd = scaled(self.x2 @ w["last"]) + w["last_b"]
        return self.zp, self.zd

    def loss(self, rows, count):
        """Bits each note took, and what is needed to go backward. `count` says
        which rows are followed by something."""
        zp, zd = self.forward(rows)
        want_p = np.zeros(count.shape, np.int32)
        want_p[:, :-1] = rows[:, 1:, 0]
        want_d = np.zeros(count.shape, np.int32)
        want_d[:, :-1] = np.minimum(rows[:, 1:, 1], T.D_OUT - 1)
        has_d = count & (want_p != T.END)
        total = count.sum()
        lp, self.gp = cross(zp, want_p, count, total)
        ld, self.gd = cross(zd, want_d, has_d, total)
        return lp, ld

    def backward(self):
        c, w, g = self.c, self.w, {}
        B, N, _ = self.rows.shape
        d = c["width"]
        flat = lambda a: a.reshape(-1, a.shape[-1])
        g["say"], g["say_b"] = flat(self.x).T @ flat(self.gp) / 64, flat(self.gp).sum(0)
        g["last"], g["last_b"] = flat(self.x2).T @ flat(self.gd) / 64, flat(self.gd).sum(0)
        gx2 = (self.gd @ w["last"].T / 64) * self.lok
        gx = self.gp @ w["say"].T / 64 + gx2
        g["pitch"] = np.zeros_like(w["pitch"])
        np.add.at(g["pitch"], self.told.ravel(), flat(gx2))
        H, K = c["heads"], c["head"]
        for n in reversed(range(c["layers"])):
            t = self.tape[n]
            gx = gx * t["bok"]
            gy = gx * t["dok"] if t["dm"] is None else gx * t["dok"] * t["dm"]
            g[f"down{n}"] = flat(t["h"]).T @ flat(gy) / 64
            gh = (gy @ w[f"down{n}"].T / 64) * t["uok"]
            g[f"up{n}"], g[f"lift{n}"] = flat(t["mid"]).T @ flat(gh) / 64, flat(gh).sum(0)
            gx = (gx + gh @ w[f"up{n}"].T / 64) * t["aok"]
            gy = gx * t["ook"] if t["om"] is None else gx * t["ook"] * t["om"]
            g[f"o{n}"] = flat(t["got"]).T @ flat(gy) / 64
            gg = (gy @ w[f"o{n}"].T / 64).reshape(B, N, H, K).transpose(0, 2, 1, 3)
            q, k, v = (t[s].reshape(B, N, H, K).transpose(0, 2, 1, 3) for s in "qkv")
            a = t["a"] / 256
            gv = a.transpose(0, 1, 3, 2) @ gg
            ga = gg @ v.transpose(0, 1, 3, 2)
            gz = a * (ga - (a * ga).sum(-1, keepdims=True)) * LN2_16
            near = np.zeros_like(w[f"near{n}"])
            for h in range(H):
                near[h] = np.bincount(self.age.ravel(), gz[:, h].sum(0).ravel(), c["window"])
            g[f"near{n}"] = near
            gq = gz @ k / 64
            gk = gz.transpose(0, 1, 3, 2) @ q / 64
            for name, part in (("q", gq), ("k", gk), ("v", gv)):
                part = part.transpose(0, 2, 1, 3).reshape(B, N, H * K) * t[name + "ok"]
                g[name + str(n)] = flat(t["x"]).T @ flat(part) / 64
                gx = gx + part @ w[name + str(n)].T / 64
        gx = gx * self.in_ok
        np.add.at(g["pitch"], self.rows[..., 0].ravel(), flat(gx))
        for name, column in (("length", 1), ("place", 2)):
            g[name] = np.zeros_like(w[name])
            np.add.at(g[name], self.rows[..., column].ravel(), flat(gx))
        return g


def cross(z, want, count, total):
    z = z * LN2_16
    z = z - z.max(-1, keepdims=True)
    p = np.exp(z)
    p /= p.sum(-1, keepdims=True)
    hit = np.take_along_axis(p, want[..., None], -1)[..., 0]
    bits = float(-(np.log2(np.maximum(hit, 1e-9)) * count).sum() / total)
    g = p.copy()
    np.put_along_axis(g, want[..., None], hit[..., None] - 1, -1)
    return bits, (g * count[..., None] / total * LN2_16).astype(np.float32)
