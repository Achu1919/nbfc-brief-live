#!/usr/bin/env python3
"""Public publish tail. Gate A: this script cannot push or merge.

It checks that a reviewed marker exists and prints the steps it will take
after Gate B. Push, pull request and merge stay disabled until that gate.
The private repo is not touched.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STATE = Path("/data/OpenBot/Shared/projects/nbfc-brief/state")


def main() -> int:
    if "--publish" in sys.argv:
        print("REFUSED: push and merge stay off until Gate B.")
        return 2
    date = sys.argv[1] if len(sys.argv) > 1 else "today"
    marker = STATE / date / "03-reviewed.json"
    print(f"dry-run for {date}")
    print(f"reviewed marker: {marker} exists={marker.is_file()}")
    print("would run: tests/test_stamp.py tests/test_route.py tests/test_contract.py tests/test_events.py tests/test_regfix.py tests/review_checks.py")
    print("would not push, open a pull request, or merge")
    return 0


if __name__ == "__main__":
    sys.exit(main())
