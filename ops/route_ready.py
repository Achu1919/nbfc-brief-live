#!/usr/bin/env python3
"""Prove the phone exit is carrying traffic before the two gated fetches.

Userspace tailscaled must already be running. This script does not start it
and it does not print secrets.

Exit 0 and a line "ROUTE READY via <ip>" means the proxy left through the
phone. Exit 1 means do not fetch the investor page or AGLOC.

Three failures stay distinct:
  phone offline            retry
  phone online, no exit    the exit toggle is off on the phone
  proxy still on this host do not fetch; a 403 from here is not a source failure
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time

PEER_HOST = os.environ.get("NBFC_TS_PEER", "v2515")
SOCK = os.environ.get(
    "NBFC_TS_SOCK",
    "/data/OpenBot/Agents/agent-9aa2106f-8f2e-4f3d-8604-71b8adec6be2/nbfc-ts/run/tailscaled.sock",
)
PROXY = os.environ.get("NBFC_TS_PROXY", "socks5h://127.0.0.1:5040")
TAILSCALE = os.environ.get("NBFC_TS_BIN", "tailscale")
POLLS = int(os.environ.get("NBFC_TS_POLLS", "30"))
SLEEP = int(os.environ.get("NBFC_TS_SLEEP", "4"))
KNOWN_BAD = "80.65.208.59"


def ts(*args):
    return subprocess.run(
        [TAILSCALE, f"--socket={SOCK}", *args],
        capture_output=True, text=True, timeout=30,
    )


def peer():
    """Return (online, offers_exit, address) for the phone, or Nones if absent."""
    result = ts("status", "--json")
    if result.returncode != 0:
        print(f"  tailscale status failed: {result.stderr.strip()[:160]}")
        return None, None, None
    try:
        data = json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        print(f"  status json unreadable: {exc}")
        return None, None, None
    for item in (data.get("Peer") or {}).values():
        if (item.get("HostName") or "").lower() == PEER_HOST.lower():
            addresses = item.get("TailscaleIPs") or []
            address = addresses[0] if addresses else None
            return bool(item.get("Online")), bool(item.get("ExitNodeOption")), address
    return None, None, None


def public_ip(proxy=None):
    command = ["curl", "-s", "--max-time", "10", "https://api.ipify.org"]
    if proxy:
        command[1:1] = ["--proxy", proxy]
    result = subprocess.run(command, capture_output=True, text=True, timeout=20)
    return result.stdout.strip(), result.returncode


def acceptable(proxy_ip, direct_ip):
    """True only when the proxy left from somewhere other than this machine."""
    if not proxy_ip or not direct_ip:
        return False
    if proxy_ip == direct_ip or proxy_ip == KNOWN_BAD:
        return False
    return True


def main():
    direct_ip, direct_rc = public_ip()
    if direct_rc != 0 or not direct_ip:
        print("FAIL: could not read this machine's own address. Do not fetch.")
        return 1

    applied = False
    for attempt in range(1, POLLS + 1):
        online, offers_exit, address = peer()
        if online is None:
            print(f"  poll {attempt:02d}: {PEER_HOST} not in the tailnet yet")
            time.sleep(SLEEP)
            continue
        if online and not offers_exit:
            print(f"FAIL: {PEER_HOST} is online but is not offering an exit.")
            print("      Turn the exit-node toggle on in the Tailscale app on the phone.")
            return 1
        if online and offers_exit and address and not applied:
            result = ts("set", f"--exit-node={address}")
            applied = result.returncode == 0
            if not applied:
                detail = (result.stdout + result.stderr).strip()[:120]
                print(f"  set --exit-node refused: {detail}")

        proxy_ip, proxy_rc = public_ip(PROXY)
        if acceptable(proxy_ip, direct_ip) and proxy_rc == 0:
            print(f"ROUTE READY via {proxy_ip}")
            return 0
        if proxy_ip == direct_ip or proxy_ip == KNOWN_BAD:
            state = "still leaving from this machine"
        elif proxy_rc == 97:
            state = "phone exit not reachable"
        else:
            state = f"curl rc={proxy_rc} ip={proxy_ip!r}"
        print(f"  poll {attempt:02d}: {state}")
        if not online:
            print(f"  WAIT: {PEER_HOST} offline")
        time.sleep(SLEEP)
        online, offers_exit, address = peer()
        if not (online and offers_exit):
            applied = False

    print("FAIL: route never came up. Do not fetch.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
