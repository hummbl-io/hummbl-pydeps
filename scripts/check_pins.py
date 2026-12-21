"""Check one proposed pip pin file without invoking pip or loading packages."""

from __future__ import annotations

import argparse
import re
import stat
import sys
from pathlib import Path

# A small review format. This deliberately does not implement pip's full grammar.
PIN = re.compile(
    r"([A-Za-z0-9](?:[A-Za-z0-9._-]*[A-Za-z0-9])?)==[0-9]+(?:\.[0-9]+)*(?:\.post[0-9]+)?"
)
HASH = re.compile(r"--hash=sha256:[0-9a-f]{64}")


class InvalidPins(ValueError):
    """A safe diagnostic containing no text from the proposed file."""


def check_pins(text: str) -> int:
    """Return the number of unique projects, or raise on the first invalid entry."""
    projects: set[str] = set()
    pending: list[str] = []
    start = 0
    for number, raw in enumerate(text.split("\n"), 1):
        if re.search(r"[^ -~]", raw):
            raise InvalidPins(f"line {number}: expected printable ASCII with spaces")
        line = raw.strip(" ")
        if not line or line.startswith("#"):
            if pending or line.endswith("\\"):
                raise InvalidPins(f"line {number}: invalid continuation")
            # Newline normalization can change which comments a decoder sees
            # first. Keep encoding declarations out of the entire file.
            if re.search(r"coding[:=]", line):
                raise InvalidPins(
                    f"line {number}: encoding declarations are unsupported"
                )
            continue

        if not pending:
            start = number
        if line.endswith("\\"):
            if not raw.endswith(" \\") or line == "\\":
                raise InvalidPins(f"line {number}: continue only between tokens")
            pending.extend(line[:-1].split())
            continue
        pending.extend(line.split())

        match = PIN.fullmatch(pending[0])
        if not match:
            raise InvalidPins(f"line {start}: expected an exact numeric project pin")
        name = re.sub(r"[-_.]+", "-", match[1]).lower()
        if name in projects:
            raise InvalidPins(f"line {start}: duplicate project")
        hashes = pending[1:]
        if not hashes or not all(HASH.fullmatch(token) for token in hashes):
            raise InvalidPins(
                f"line {start}: expected only SHA-256 hash options after the pin"
            )
        projects.add(name)
        pending.clear()

    if pending:
        raise InvalidPins(f"line {start}: unfinished continuation")
    if not projects:
        raise InvalidPins("no project pins found")
    return len(projects)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path, help="one proposed requirements file")
    path = parser.parse_args().file
    try:
        if not stat.S_ISREG(path.lstat().st_mode):
            print("Expected a regular file.", file=sys.stderr)
            return 2
        count = check_pins(path.read_text(encoding="ascii"))
    except UnicodeError:
        print("Expected an ASCII pin file.", file=sys.stderr)
        return 1
    except InvalidPins as exc:
        print(f"Invalid pins: {exc}", file=sys.stderr)
        return 1
    except OSError:
        print("Could not read the pin file.", file=sys.stderr)
        return 2
    print(
        "Format only. Artifact contents were not checked. "
        f"Found {count} project(s) with valid pin syntax."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
