"""Every page here is in English and in Portuguese, and neither stays behind.

    python3 tests/languages.py

Each README.md has a README.pt-BR.md beside it, with as many titles, rows of
tables, points, blocks of code and pictures, in the same order, and the same
numbers filled in. Every file and every place a page points to has to exist.
"""

import pathlib
import re

ROOT = pathlib.Path(__file__).parent.parent
SHAPE = re.compile(r"^(#+ |\||- |```|<img|<picture|<details|<!--t:\w+)")


def shape(page):
    """What each line that is more than words begins with, and its numbers."""
    out = []
    for line in page.read_text().split("\n"):
        if match := SHAPE.match(line.strip()):
            out.append(match[1].strip())
        out += re.findall(r"<!--n:(\w+)-->", line)
    return out


def places(page):
    """The titles of a page, as GitHub writes them in an address."""
    titles = re.findall(r"(?m)^#+ (.+)$", page.read_text())
    return {re.sub(r"[^\w\- ]", "", title.lower()).replace(" ", "-") for title in titles}


def main():
    pages = [p for p in ROOT.rglob("*.md") if "build" not in p.parts and "raw" not in p.parts]
    ours = [p for p in pages if not p.name.endswith(".pt-BR.md")]
    for page in ours:
        other = page.with_name(page.stem + ".pt-BR.md")
        if not other.exists():
            raise SystemExit(f"{page.relative_to(ROOT)} is not in Portuguese")
        a, b = shape(page), shape(other)
        if a != b:
            at = next((n for n, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
            raise SystemExit(f"{page.relative_to(ROOT)} and its Portuguese part at piece {at}: "
                             f"{a[at:at + 3]} and {b[at:at + 3]}")
    for page in pages:
        for link in re.findall(r"""(?:\]\(|src="|srcset=")([^)"]+)""", page.read_text()):
            if link.startswith("http"):
                continue
            file, _, place = link.partition("#")
            target = page.parent / file if file else page
            if not target.exists() or place and place not in places(target):
                raise SystemExit(f"{page.relative_to(ROOT)} points to {link}, which is not there")
    print(f"{len(ours)} pages, each in English and in Portuguese")


if __name__ == "__main__":
    main()
