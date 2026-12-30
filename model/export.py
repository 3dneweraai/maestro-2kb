"""Writes the weights at the end of maestro.c, a line for each row.

    python3 model/export.py [weights.npz]
"""

import json
import pathlib
import re
import sys

import numpy as np

HERE = pathlib.Path(__file__).parent
CHIP = HERE.parent / "maestro.c"
MARK = "// All that it learned, from here to the end. model/export.py writes it.\n"
# The name of each table on the chip, and here. Where a row of the chip is all
# that goes into one number, the table here is on its side.
LAYER = (("ask", "q", 1), ("label", "k", 1), ("tell", "v", 1), ("join", "o", 1),
         ("near", "near", 0), ("up", "up", 1), ("lift", "lift", 0), ("down", "down", 1))


def rows(table, side):
    table = np.atleast_2d(table.T if side else table)
    return [", ".join(str(int(v)) for v in row) for row in table]


def field(name, table, side=0):
    lines = rows(table, side)
    if table.ndim == 1:
        return f"/* {name} */ {{{lines[0]}}}"
    return f"/* {name} */ {{\n" + ",\n".join(f"{{{line}}}" for line in lines) + "}"


def main():
    file = np.load(sys.argv[1] if len(sys.argv) > 1 else HERE / "weights.npz")
    config = json.loads(str(file["config"]))
    parts = [field(n, file[n]) for n in ("pitch", "length", "place")]
    layers = []
    for n in range(config["layers"]):
        layers.append("{" + ",\n".join(field(c, file[f"{h}{n}"], s) for c, h, s in LAYER) + "}")
    parts.append("/* layer */ {\n" + ",\n".join(layers) + "}")
    parts += [field("say", file["say"], 1), field("say_lift", file["say_b"]),
              field("last", file["last"], 1), field("last_lift", file["last_b"])]
    text = CHIP.read_text()
    head, mark, _ = text.partition(MARK)
    for name, key in (("WIDTH", "width"), ("LAYERS", "layers"), ("HEADS", "heads"),
                      ("HEAD", "head"), ("INNER", "inner"), ("WINDOW", "window")):
        head = re.sub(rf"(?m)^#define {name} \d+", f"#define {name} {config[key]}", head)
    body = "const struct Model model PROGMEM = {\n" + ",\n".join(parts) + "};\n"
    CHIP.write_text(head + mark + "\n" + body)
    count = sum(file[n].size for n in file.files if n != "config")
    print(f"{count} weights written in {CHIP.name}")


if __name__ == "__main__":
    main()
