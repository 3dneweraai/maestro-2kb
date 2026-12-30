"""Measures maestro, and writes what it found where people read it.

    make numbers

Nothing in the README is typed by hand. A number there is between two marks,
<!--n:flash-->21,456<!--/n-->, and this fills them from docs/numbers.json, which it
makes first: from the program itself, from what simavr counted while the notes
were proved, and from the tunes the model never saw. Then it makes the drawings.
"""

import json
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).parent.parent
sys.path[:0] = [str(ROOT / "model"), str(ROOT / "test"), str(ROOT / "tools")]
import copied  # noqa: E402
import draw  # noqa: E402
import proof  # noqa: E402
import prove  # noqa: E402
import score  # noqa: E402

ELF = ROOT / "build" / "maestro.elf"
MARK = re.compile(r"<!--n:([a-z_0-9]+)-->.*?<!--/n-->")


def said(*command):
    return subprocess.run(command, capture_output=True, text=True, check=True).stdout


def chip():
    text, data, bss = map(int, said("avr-size", ELF).split("\n")[1].split()[:3])
    eeprom = 65
    out = {"flash": text + data - eeprom, "flash_percent": round((text + data - eeprom) * 100 / 32768)}
    stack, thinks, longest, notes, runs = 0, [], 0, 0, 0
    for name, program, *_ in prove.CASES:
        told = prove.heard(name).read_text()
        notes += proof.check(told)[1]
        runs += 1
        if program != "maestro":
            continue
        used, deep, _ = map(int, re.search(
            r"variables (\d+) bytes, stack at most (\d+), never used (\d+)", told).groups())
        times, mean, most = map(int, re.search(
            r"thinking: (\d+) times, (\d+) cycles on average, (\d+) at most", told).groups())
        stack = max(stack, deep)
        longest = max(longest, most)
        thinks.append((times, mean))
    mean = sum(n * m for n, m in thinks) / sum(n for n, _ in thinks)
    out |= {"variables": used, "stack": stack, "free": 2048 - used - stack,
            "cycles": round(mean, -3), "cycles_most": longest,
            "ms": round(mean / 16000, 1), "ms_most": round(longest / 16000, 1),
            "notes_proved": notes, "runs_proved": runs}
    out["weights"] = sum(score.np.load(ROOT / "model" / "weights.npz")[n].size
                         for n in score.np.load(ROOT / "model" / "weights.npz").files if n != "config")
    return out


def variables():
    """Where each variable is: its address, its size and its name."""
    out = []
    for line in said("avr-nm", "-S", "--defined-only", ELF).split("\n"):
        if match := re.match(r"008(0\w+) (\w+) [bBdD] ([\w.]+)", line):
            at, size, name = int(match[1], 16), int(match[2], 16), match[3]
            if at < 0x900:
                out.append((at, size, name.split(".")[0]))
    return sorted(out)


def written(value):
    return f"{value:,}" if isinstance(value, int) else f"{value:,.0f}" if value >= 1000 else f"{value:g}"


def main():
    found = chip()
    for name, value in (score.score() | copied.copied()).items():
        found[name] = round(value, 2) if isinstance(value, float) else value
    (ROOT / "docs").mkdir(exist_ok=True)
    (ROOT / "docs" / "numbers.json").write_text(json.dumps(found, indent=2) + "\n")
    for name, value in found.items():
        print(f"{name:20} {written(value)}")
    for page in [*ROOT.glob("README*.md"), *(ROOT / "docs").glob("*.md")]:
        text = page.read_text()
        comma = (lambda t: t.translate(str.maketrans(",.", ".,"))) if "pt-BR" in page.name else str
        page.write_text(MARK.sub(
            lambda m: f"<!--n:{m[1]}-->{comma(written(found[m[1]]))}<!--/n-->", text))
    draw.main(found, variables())


if __name__ == "__main__":
    main()
