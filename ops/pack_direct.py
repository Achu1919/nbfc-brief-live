#!/usr/bin/env python3
"""Download the public figures that do not need the phone.

Writes state/<edition>/pack-direct.md. Does not start Tailscale, does not
fetch the investor page or AGLOC, and does not publish.

The session date is the trading day the figures belong to. The edition date
is the morning they would be filed under. On a Saturday the session is Friday.
"""
from __future__ import annotations

import csv
import re
import sys
import urllib.request
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STATE = Path("/data/OpenBot/Shared/projects/nbfc-brief/state")
UA = "Mozilla/5.0 (compatible; nbfc-brief-pack/0.1)"

INDICES = (
    "Nifty 50",
    "Nifty Bank",
    "Nifty Financial Services",
    "NIFTY Midcap 100",
    "NIFTY Smallcap 100",
    "India VIX",
)
PEERS = ("MUTHOOTFIN", "MANAPPURAM", "IIFL", "BAJFINANCE", "MUTHOOTMF")


def fetch(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(request, timeout=30) as response:
        body = response.read()
        status = getattr(response, "status", 200)
    if status != 200:
        raise RuntimeError(f"{status} {url}")
    return body


def session_stamp(session: str) -> str:
    return datetime.strptime(session, "%Y-%m-%d").strftime("%d%m%Y")


def index_rows(session: str) -> list[str]:
    stamp = session_stamp(session)
    url = f"https://nsearchives.nseindia.com/content/indices/ind_close_all_{stamp}.csv"
    text = fetch(url).decode("utf-8", "replace")
    found = {}
    for row in csv.DictReader(text.splitlines()):
        name = (row.get("Index Name") or "").strip()
        if name in INDICES:
            found[name] = (row.get("Closing Index Value") or "").strip()
    lines = [f"URL: {url}"]
    for name in INDICES:
        value = found.get(name)
        if value:
            lines.append(f"- {name}: {value} (close, {session})")
        else:
            lines.append(f"- {name}: not in this file ({session})")
    if "Sensex" in text:
        lines.append("- Sensex: present, unexpected")
    else:
        lines.append("- Sensex: not in the NSE index file")
    return lines


def peer_rows(session: str) -> list[str]:
    stamp = session_stamp(session)
    url = f"https://nsearchives.nseindia.com/products/content/sec_bhavdata_full_{stamp}.csv"
    text = fetch(url).decode("utf-8", "replace")
    reader = csv.DictReader(text.splitlines())
    reader.fieldnames = [(name or "").strip() for name in (reader.fieldnames or [])]
    found = {}
    for row in reader:
        symbol = (row.get("SYMBOL") or "").strip()
        series = (row.get("SERIES") or "").strip()
        if symbol in PEERS and series == "EQ":
            found[symbol] = (row.get("CLOSE_PRICE") or "").strip()
    lines = [f"URL: {url}", "Header spaces stripped before lookup."]
    for symbol in PEERS:
        value = found.get(symbol)
        lines.append(
            f"- {symbol}: {value} (EQ close, {session})" if value
            else f"- {symbol}: not in this file ({session})"
        )
    return lines


def ibja_rows() -> list[str]:
    url = "https://ibjarates.com/"
    text = fetch(url).decode("utf-8", "replace")
    weekend = "Rates are not published on Central Govt. Holidays & SAT/SUN" in text
    pattern = re.compile(
        r'data-label="PM"><strong>(\d{2}/\d{2}/\d{4})</strong>'
        r'.*?data-label="Gold 999">([^<]+)'
        r'.*?data-label="Gold 916">([^<]+)',
        re.S,
    )
    rows = pattern.findall(text)
    lines = [f"URL: {url}"]
    lines.append(
        "- Weekend message: rates are not published on Saturday or Sunday."
        if weekend else
        "- Weekend message: not on the page."
    )
    if not rows:
        lines.append("- PM rows: none parsed. Do not invent a rate.")
        return lines
    for date, gold999, gold916 in rows[:6]:
        lines.append(
            f"- PM {date}: 999 {gold999.strip()} per 10 g; 916 {gold916.strip()} per 10 g"
        )
    lines.append("First table on the history page is AM. These rows are labelled PM on the page.")
    return lines


def main() -> int:
    edition = sys.argv[1] if len(sys.argv) > 1 else "2026-11-28"
    session = sys.argv[2] if len(sys.argv) > 2 else "2026-11-27"
    out_dir = STATE / edition
    out_dir.mkdir(parents=True, exist_ok=True)
    parts = [
        f"# Direct pack {edition}",
        f"Session the figures belong to: {session}.",
        "Phone pages are not in this file. Investor page: not checked. AGLOC: not checked.",
        "",
        "## 1 IBJA",
        *ibja_rows(),
        "",
        "## 3a NSE index closes",
        *index_rows(session),
        "",
        "## 3b NSE peer closes",
        *peer_rows(session),
        "",
        "## 15 Not established",
        "- No news stories in this file.",
        "- No rupee, Brent, COMEX or MCX in this file.",
        "- No RBI, SEBI or IBBI list in this file.",
        "- AGLOC ceilings are not here. Do not guess a loan-to-value figure.",
        "- Muthoot Fincorp filings are not here. Do not infer one.",
    ]
    path = out_dir / "pack-direct.md"
    path.write_text("\n".join(parts) + "\n", encoding="utf-8")
    print(f"wrote {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
