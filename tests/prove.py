"""Runs maestro in simavr, an ATmega328P instruction by instruction, and
compares every note it plays with the reference.

    make prove

Tunes with the knob from one end to the other, buttons pressed while it plays,
phrases played on the keypad, a taste kept and forgotten: each line of CASES is
a chip of its own, from power-on. What each said is left in build/heard.
"""

import concurrent.futures
import pathlib
import subprocess

import proof

ROOT = pathlib.Path(__file__).parent.parent
HEARD = ROOT / "build" / "heard"
PHRASE = ("6000:key4,400 6500:key4,400 7000:key5,400 7500:key7,900 8500:key7,300 9000:less "
          "16000:key14,100 18000:key0,400 18450:key9,200 18700:key13,100 22000:key15,100")
# A name, the program, seconds, the knob in millivolts, and what a person does.
CASES = [
    ("from power-on", "maestro", 35, 2250, ""),
    ("strictest", "maestro", 30, 0, "100:65535"),
    ("wildest", "maestro", 30, 5000, "100:12345"),
    ("more and less", "maestro", 40, 1500, "200:4242 6000:more 7000:more 8000:more 12000:less"),
    ("another", "maestro", 25, 4900, "100:777 5000:more 9000:another"),
    ("a phrase", "maestro", 30, 2500, f"200:777 3000:more {PHRASE}"),
    ("a phrase, in plain C", "plain", 30, 2500, f"200:777 3000:more {PHRASE}"),
    ("tune 2027", "maestro", 30, 2000, "100:2027"),
    ("tune 31", "maestro", 30, 2000, "100:31"),
    ("tune 1865", "maestro", 30, 3000, "100:1865"),
]


def heard(name):
    """The file with what a case said."""
    return HEARD / f"{name.replace(',', '').replace(' ', '-')}.txt"


def run(case):
    name, program, seconds, knob, does = case
    file = heard(name)
    with open(file, "w") as out:
        subprocess.run([ROOT / "build" / "run_simavr", ROOT / "build" / f"{program}.elf",
                        str(seconds), str(knob), *does.split()], stdout=out, check=True)
    return name, proof.check(file.read_text())


def main():
    HEARD.mkdir(parents=True, exist_ok=True)
    total = 0
    with concurrent.futures.ThreadPoolExecutor() as pool:
        for name, (tunes, notes, presses) in pool.map(run, CASES):
            if not notes:
                raise SystemExit(f"{name}: no note was heard")
            print(f"{name}: {tunes} tunes, {notes} notes, {presses} presses, all as the reference")
            total += notes
    print(f"{total} notes heard from the chip, {total} equal to the reference: "
          "the note, its length and both chances")


if __name__ == "__main__":
    main()
