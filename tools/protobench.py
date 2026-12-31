"""The same program on the bench of Protobench, as an assistant would run it.

    python3 tools/protobench.py [path of the protobench command]

It speaks to `protobench mcp`, by the Model Context Protocol, and
  - asks its checker what is wrong with the circuit, which has to be nothing;
  - plays tunes, turns the knob, presses the buttons and the keys, and compares
    each note the serial port tells with the reference;
  - writes schematic.svg, and in docs/bench.json what to buy, how to wire it and
    how many notes it proved, which the README is filled from.
"""

import base64
import json
import pathlib
import re
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "tests"))
import proof  # noqa: E402

WHOLE = re.compile(r"(tune|free) \d+|listening|more|less|forgot|you=\d+/\d+|pitch:.*,heat:\d+")
PROJECT = str(ROOT / "project.json")
OUT = ROOT / "build" / "protobench"


def key(name, ms):
    return [{"press": "KP1", "key": name}, {"ms": ms}, {"release": "KP1", "key": name}]


def tap(button):
    return [{"press": button}, {"ms": 100}, {"release": button}]


CASES = {
    "from power-on": [{"ms": 12000}],
    "strictest": [{"set": "R1", "turn": 0.0}, {"type": "65535"}, {"ms": 12000}],
    "wildest": [{"set": "R1", "turn": 1.0}, {"type": "12345"}, {"ms": 12000}],
    "more and less": [{"type": "4242"}, {"ms": 6000}, *tap("S1"), {"ms": 900}, *tap("S1"),
                      {"ms": 900}, *tap("S1"), {"ms": 4000}, *tap("S2"), {"ms": 5000},
                      *tap("S3"), {"ms": 4000}],
    "a phrase": [{"ms": 2000}, *key("5", 400), {"ms": 100}, *key("5", 400), {"ms": 100},
                 *key("6", 400), {"ms": 100}, *key("B", 900), {"ms": 100}, *key("B", 300),
                 {"ms": 9000}],
}


class Bench:
    """`protobench mcp`, a line of JSON for each message."""

    def __init__(self, command):
        self.server = subprocess.Popen([command, "mcp"], stdin=subprocess.PIPE,
                                       stdout=subprocess.PIPE, text=True)
        self.count = 0
        self.ask("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                "clientInfo": {"name": "maestro-2kb", "version": "1"}})
        self.send({"method": "notifications/initialized"})

    def send(self, message):
        self.server.stdin.write(json.dumps({"jsonrpc": "2.0", **message}) + "\n")
        self.server.stdin.flush()

    def ask(self, method, params):
        self.count += 1
        self.send({"id": self.count, "method": method, "params": params})
        while line := self.server.stdout.readline():
            answer = json.loads(line)
            if answer.get("id") == self.count:
                if "error" in answer:
                    raise SystemExit(f"{method}: {answer['error']}")
                return answer["result"]
        raise SystemExit("protobench mcp ended")

    def call(self, tool, **given):
        """What a tool answers: its text, and its pictures."""
        result = self.ask("tools/call", {"name": tool, "arguments": {"path": PROJECT, **given}})
        text = "\n".join(c["text"] for c in result["content"] if c["type"] == "text")
        if result.get("isError"):
            raise SystemExit(f"{tool}: {text}")
        return text, [base64.b64decode(c["data"]) for c in result["content"] if c["type"] == "image"]

    def play(self, steps):
        """Runs the steps from power-on, in as many calls as it takes, and
        gives back all that came by the serial port and all that was told."""
        left, said, told, is_first = list(steps), "", "", True
        while left:
            text, _ = self.call("run", steps=left, **({} if is_first else {"continue": True}))
            is_first = False
            told += text
            for lost, line in re.findall(r'^  serial said( \(more.*?\))?: (".*")$', text, re.M):
                if lost:
                    raise SystemExit("the serial port said more than was kept")
                # A stretch may end in the middle of a line, and the next goes on.
                is_whole = WHOLE.fullmatch(said.rpartition("\n")[2])
                said += ("\n" if is_whole else "") + json.loads(line)
            stopped = re.search(r"^STOPPED at [\d.]+ s: simulating took .*? The (\d+) ms", text, re.M)
            if not stopped:
                if "STOPPED" in text:
                    raise SystemExit(text)
                break
            # What was not run yet: the end of one stretch, and the steps after it.
            waits, rest = int(stopped[1]), []
            for step in reversed(left):
                if "ms" in step and step["ms"] >= waits:
                    rest.insert(0, {"ms": waits})
                    break
                waits -= step.get("ms", 0)
                rest.insert(0, step)
            left = rest
        return said + "\n", told


def keep(schematic, shopping, numbers):
    # The netlist comes first, and then the drawing.
    (ROOT / "schematic.svg").write_text(schematic[schematic.index("<svg"):].rstrip() + "\n")
    (ROOT / "docs" / "bench.json").write_text(
        json.dumps({"numbers": numbers, **shopping}, indent=1, ensure_ascii=False) + "\n")


def main():
    bench = Bench(sys.argv[1] if len(sys.argv) > 1 else "protobench")
    OUT.mkdir(parents=True, exist_ok=True)

    text, _ = bench.call("check")
    found = json.loads(text)
    for problem in found["problems"]:
        print(f"{problem['severity']}: {problem['what']} {problem['cure']}")
    if found["stopped"] or any(p["severity"] != "note" for p in found["problems"]):
        raise SystemExit("the checker of Protobench finds something wrong with the circuit")
    print(f"The checker of Protobench finds nothing wrong, with {len(found['problems'])} notes")
    (OUT / "check.json").write_text(text)

    total = runs = 0
    for name, steps in CASES.items():
        begun = time.time()
        said, told = bench.play(steps)
        file = OUT / f"{name.replace(' ', '-')}.txt"
        file.write_text(said)
        (OUT / f"{name.replace(' ', '-')}-told.txt").write_text(told)
        if "DANGER" in told:
            raise SystemExit(f"{name}: " + "\n".join(x for x in told.split("\n") if "DANGER" in x))
        tunes, notes, presses = proof.check(said)
        if not notes:
            raise SystemExit(f"{name}: no note was heard\n{told}")
        spent, lasted = time.time() - begun, sum(s.get("ms", 0) for s in steps) / 1000
        print(f"{name}: {tunes} tunes, {notes} notes, {presses} presses, all as the reference "
              f"({lasted:.0f} s of music in {spent:.0f} s)")
        total += notes
        runs += 1
    print(f"{total} notes heard from Protobench, {total} equal to the reference")

    text, pictures = bench.call("run", steps=[{"ms": 9000}, {"read": ["stack"]}], picture=True)
    (OUT / "stack.txt").write_text(text)
    stack = re.search(r"the stack holds \d+ bytes, and (\d+) at most", text)
    print(stack[0])
    for picture in pictures:
        (OUT / "bench.png").write_bytes(picture)
    keep(bench.call("schematic")[0], json.loads(bench.call("shopping")[0]),
         {"bench_notes": total, "bench_runs": runs, "bench_stack": int(stack[1]),
          "bench_problems": len(found["problems"])})


if __name__ == "__main__":
    main()
