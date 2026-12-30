"""The drawings of the README, for a light page and for a dark one. Each is
made of what was measured or composed, by `make numbers`."""

import pathlib

import numpy as np

import maestro
import tunes as T

ROOT = pathlib.Path(__file__).parent.parent
LIGHT = dict(page="#ffffff", ink="#191919", soft="#666666", line="#dcdcdc", faint="#f3f3f3",
             blue="#257de0", orange="#f47230", aqua="#00b894", yellow="#f2a600", magenta="#ee7fac",
             violet="#6a4ce2",
             ramp=["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"])
DARK = dict(page="#0d1117", ink="#efefef", soft="#9c9c9c", line="#3a3f46", faint="#171c23",
            blue="#338ced", orange="#e76624", aqua="#00a888", yellow="#d28e05", magenta="#e24d8b",
            violet="#9887ef",
            ramp=["#0e3d7e", "#1757ac", "#2370cd", "#338ced", "#6aabf1", "#9dc8f7", "#cce3fd"])
FONT = "font-family=\"-apple-system,'Segoe UI','Noto Sans',Helvetica,Arial,sans-serif\""


# What the drawings of README.pt-BR.md say.
PORTUGUESE = {
    "The 2,048 bytes of the chip, one square each, where they are":
        "Os 2.048 bytes do chip, um quadrado para cada, no lugar em que estão",
    "The 2048 bytes of memory of the chip": "Os 2048 bytes de memória do chip",
    "What the attention remembers of 32 notes, in 2 layers": "O que a atenção guarda de 32 notas, em 2 camadas",
    "What the two buttons taught it, and the way to it": "O que os botões ensinaram, e o caminho até lá",
    "The note as the model sees it, and its chances": "A nota como o modelo a vê, e as chances dela",
    "The notes on the display": "As notas do display",
    "All other variables": "Todas as outras variáveis",
    "The stack, at its deepest": "A pilha, no ponto mais fundo",
    "Never used": "Nunca usados",
    "What each head looked at to choose a note": "Para onde cada cabeça olhou para escolher uma nota",
    "The notes": "As notas",
    "Darker notes were looked at more": "As notas mais escuras receberam mais atenção",
    "Lighter notes were looked at more": "As notas mais claras receberam mais atenção",
    "How a note goes through the model": "Como uma nota passa pelo modelo",
    "One note in, the next note out": "Entra uma nota, sai a próxima",
    "Its pitch": "A altura", "Its length": "A duração", "a quarter": "semínima",
    "Place in the bar": "No compasso", "third beat": "terceiro tempo", "C5": "Dó 5",
    "32 numbers": "32 números", "Two times": "Duas vezes", "Self-attention": "Autoatenção",
    "2 heads ask 32 notes": "2 cabeças perguntam a", "what matters now": "32 notas o que importa",
    "Neurons": "Neurônios", "64, each looking": "64, cada um atento", "for one thing": "a uma coisa",
    "The next pitch": "A próxima altura", "27 chances, a softmax": "27 chances, um softmax",
    "and a roll of the die": "e um sorteio", "its row is added": "vai junto",
    "And its length": "E a duração", "8 chances, knowing": "8 chances, sabendo", "the pitch": "a altura",
    "The buzzer": "O buzzer", "plays it": "toca a nota", "and it goes back in": "e ela entra de novo",
}


class Sheet:
    portuguese = False

    def __init__(self, width, height, look, title, about):
        self.look, self.width, self.height = look, width, height
        title = self.said(title)
        about = "" if self.portuguese else about
        self.out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
                    f'width="{width}" height="{height}" role="img" {FONT}>'
                    f"<title>{title}</title><desc>{about}</desc>"]

    def said(self, words):
        """Those words in the language of the drawing. A number with a comma in
        it is written the other way around, and one with neither is as it is."""
        if not self.portuguese:
            return words
        if words in PORTUGUESE:
            return PORTUGUESE[words]
        if not any(c.isalpha() for c in words):
            return words.replace(",", ".")
        for ours, theirs in (("Tune ", "Música "), (", note ", ", nota "),
                             (": what it looked at to choose it", ": para onde olhou para escolhê-la"),
                             ("Head ", "Cabeça "), ("the note it chose, ", "a nota escolhida, "),
                             (", at ", ", com ")):
            words = words.replace(ours, theirs)
        return words

    def box(self, x, y, w, h, fill, r=0, line=None):
        stroke = f' stroke="{line}" stroke-width="1.5"' if line else ""
        self.out.append(f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" rx="{r:g}" '
                        f'fill="{fill}"{stroke}/>')

    def text(self, x, y, words, size=14, ink="ink", at="start", bold=False):
        weight = ' font-weight="600"' if bold else ""
        self.out.append(f'<text x="{x:g}" y="{y:g}" font-size="{size}" fill="{self.look[ink]}" '
                        f'text-anchor="{at}"{weight}>{self.said(words)}</text>')

    def path(self, d, ink="soft", width=1.5, arrow=False):
        self.out.append(f'<path d="{d}" fill="none" stroke="{self.look[ink]}" stroke-width="{width}" '
                        'stroke-linecap="round" stroke-linejoin="round"/>')
        if arrow:
            # The head goes the way of the last stretch, which is straight.
            *_, a, b, c, e = map(float, d.replace("M", " ").replace("L", " ").replace(",", " ").split())
            way = np.array([c - a, e - b]) / np.hypot(c - a, e - b)
            side = np.array([-way[1], way[0]])
            tip = np.array([c, e])
            p, q = tip - 8 * way + 4.5 * side, tip - 8 * way - 4.5 * side
            self.out.append(f'<path d="M{c:g},{e:g}L{p[0]:.1f},{p[1]:.1f}L{q[0]:.1f},{q[1]:.1f}Z" '
                            f'fill="{self.look[ink]}"/>')

    def done(self):
        return "\n".join([*self.out, "</svg>"]) + "\n"


# ------------------------------------------------------------ the 2048 bytes

KINDS = {
    "cache": ("What the attention remembers of 32 notes, in 2 layers", "blue"),
    "learned": ("What the two buttons taught it, and the way to it", "orange"),
    "thought": ("The note as the model sees it, and its chances", "aqua"),
    "shown": ("The notes on the display", "yellow"),
    "other": ("All other variables", "magenta"),
    "stack": ("The stack, at its deepest", "violet"),
}
IS = {"labels": "cache", "tales": "cache", "taste": "learned", "trail": "learned", "x": "thought",
      "look": "thought", "odds": "thought", "roll_of": "shown"}


def memory(look, found, variables):
    cell, across, left, top = 12, 64, 72, 44
    s = Sheet(left + across * cell + 8, top + 32 * cell + 128, look, "The 2048 bytes of memory of the chip",
              f"{found['variables']} bytes of variables, {found['stack']} of stack, "
              f"{found['free']} never used")
    s.text(left, 24, "The 2,048 bytes of the chip, one square each, where they are", 16, bold=True)
    # Among the variables there may be a byte with no name, that puts the next
    # one at an even address. It is not free.
    of = ["other"] * found["variables"] + ["free"] * (2048 - found["variables"])
    for at, size, name in variables:
        for n in range(at - 0x100, at - 0x100 + size):
            of[n] = IS.get(name, "other")
    for n in range(2048 - found["stack"], 2048):
        of[n] = "stack"
    count = {kind: of.count(kind) for kind in (*KINDS, "free")}
    for row in range(32):
        y = top + row * cell
        if row % 4 == 0:
            s.text(left - 10, y + 10, f"0x{0x100 + row * across:04x}", 12, "soft", "end")
        start = 0
        while start < across:
            kind, end = of[row * across + start], start
            while end < across and of[row * across + end] == kind:
                end += 1
            fill = look["line"] if kind == "free" else look[KINDS[kind][1]]
            d = "".join(f"M{left + n * cell},{y}h{cell - 2}v{cell - 2}h-{cell - 2}z" for n in range(start, end))
            s.out.append(f'<path d="{d}" fill="{fill}"/>')
            start = end
    y = top + 32 * cell + 28
    legend = [(kind, *KINDS[kind]) for kind in KINDS] + [("free", "Never used", None)]
    for n, (kind, words, ink) in enumerate(legend):
        x, line = left + (n % 2) * 400, y + n // 2 * 24
        s.box(x, line - 10, 11, 11, look[ink] if ink else look["line"])
        s.text(x + 52, line, f"{count[kind]:,}", 13, at="end", bold=True)
        s.text(x + 60, line, words, 13, "soft")
    return s.done()


# ------------------------------------------------- the attention on a phrase

def lit(tune, after):
    """The notes of a tune, and how each head of the last layer looked at them
    to choose the one that comes after so many."""
    model, seen = maestro.Maestro(), []
    model.heat = 15
    real = maestro.softmax
    maestro.softmax = lambda scores: seen.append(real(scores)) or seen[-1]
    try:
        model.start(tune)
        notes, going = [], model.compose()
        while len(notes) < after:
            notes.append(next(going))
        next(going)
    finally:
        maestro.softmax = real
    # The newest is first there, and the last of all is how the tune began.
    heads = [share[::-1][1:] / 255 for share in seen[-model.c["heads"]:]]
    asked = next_note(tune, after)
    return notes, heads, asked


def next_note(tune, after):
    model = maestro.Maestro()
    model.heat = 15
    return model.tune(tune)[after]


def attention(look, tune=1531, after=24):
    notes, heads, asked = lit(tune, after)
    left, unit, width = 110, 8, 860
    total = sum(T.LENGTHS[d] for _, d, *_ in notes) + T.LENGTHS[asked[1]]
    unit = (width - left - 20) / total
    sung = [p for p, *_ in [*notes, asked] if p < T.PITCHES]
    high, low = max(sung), min(sung)
    step, top = 9, 52
    roll = (high - low + 1) * step + 14
    s = Sheet(width, top + roll + 2 * 74 + 34, look, "What each head looked at to choose a note",
              "A phrase it composed as a piano roll, and under each note how much each of the two "
              "heads of the last layer looked at it")
    s.text(left, 24, f"Tune {tune}, note {after + 1}: what it looked at to choose it", 16, bold=True)
    s.text(left - 14, top + roll / 2, "The notes", 13, "soft", "end")
    at, places = left, []
    top_share = max(float(h.max()) for h in heads)
    for n, (pitch, length, *_) in enumerate([*notes, asked]):
        wide = T.LENGTHS[length] * unit
        places.append((at, wide))
        if pitch < T.PITCHES:
            share = sum(float(h[n]) for h in heads) / len(heads) if n < len(notes) else 0
            shade = look["ramp"][min(6, int(share / top_share * 7))]
            s.box(at, top + (high - pitch) * step, wide - 2, step + 3,
                  look["orange"] if n == len(notes) else shade, 3)
        at += wide
    x, wide = places[-1]
    for h, head in enumerate(heads):
        base = top + roll + (h + 1) * 74 - 12
        s.text(left - 14, base - 18, f"Head {h + 1}", 13, "soft", "end")
        s.path(f"M{left},{base + .5}L{at - 2:g},{base + .5}", "line", 1)
        best = int(head.argmax())
        for n, share in enumerate(head):
            x, wide = places[n]
            tall = float(share) / top_share * 46
            if tall >= 1:
                thin = min(wide - 2, 18)
                s.box(x + (wide - 2 - thin) / 2, base - tall, thin, tall, look["blue"], min(2, tall / 2))
        x, wide = places[best]
        s.text(x + (wide - 2) / 2, base - float(head[best]) / top_share * 46 - 5,
               f"{float(head[best]) * 100:.0f}%", 12, at="middle")
    foot = top + roll + 2 * 74 + 14
    s.box(left, foot - 10, 11, 11, look["orange"], 2)
    s.text(left + 18, foot, f"the note it chose, {T.name(asked[0])}, at {asked[2]}%", 13, "soft")
    s.text(left + 300, foot, "Darker notes were looked at more" if look is LIGHT
           else "Lighter notes were looked at more", 13, "soft")
    return s.done()


# ----------------------------------------------------------------- the model

def model(look):
    s = Sheet(900, 392, look, "How a note goes through the model",
              "A note is three rows of weights added up. Two layers of attention and neurons change it. "
              "What comes out chooses a pitch, and then a length knowing the pitch, and that is the next note")
    s.text(24, 28, "One note in, the next note out", 16, bold=True)

    def block(x, y, w, h, name, about, ink=None):
        s.box(x, y, w, h, look["faint"], 8, look[ink] if ink else look["line"])
        s.text(x + w / 2, y + (h / 2 - 3 if about else h / 2 + 5), name, 14, at="middle", bold=True)
        for n, line in enumerate(about):
            s.text(x + w / 2, y + h / 2 + 15 + n * 16, line, 12, "soft", "middle")

    for n, (name, about) in enumerate((("Its pitch", "C5"), ("Its length", "a quarter"),
                                       ("Place in the bar", "third beat"))):
        block(24, 56 + n * 62, 130, 50, name, [about])
        s.path(f"M154,{81 + n * 62}L186,{81 + n * 62}L186,143L206,143" if n != 1 else "M154,143L206,143",
               arrow=n == 1)
    s.out.append(f'<circle cx="218" cy="143" r="11" fill="{look["page"]}" stroke="{look["soft"]}" stroke-width="1.5"/>')
    s.text(218, 148, "+", 15, at="middle")
    s.path("M230,143L262,143", arrow=True)
    s.text(218, 176, "32 numbers", 12, "soft", "middle")

    s.box(262, 48, 390, 190, "none", 10, look["line"])
    s.text(276, 68, "Two times", 12, "soft")
    block(280, 82, 160, 122, "Self-attention", ["2 heads ask 32 notes", "what matters now"], "blue")
    s.path("M440,143L474,143", arrow=True)
    block(474, 82, 160, 122, "Neurons", ["64, each looking", "for one thing"], "blue")
    s.path("M652,143L690,143", arrow=True)
    block(690, 82, 186, 122, "The next pitch", ["27 chances, a softmax", "and a roll of the die"], "orange")
    s.path("M783,204L783,272", arrow=True)
    s.text(795, 243, "its row is added", 12, "soft")
    block(690, 272, 186, 96, "And its length", ["8 chances, knowing", "the pitch"], "orange")
    s.path("M690,320L440,320", arrow=True)
    block(280, 282, 160, 76, "The buzzer", ["plays it"], "aqua")
    s.path("M280,320L89,320L89,232", arrow=True)
    s.text(104, 310, "and it goes back in", 12, "soft")
    return s.done()


def main(found, variables):
    out = ROOT / "docs"
    for Sheet.portuguese, tongue in ((False, ""), (True, "-pt-BR")):
        for name, look in (("light", LIGHT), ("dark", DARK)):
            (out / f"memory-{name}{tongue}.svg").write_text(memory(look, found, variables))
            (out / f"attention-{name}{tongue}.svg").write_text(attention(look))
            (out / f"model-{name}{tongue}.svg").write_text(model(look))
