#!/usr/bin/env python3
"""Send one optional evening digest for new roles found across all daily checks.

Tracks previously considered role IDs in data/notification-state.json, so jobs
discovered at 15:00 can still be included in the 22:00 digest. An idempotency
key and last-digest date prevent duplicate sends. GitHub Secret required.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo
import json
import os
import sys
import uuid
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
JOBS = ROOT / "data" / "jobs.json"
STATE = ROOT / "data" / "notification-state.json"
APP_ID = "3480f87b-b423-483b-a045-3214bf981f2d"
PUSH_URL = "https://api.onesignal.com/notifications?c=push"
SITE_URL = "https://www.tundekozma.com/#latest"


def write_state(state: dict) -> None:
    temp = STATE.with_suffix(".json.tmp")
    temp.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temp.replace(STATE)


def main() -> int:
    key = os.environ.get("ONESIGNAL_REST_API_KEY", "").strip()
    if not key:
        print("OneSignal push disabled: ONESIGNAL_REST_API_KEY secret missing.")
        return 0
    now = datetime.now(timezone.utc)
    today = now.astimezone(ZoneInfo("Europe/Athens")).date()
    feed_date = now.date()
    current = json.loads(JOBS.read_text(encoding="utf-8"))
    if current.get("checked_at") != feed_date.isoformat():
        print("Job feed has not been successfully checked today; no digest.")
        return 0
    if not STATE.exists():
        print("Missing notification baseline; no digest to prevent an unexpected broadcast.")
        return 0
    state = json.loads(STATE.read_text(encoding="utf-8"))
    if state.get("last_sent_local_date") == today.isoformat():
        print("Daily digest already processed: skipping.")
        return 0
    seen = set(state.get("seen_ids", []))
    all_current = [r for r in current.get("jobs", []) if isinstance(r, dict) and r.get("id")]
    latest_ids = {r["id"] for r in all_current}
    earliest = today - timedelta(days=2)
    added = []
    for row in all_current:
        if row["id"] in seen:
            continue
        try:
            posted = datetime.fromisoformat(row.get("posted_at", "")).date()
        except (ValueError, TypeError):
            continue
        if earliest <= posted <= today:
            added.append(row)

    # Keep a rolling baseline so that the afternoon refresh is included,
    # and posts that disappear from the 160-entry list aren't re-announced.
    future_state = {
        "last_sent_local_date": today.isoformat(),
        "seen_ids": sorted(seen | latest_ids),
    }
    if not added:
        print("No newly discovered recent positions; no notification.")
        return 0

    count = len(added)
    request_id = str(uuid.uuid5(uuid.NAMESPACE_URL, f"{APP_ID}:jobs:athens:{today.isoformat()}"))
    payload = {
        "app_id": APP_ID,
        "target_channel": "push",
        "included_segments": ["Total Users"],
        "headings": {"en": f"{count} new job{'s' if count != 1 else ''} on Tunde Kozma"},
        "contents": {"en": "Explore recently listed remote and specialist opportunities."},
        "url": SITE_URL,
        "idempotency_key": request_id,
    }
    request = Request(
        PUSH_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Authorization": f"Key {key}", "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=30) as response:
            result = json.loads(response.read(100_000))
        if not result.get("id"):
            print("OneSignal did not create an alert; retaining pending roles for retry.", file=sys.stderr)
            return 1
        else:
            print(f"OneSignal accepted evening digest for {count} new positions.")
        write_state(future_state)
        return 0
    except Exception as error:
        print(f"OneSignal digest failed: {type(error).__name__}.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
