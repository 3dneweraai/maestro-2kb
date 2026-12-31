"""Puts the bench in order, by the tool `arrange` of Protobench.

    python3 tools/arrange.py [path of the protobench command]

It never touches the project: it leaves build/protobench/on-a-breadboard and
build/protobench/direct, each with the same circuit laid by the tool, and tells
how many wires each has, how long they are and how often they cross.
"""

import shutil
import sys

from protobench import OUT, ROOT, Bench


def main():
    bench = Bench(sys.argv[1] if len(sys.argv) > 1 else "protobench")
    for way, name in (("breadboard", "on-a-breadboard"), ("direct", "direct")):
        folder = OUT / name
        folder.mkdir(parents=True, exist_ok=True)
        for file in ("project.json", "maestro.hex", "maestro.c"):
            shutil.copy(ROOT / file, folder)
        text, _ = bench.call("arrange", path=str(folder / "project.json"), way=way)
        print(f"{way}: {text}")
        (folder / "told.txt").write_text(text)


if __name__ == "__main__":
    main()
