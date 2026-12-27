#!/usr/bin/env python3
"""Refresh the small Latest Jobs list from TrainerGigs' CC BY 4.0 open data.

Only recent, dated micro1 roles are selected. Do not retain the downloaded
dataset, descriptions, candidate information, or source-provided application URLs.
Manually supplied referral URLs, individually listed roles and excluded IDs
are kept in referral-overrides.json. Manual listings expire after MAX_AGE_DAYS.
https://trainergigs.com/open-data documents the license, schema and endpoint.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
import html
import json
import logging
import math
import re
import sys
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = ROOT / "data" / "jobs.json"
OVERRIDES_PATH = ROOT / "data" / "referral-overrides.json"
SOURCE = "https://trainergigs.com"
OPEN_DATA = SOURCE + "/ai-training-jobs-roles.json"
MAX_AGE_DAYS = 30
MAX_POSTS = 160
MAX_BYTES = 10_000_000
ROLE_ID = re.compile(r"(?:job-micro1-)?([a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12})", re.I)
LOGGER = logging.getLogger("update_jobs")


def clean_title(raw: str) -> str:
    title = html.unescape(re.sub(r"<[^>]*>", "", raw)).strip()
    title = re.sub(r"\s+(?:at|on)\s+micro1\b", "", title, flags=re.I)
    title = re.sub(r"\bmicro1\b", "", title, flags=re.I)
    return re.sub(r"\s+", " ", title).strip(" -|·:")


def day(raw):
    if not isinstance(raw, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", raw):
        return None
    try:
        return datetime.strptime(raw, "%Y-%m-%d").date()
    except ValueError:
        return None


def number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    if not math.isfinite(value) or value <= 0 or value > 1_000_000:
        return None
    return value


def format_pay(row):
    # Hourly figures only; distinguish explicitly task-based compensation.
    if row.get("pay_unit") != "hr":
        return ""
    lo, hi = number(row.get("pay_min")), number(row.get("pay_max"))
    if lo is None and hi is None or lo is not None and hi is not None and lo > hi:
        return ""
    fmt = lambda n: "$" + format(n, ",.2f").rstrip("0").rstrip(".")
    if lo is None:
        pay = "Up to " + fmt(hi) + "/hr"
    elif hi is None:
        pay = "From " + fmt(lo) + "/hr"
    elif lo == hi:
        pay = fmt(lo) + "/hr"
    else:
        pay = fmt(lo) + "–" + fmt(hi) + "/hr"
    if row.get("paid_per_task") is True:
        pay += " (paid per task)"
    return pay


def apply_referral_overrides(roles, overrides):
    """Use only owner-supplied links and exclude explicitly removed IDs."""
    urls = overrides.get("apply_urls", {})
    excluded = set(overrides.get("excluded_ids", []))
    result = []
    for row in roles:
        if row["id"] in excluded:
            continue
        role = dict(row)
        role.pop("apply_url", None)
        url = urls.get(role["id"])
        if isinstance(url, str) and re.fullmatch(
            r"https://jobs\.micro1\.ai/post/[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}"
            r"\?referralCode=32f58213-550e-4fb6-969f-ede20a0aa82d&utm_source=referral"
            r"&utm_medium=share&utm_campaign=job_referral", url
        ):
            role["apply_url"] = url
        result.append(role)
    return result


def parse_data(data, now, overrides=None):
    if not isinstance(data, dict) or not isinstance(data.get("roles"), list):
        raise ValueError("Unexpected open-data format")
    today = now.date()
    counted = day(data.get("counted"))
    if not counted or counted > today or (today - counted).days > 3:
        raise ValueError("Missing or stale source date")
    unique = {}
    for row in data["roles"]:
        if not isinstance(row, dict) or str(row.get("platform", "")).casefold() != "micro1" or row.get("kind") != "role":
            continue
        posted = day(row.get("posted"))
        if not posted or posted > today or (today - posted).days > MAX_AGE_DAYS:
            continue
        raw_id = str(row.get("id", ""))
        match = ROLE_ID.fullmatch(raw_id)
        if not match:
            continue
        title = clean_title(str(row.get("title") or ""))
        if not 4 <= len(title) <= 165:
            continue
        field = str(row.get("field") or "Other").strip()[:80] or "Other"
        role_id = match.group(1).lower()
        role = {"id": role_id, "title": title, "field": field, "pay": format_pay(row), "posted_at": posted.isoformat()}
        old = unique.get(role_id)
        if old is None or (not old["pay"] and role["pay"]):
            unique[role_id] = role
    if len(unique) < 3:
        raise ValueError("Too few eligible recent roles; previous list left untouched")
    overrides = overrides or {}
    # Individually confirmed listings missing from the source remain visible for
    # the normal directory freshness window; the date is when we listed them.
    manual = {}
    for entry in overrides.get("manual_jobs", []):
        if not isinstance(entry, dict):
            continue
        role_id = entry.get("id")
        listed = day(entry.get("posted_at"))
        title = entry.get("title")
        field = entry.get("field")
        pay = entry.get("pay")
        if (not isinstance(role_id, str) or not ROLE_ID.fullmatch(role_id)
                or not listed or not 0 <= (today - listed).days <= MAX_AGE_DAYS
                or not isinstance(title, str) or not 4 <= len(title) <= 165
                or not isinstance(field, str) or not isinstance(pay, str)):
            continue
        manual[role_id] = {"id": role_id, "title": title, "field": field,
                           "pay": pay, "posted_at": listed.isoformat(), "manual": True}
        added = day(entry.get("added_at"))
        if added and added <= today:
            manual[role_id]["added_at"] = added.isoformat()
    confirmed = [row for row in apply_referral_overrides(manual.values(), overrides)
                 if row.get("apply_url")]
    included = {row["id"] for row in confirmed}
    sort_key = lambda row: (row.get("added_at", row["posted_at"]), row["id"])
    source_roles = sorted(apply_referral_overrides(
        (row for key, row in unique.items() if key not in included), overrides),
        key=sort_key, reverse=True)[:MAX_POSTS]
    roles = sorted(source_roles + confirmed, key=sort_key, reverse=True)
    return {"checked_at": today.isoformat(), "source": {"name": "TrainerGigs", "url": SOURCE, "license": "CC BY 4.0", "counted_at": counted.isoformat(), "modified": True}, "jobs": roles}


def add_verified_locations(data, now, queue_dir=None):
    """Reuse recent, exact-match application checks already performed by the owner's agent.
    The date describes the check, not a guarantee of continued availability.
    """
    folder = queue_dir or ROOT / "pinterest" / "queue"
    latest = {}
    for path in sorted(folder.glob("*.json")):
        try:
            row = json.loads(path.read_text(encoding="utf-8"))
            stamp = datetime.fromisoformat(row["verified_at"].replace("Z", "+00:00"))
            region = row["region"].strip()
            if (stamp.tzinfo is None or not timedelta(0) <= now - stamp <= timedelta(days=7)
                    or not 1 <= len(region) <= 100 or not re.fullmatch(r"[A-Za-z0-9 ,().&/–-]+", region)):
                continue
            jid = row["job_id"]
            if jid not in latest or stamp > latest[jid][0]:
                latest[jid] = (stamp, row, region)
        except (OSError, ValueError, TypeError, KeyError, AttributeError):
            continue
    for job in data["jobs"]:
        # Clear earlier observed data rather than letting it become an undated claim.
        job.pop("location", None)
        job.pop("application_checked_at", None)
        found = latest.get(job["id"])
        if found and job.get("apply_url"):
            stamp, row, region = found
            if row.get("job_title") == job["title"] and row.get("pay") == job["pay"]:
                job["location"] = region
                job["application_checked_at"] = stamp.astimezone(timezone.utc).date().isoformat()
    return data


def collect(now=None):
    now = now or datetime.now(timezone.utc)
    request = Request(OPEN_DATA, headers={"User-Agent": "TundeKozmaJobsDirectory/1.1 (+https://www.tundekozma.com)", "Accept": "application/json"})
    with urlopen(request, timeout=30) as response:
        body = response.read(MAX_BYTES + 1)
    if len(body) > MAX_BYTES:
        raise ValueError("Oversized open-data response")
    overrides = json.loads(OVERRIDES_PATH.read_text(encoding="utf-8"))
    return add_verified_locations(parse_data(json.loads(body), now, overrides), now)


def main():
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    try:
        data = collect()
    except Exception as error:
        LOGGER.error("Update skipped to protect the last good list: %s", error)
        return 1
    DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
    if DATA_PATH.exists():
        try:
            if json.loads(DATA_PATH.read_text(encoding="utf-8")) == data:
                LOGGER.info("No changes")
                return 0
        except ValueError:
            pass
    tmp = DATA_PATH.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(DATA_PATH)
    LOGGER.info("Wrote %d recently listed positions", len(data["jobs"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
