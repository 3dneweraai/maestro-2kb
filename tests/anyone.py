"""Anyone can run it: the link of the README, asked for by a stranger.

    python3 tests/anyone.py

Run where nobody knows it, such as in CI, it asks for the page, for the bench
that the page loads and for the project, with no account. Each has to come at
the first answer: a page that sends a stranger elsewhere, to sign in, is not
open.
"""

import pathlib
import re
import subprocess

ROOT = pathlib.Path(__file__).parent.parent


def ask(address, begins):
    # curl, and not urllib: the site turns away what says it is Python.
    answer = subprocess.run(
        ["curl", "-sS", "--retry", "2", "--retry-all-errors", "--fail", "--max-time", "120",
         "-w", "%{stderr}%{http_code}", address], capture_output=True)
    said = answer.stderr.decode().strip()
    if answer.returncode or not said.endswith("200"):
        raise SystemExit(f"a stranger does not get {address}: {said}")
    if not answer.stdout.lstrip().lower().startswith(begins):
        raise SystemExit(f"{address} is not what it should be: {answer.stdout[:80]}")
    print(f"{len(answer.stdout):>9} bytes  {address}")


def main():
    links = set(re.findall(r"https://[^\s)]+/\?open=[\w./-]+",
                           "".join(p.read_text() for p in ROOT.glob("README*.md"))))
    if len(links) != 1:
        raise SystemExit(f"the README has not one link that runs it, but {sorted(links)}")
    page, _, project = links.pop().partition("?open=")
    ask(page, b"<!doctype html")
    ask(f"{page}pkg/protobench_bg.wasm", b"\0asm")
    ask(f"https://raw.githubusercontent.com/{project}/HEAD/project.json", b"{")
    print(f"anyone can run {project} at {page}")


if __name__ == "__main__":
    main()
