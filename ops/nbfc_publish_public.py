#!/usr/bin/env python3
"""Publish the public brief to the new site only.

Push is allowed only to https://github.com/Achu1919/nbfc-brief-live.git.
The original repo and the private repo are refused.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import urllib.request
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
STATE = Path("/data/OpenBot/Shared/projects/nbfc-brief/state")
LIVE_REPO = "https://github.com/Achu1919/nbfc-brief-live.git"
OLD_REPO = "https://github.com/Achu1919/nbfc-brief.git"
SITE = "https://nbfc-brief-live.vercel.app/data/latest.json"
IST = ZoneInfo("Asia/Kolkata")
TRAILER = "Co-authored-by: OpenBot <335604065+openbotgit[bot]@users.noreply.github.com>"


def git(*args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(
        ["git", *args], cwd=ROOT, capture_output=True, text=True
    )
    if check and result.returncode != 0:
        detail = (result.stderr or result.stdout).strip()[:300]
        raise RuntimeError(f"git {' '.join(args)} failed: {detail}")
    return result


def canon(url: str) -> str:
    text = url.strip().rstrip("/")
    if text and not text.endswith(".git"):
        text += ".git"
    return text


def guard() -> str | None:
    """Return an error string when a push could reach the original repo."""
    listed = git("remote", "-v").stdout
    pushes = []
    for line in listed.splitlines():
        parts = line.split()
        if len(parts) >= 3 and parts[2] == "(push)":
            pushes.append((parts[0], canon(parts[1])))
    if not pushes:
        return "REFUSED: this clone has no push remote."
    for name, url in pushes:
        if url == OLD_REPO:
            return f"REFUSED: remote {name} pushes to the original repo."
        if name == "origin" and url != LIVE_REPO:
            return f"REFUSED: origin pushes to {url}, not the new repo."
    origin = [url for name, url in pushes if name == "origin"]
    if origin != [LIVE_REPO]:
        return "REFUSED: origin is not the new repo."
    return None


def edition_date(argv: list[str]) -> str:
    for item in argv:
        if item.startswith("20"):
            return item
    return datetime.now(IST).date().isoformat()


def site_latest() -> str:
    with urllib.request.urlopen(SITE, timeout=20) as response:
        payload = json.load(response)
    return str(payload.get("latest") or "")


def main() -> int:
    publish = "--publish" in sys.argv
    date = edition_date(sys.argv[1:])
    blocked = guard()
    if blocked:
        print(blocked)
        return 2
    marker = STATE / date / "03-reviewed.json"
    print(f"date {date}")
    print(f"reviewed marker: {marker} exists={marker.is_file()}")
    print(f"origin {LIVE_REPO}")
    if not publish:
        print("dry-run: no push")
        return 0
    if not marker.is_file():
        print("REFUSED: no reviewed marker. The draft has not been checked.")
        return 1
    try:
        live = site_latest()
    except Exception as exc:
        print(f"REFUSED: could not read the new site ({exc}).")
        return 1
    if live == date:
        print(f"already live: {date}")
        return 0
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT)
    for name in ("tests/test_stamp.py", "tests/test_route.py", "tests/test_contract.py"):
        test = subprocess.run([sys.executable, name], cwd=ROOT, env=env)
        if test.returncode != 0:
            print(f"REFUSED: {name} failed. Nothing was pushed.")
            return 1
    built = subprocess.run([sys.executable, "publish.py"], cwd=ROOT)
    if built.returncode != 0:
        print("REFUSED: publish.py failed. Nothing was pushed.")
        return 1
    git("add", "--", "data.js", "data", f"days/{date}")
    dirty = git("status", "--porcelain").stdout.strip()
    if not dirty:
        print("nothing to commit")
        return 0
    message = f"daily: edition for {date}\n\n{TRAILER}\n"
    subprocess.run(
        ["git", "commit", "-F", "-"],
        cwd=ROOT, input=message, text=True, check=True,
    )
    pushed = git("push", "origin", "HEAD:main")
    print(pushed.stdout.strip() or "pushed to the new repo")
    print("Did not push to the original repo.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
