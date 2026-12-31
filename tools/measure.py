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
sys.path[:0] = [str(ROOT / "model"), str(ROOT / "tests"), str(ROOT / "tools")]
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


# The names of the parts in the README in Portuguese.
PORTUGUESE = {
    "Arduino Uno R3, with its USB cable": "Arduino Uno R3, com o cabo USB",
    "Breadboard, 400 points": "Protoboard de 400 furos",
    "Membrane keypad 4 × 4": "Teclado de membrana 4 × 4",
    "OLED display 128 × 64, I²C (SSD1306)": "Display OLED 128 × 64, I²C (SSD1306)",
    "Potentiometer 10 kΩ": "Potenciômetro de 10 kΩ",
    "Push button": "Botão de apertar",
    "Resistor 100 Ω": "Resistor de 100 Ω", "Resistor 470 Ω": "Resistor de 470 Ω",
    "Passive buzzer": "Buzzer passivo",
    "Light stick, 8 × WS2812B": "Fita de luzes, 8 × WS2812B",
    "Jumper wires, male to male": "Fios jumper, macho com macho",
    "Jumper wires, male to female": "Fios jumper, macho com fêmea",
    "How many": "Quantos", "What": "O quê", "Part": "Peça", "Leg": "Perna", "Hole": "Furo",
    "Goes to": "Vai para", "Keypad": "Teclado", "Potentiometer": "Potenciômetro",
    "Button": "Botão", "Buzzer": "Buzzer", "Lights": "Luzes",
}
KINDS = {"KP": "Keypad", "OLED": "Display", "R1": "Potentiometer", "S": "Button", "R": "Resistor",
         "B": "Buzzer", "PX": "Lights"}


def tables(bench, says):
    """What to buy and how to wire it, as Protobench tells them."""
    buy = [f"| {says('How many')} | {says('What')} |", "| ---: | --- |"]
    buy += [f"| {b['count']} | {says(b['name'])} |" for b in bench["buy"]]
    wire = [f"| {says('Part')} | {says('Leg')} | {says('Hole')} | {says('Goes to')} |",
            "| --- | --- | --- | --- |"]
    for leg in bench["wiring"]["legs"]:
        part, _, name = leg["leg"].partition(".")
        kind = KINDS.get(part) or KINDS[part.rstrip("0123456789")]
        wire.append(f"| {says(kind)} {part} | {name} | {leg['in']} | {', '.join(leg['joined_to'])} |")
    return {"buy": "\n".join(buy), "wire": "\n".join(wire)}


def written(value):
    return f"{value:,}" if isinstance(value, int) else f"{value:,.0f}" if value >= 1000 else f"{value:g}"


def main():
    found = chip()
    for name, value in (score.score() | copied.copied()).items():
        found[name] = round(value, 2) if isinstance(value, float) else value
    (ROOT / "docs").mkdir(exist_ok=True)
    (ROOT / "docs" / "numbers.json").write_text(json.dumps(found, indent=2) + "\n")
    bench = json.loads((ROOT / "docs" / "bench.json").read_text())
    found |= bench["numbers"]
    for name, value in found.items():
        print(f"{name:20} {written(value)}")
    for page in [*ROOT.glob("README*.md"), *(ROOT / "docs").glob("*.md")]:
        text = page.read_text()
        comma = (lambda t: t.translate(str.maketrans(",.", ".,"))) if "pt-BR" in page.name else str
        text = MARK.sub(lambda m: f"<!--n:{m[1]}-->{comma(written(found[m[1]]))}<!--/n-->", text)
        says = (lambda t: PORTUGUESE.get(t, t)) if "pt-BR" in page.name else str
        for name, table in tables(bench, says).items():
            text = re.sub(rf"(?s)<!--t:{name}-->.*?<!--/t-->",
                          lambda _: f"<!--t:{name}-->\n\n{table}\n\n<!--/t-->", text)
        page.write_text(text)
    draw.main(found, variables())


if __name__ == "__main__":
    main()
