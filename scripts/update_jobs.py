#!/usr/bin/env python3
"""Update a tiny public job-title directory from public TrainerGigs RSS feeds.

Uses published RSS, not micro1 scraping. Stores only role titles, an optional
hourly rate found in the feed, category, and published date. Never republishes
full job descriptions or third-party outbound application links.

Stdlib only; intended for GitHub Actions on a daily schedule.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
import html
import json
import logging
import re
import sys
import time
from urllib.request import Request, urlopen
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = ROOT / "data" / "jobs.json"
SOURCE = "https://trainergigs.com/jobs-widget"
BASE = "https://trainergigs.com"
FEEDS = {
    "Language & Audio": "feed-language-audio.xml",
    "Research": "feed-research-studies.xml",
    "Software Engineering": "feed-software-engineering.xml",
    "Finance": "feed-finance.xml",
    "Science & Research": "feed-sciences-research.xml",
    "Healthcare": "feed-medicine.xml",
    "Business & Operations": "feed-business-operations.xml",
    "Legal": "feed-law.xml",
    "Arts & Design": "feed-arts-design.xml",
    "Engineering": "feed-applied-engineering.xml",
    "Generalist": "feed-generalist.xml",
    "Robotics": "feed-robotics.xml",
    "Education": "feed-education.xml",
    "Data Analysis": "feed-data-analysis.xml",
}
MAIN_FEED = "feed.xml"
MAX_AGE_DAYS = 30
MAX_POSTS = 160
# The source posts micro1 positions as job-micro1-{uuid} on its own site.
ROLE_ID = re.compile(r"/job-micro1-([a-f0-9-]{12,40})(?:[/?#]|$)", re.I)
USD_PAY = re.compile(r"\$\s?\d{1,3}(?:,\d{3})?(?:\.\d{1,2})?(?:\s*[-–—to]+\s*\$?\s?\d{1,3}(?:,\d{3})?(?:\.\d{1,2})?)?\s*(?:/\s*(?:hr|hour)|per\s+hour)\b", re.I)
LOGGER = logging.getLogger("update_jobs")


def clean_title(raw: str) -> str:
    title = html.unescape(re.sub(r"<[^>]*>", "", raw)).strip()
    title = re.sub(r"\s+(?:at|on)\s+micro1\b", "", title, flags=re.I)
    title = re.sub(r"\s*\|\s*micro1\s*$", "", title, flags=re.I)
    title = re.sub(r"\s*[·|—-]\s*micro1\s*$", "", title, flags=re.I)
    title = re.sub(r"^micro1\s*[:|—-]\s*", "", title, flags=re.I)
    title = re.sub(r"\bmicro1\b", "", title, flags=re.I)
    title = re.sub(r"\s+", " ", title).strip(" -|·:")
    return title


def parse_date(raw: str) -> str | None:
    if not raw:
        return None
    try:
        parsed = parsedate_to_datetime(raw)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc).date().isoformat()
    except (ValueError, TypeError, IndexError):
        try:
            return datetime.fromisoformat(raw.replace("Z", "+00:00")).date().isoformat()
        except ValueError:
            return None


def get(node: ET.Element, local: str) -> str:
    for child in node:
        if child.tag.split("}")[-1].lower() == local.lower():
            return "".join(child.itertext()).strip()
    return ""


def parse_feed(xml_data: bytes, field: str, today: datetime) -> list[dict]:
    root = ET.fromstring(xml_data)
    items = root.findall(".//item")
    if not items:  # Atom fallback
        items = [n for n in root.iter() if n.tag.split("}")[-1] == "entry"]
    result: list[dict] = []
    for item in items:
        link = get(item, "link")
        if not link:
            for child in item:
                if child.tag.split("}")[-1] == "link" and child.attrib.get("href"):
                    link = child.attrib["href"]
                    break
        guid = get(item, "guid") or get(item, "id")
        match = ROLE_ID.search(link) or ROLE_ID.search(guid)
        if not match:
            continue
        title = clean_title(get(item, "title"))
        if not (4 <= len(title) <= 165):
            continue
        date = parse_date(get(item, "pubDate") or get(item, "published") or get(item, "updated"))
        if not date:
            continue
        listed_date = datetime.fromisoformat(date).replace(tzinfo=timezone.utc)
        if (today - listed_date) > timedelta(days=MAX_AGE_DAYS) or listed_date > today + timedelta(days=2):
            continue
        description = html.unescape(get(item, "description") or get(item, "summary"))
        # Prefer compensation from feed content if it is explicitly an hourly range.
        pay_match = USD_PAY.search(title) or USD_PAY.search(description[:1500])
        pay = re.sub(r"\s+", "", pay_match.group(0)).replace("perhour", "/hr") if pay_match else ""
        if pay and pay_match and pay_match.start() < len(title):
            title = clean_title(title.replace(pay_match.group(0), ""))
        if pay and pay.lower().endswith('/hour'):
            pay = pay[:-5] + '/hr'
        category = field
        if field == "Other":
            raw_category = get(item, "category")
            category = next((name for name in FEEDS if name.casefold() == raw_category.casefold()), "Other")
        result.append({"id": match.group(1).lower(), "title": title, "field": category, "pay": pay, "posted_at": date})
    return result


def read_url(url: str) -> bytes:
    request = Request(url, headers={"User-Agent": "TundeKozmaJobsFeedReader/1.0 (+https://www.tundekozma.com)", "Accept": "application/rss+xml, application/xml, text/xml;q=0.9"})
    with urlopen(request, timeout=18) as response:
        content = response.read(2_000_001)
    if len(content) > 2_000_000:
        raise ValueError("Oversized RSS feed")
    return content


def collect(now: datetime | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    unique: dict[str, dict] = {}
    succeeded = 0
    for field, filename in [*FEEDS.items(), ("Other", MAIN_FEED)]:
        url = f"{BASE}/{filename}"
        try:
            body = read_url(url)
            roles = parse_feed(body, field, now)
            succeeded += 1
            LOGGER.info("%s: %d micro1 roles", field, len(roles))
            for role in roles:
                older = unique.get(role["id"])
                if older is None:
                    unique[role["id"]] = role
                elif not older.get("pay") and role["pay"]:
                    older["pay"] = role["pay"]
        except Exception as error:  # One feed outage must not remove last good listing.
            LOGGER.warning("Feed unavailable %s: %s", url, error)
        time.sleep(0.25)
    if succeeded < 5 or len(unique) < 3:
        raise RuntimeError(f"Insufficient feed data: {succeeded}/{len(FEEDS) + 1} feeds, {len(unique)} roles; previous file left untouched")
    roles = sorted(unique.values(), key=lambda x: (x["posted_at"], x["id"]), reverse=True)[:MAX_POSTS]
    return {"checked_at": now.date().isoformat(), "source": {"name": "TrainerGigs public RSS", "url": SOURCE}, "jobs": roles}


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    try:
        data = collect()
    except Exception as error:
        LOGGER.error("Update skipped to protect the last good feed: %s", error)
        return 1
    DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
    current = None
    if DATA_PATH.exists():
        try:
            current = json.loads(DATA_PATH.read_text(encoding="utf-8"))
        except ValueError:
            pass
    if current == data:
        LOGGER.info("No changes")
        return 0
    temp = DATA_PATH.with_suffix(".json.tmp")
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temp.replace(DATA_PATH)
    LOGGER.info("Wrote %d recently listed positions", len(data["jobs"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())