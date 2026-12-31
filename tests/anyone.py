"""Anyone can run it: the link of the README, asked for by a stranger.

    python3 tests/anyone.py

Run where nobody knows it, such as in CI, it asks for the page, for the bench
that the page loads and for the project, with no account. Each has to come at
the first answer: a page that sends a stranger elsewhere, to sign in, is not
open.
"""

import pathlib
import re
import time
import urllib.error
import urllib.request

ROOT = pathlib.Path(__file__).parent.parent


class Stay(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, file, code, message, headers, to):
        return None


def ask(address, begins):
    for wait in (5, 20, 0):
        try:
            with urllib.request.build_opener(Stay).open(address, timeout=60) as answer:
                body = answer.read()
            if not body.lstrip().lower().startswith(begins):
                raise SystemExit(f"{address} is not what it should be: {body[:80]}")
            print(f"{len(body):>9} bytes  {address}")
            return
        except (urllib.error.URLError, TimeoutError) as error:
            if not wait:
                raise SystemExit(f"a stranger does not get {address}: {error}") from error
            time.sleep(wait)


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
