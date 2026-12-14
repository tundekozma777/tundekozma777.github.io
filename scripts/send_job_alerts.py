#!/usr/bin/env python3
"""Send one optional daily web-push digest if the RSS refresh found new roles.

Runs only inside the website's GitHub Actions job. Requires repository secret
ONESIGNAL_REST_API_KEY. Never sends without the secret, never sends based only
on the daily 'checked_at' change, and never puts credentials in site files.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
import json
import os
from pathlib import Path
import subprocess
import sys
import uuid
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
JOBS = ROOT / "data" / "jobs.json"
APP_ID = "3480f87b-b423-483b-a045-3214bf981f2d"
PUSH_URL = "https://api.onesignal.com/notifications?c=push"
SITE_URL = "https://www.tundekozma.com/#latest"


def new_recent_roles(previous: dict, current: dict, today: date) -> list[dict]:
    seen_ids = {row.get("id") for row in previous.get("jobs", []) if isinstance(row, dict)}
    earliest = today - timedelta(days=2)
    result = []
    for row in current.get("jobs", []):
        if not isinstance(row, dict) or not row.get("id") or row["id"] in seen_ids:
            continue
        try:
            posted = date.fromisoformat(row.get("posted_at", ""))
        except (ValueError, TypeError):
            continue
        if earliest <= posted <= today:
            result.append(row)
    return result


def main() -> int:
    key = os.getenv("ONESIGNAL_REST_API_KEY", "").strip()
    if not key:
        print("OneSignal push disabled: ONESIGNAL_REST_API_KEY GitHub secret not set.")
        return 0
    current = json.loads(JOBS.read_text(encoding="utf-8"))
    try:
        # HEAD is the last published listing, before today's working-tree update.
        old_text = subprocess.check_output(
            ["git", "show", "HEAD:data/jobs.json"], cwd=ROOT, text=True
        )
        previous = json.loads(old_text)
    except (subprocess.CalledProcessError, ValueError):
        print("Cannot compare against previous list, so no alert will be sent.")
        return 0
    today = datetime.now(timezone.utc).date()
    if current.get("checked_at") != today.isoformat():
        print("List not checked today: no alert.")
        return 0
    added = new_recent_roles(previous, current, today)
    if not added:
        print("No newly discovered recent jobs: no notification.")
        return 0

    # A stable daily id prevents duplicate sends from retries or manual re-runs.
    request_id = str(uuid.uuid5(uuid.NAMESPACE_URL, f"{APP_ID}:jobs:{today.isoformat()}"))
    count = len(added)
    plural = "s" if count != 1 else ""
    payload = {
        "app_id": APP_ID,
        "target_channel": "push",
        "included_segments": ["Subscribed Users"],
        "headings": {"en": f"{count} new job{plural} on Tunde Kozma"},
        "contents": {"en": "Explore recently listed remote and specialist opportunities."},
        "url": SITE_URL,
        "idempotency_key": request_id,
    }
    request = Request(
        PUSH_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Key {key}",
        },
        method="POST",
    )
    try:
        with urlopen(request, timeout=30) as response:
            result = json.loads(response.read(100_000))
        if result.get("id"):
            print(f"OneSignal accepted daily digest: {count} new jobs.")
        else:
            print("OneSignal request accepted, but no push was created (possibly no subscribers).")
        return 0
    except Exception as error:
        print(f"OneSignal digest not sent: {type(error).__name__}.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
