"""Compares what a machine said with what the reference composes, note by note.

    python3 tests/proof.py heard.txt [more.txt ...]

Each file is what came by the serial port of the chip: of simavr, of
Protobench, of a real Uno, from its start. The reference is given the same
numbers, the same heat, the same phrases of the person and the same presses of
the two buttons, and every note, every length and every chance it makes has to
be the one that was heard. One that is not is a failure.
"""

import pathlib
import re
import sys

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent / "model"))
import maestro  # noqa: E402
import tunes as T  # noqa: E402

NOTE = re.compile(r"pitch:(\d+),length:(\d+),chance:(\d+),sure:(\d+),heat:(\d+)")


def check(text, taste=None):
    """How many tunes, notes, and presses of the buttons were the same."""
    model = maestro.Maestro()
    if taste is not None:
        model.taste = np.array(taste)
    tunes = notes = presses = 0
    going, pressed = iter(()), []

    def turn():
        """The next note is chosen while the one before sounds. So what a person
        does meanwhile is heard only after that choice, as on the chip, and that
        is so too when they stop the tune and the choice is never played."""
        note = next(going, None)
        for press in pressed:
            press()
        pressed.clear()
        return note

    # The last line may have been cut in the middle.
    for line in text.replace("\r", "").split("\n")[:-1]:
        if match := re.fullmatch(r"tune (\d+)", line):
            turn()
            model.start(int(match[1]))
            going, tunes, title = model.compose(), tunes + 1, line
        elif line == "listening":
            turn()
            model.open(maestro.OPENINGS[0])
            going, tunes, title = model.compose(), tunes + 1, "a phrase"
        elif match := re.fullmatch(r"you=(\d+)/(\d+)", line):
            model.follow(int(match[1]) - T.LOW, T.LENGTHS.index(int(match[2])))
        elif line in ("more", "less"):
            pressed.append(lambda way=1 if line == "more" else -1: model.learn(way))
            presses += 1
        elif line == "forgot":
            pressed.append(lambda: model.taste.fill(0))
        elif match := NOTE.fullmatch(line):
            pitch, length, chance, sure, model.heat = map(int, match.groups())
            heard = (pitch - T.LOW if pitch else T.REST, T.LENGTHS.index(length), chance, sure)
            right = turn()
            if heard != right:
                raise SystemExit(f"{title}, note {notes + 1} of all: heard {heard}, "
                                 f"and the reference has {right}")
            notes += 1
    return tunes, notes, presses


def main():
    for file in sys.argv[1:]:
        tunes, notes, presses = check(pathlib.Path(file).read_text(errors="replace"))
        if not notes:
            raise SystemExit(f"{file}: no tune in it")
        print(f"{file}: {tunes} tunes, {notes} notes, {presses} presses of the buttons, "
              "all equal to the reference")


if __name__ == "__main__":
    main()
