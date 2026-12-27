import sys
from pathlib import Path
from datetime import datetime, timezone, timedelta
import json
import unittest
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from update_jobs import apply_referral_overrides, clean_title, day, parse_data, add_verified_locations

class TestUpdate(unittest.TestCase):
    def test_title_cleaning(self):
        self.assertEqual(clean_title(" Software Engineer | micro1 "), "Software Engineer")

    def test_dates(self):
        self.assertEqual(str(day("2026-12-19")), "2026-12-19")
        self.assertIsNone(day("2026-02-30"))

    def test_refresh_preserves_manual_links_and_exclusions(self):
        overrides = json.loads((ROOT / "data/referral-overrides.json").read_text())
        current = json.loads((ROOT / "data/jobs.json").read_text())
        as_of = max(j["posted_at"] for j in current["jobs"])
        now = datetime.fromisoformat(as_of).replace(tzinfo=timezone.utc)
        # Synthetic refresh of the current list, including the excluded ID.
        rows = [dict(id="job-micro1-" + j["id"], title=j["title"], field=j["field"],
                     platform="micro1", kind="role", posted=as_of,
                     pay_unit="hr", pay_min=30, pay_max=45,
                     apply_url="https://untrusted.example") for j in current["jobs"]]
        for excluded in overrides["excluded_ids"]:
            rows.append(dict(rows[0], id="job-micro1-" + excluded, title="Family Medicine Physician"))
        refreshed = parse_data({"counted":as_of,"roles":rows}, now, overrides)
        actual = {j["id"]:j for j in refreshed["jobs"]}
        self.assertTrue(set(actual).isdisjoint(overrides["excluded_ids"]))
        for j in current["jobs"]:
            self.assertEqual(actual[j["id"]].get("apply_url"), overrides["apply_urls"].get(j["id"]))
        self.assertEqual(sum("apply_url" in j for j in actual.values()),
                         sum(j["id"] in overrides["apply_urls"] for j in current["jobs"]))

    def test_manual_role_survives_missing_source_and_expires(self):
        overrides = json.loads((ROOT / "data/referral-overrides.json").read_text())
        manual = overrides["manual_jobs"][0]
        as_of = manual["posted_at"]
        now = datetime.fromisoformat(as_of).replace(tzinfo=timezone.utc)
        rows = [dict(id="job-micro1-" + str(i).zfill(8) + "-0000-0000-0000-000000000000",
                     title="Software Engineer", field="Software Engineering",
                     platform="micro1", kind="role", posted=as_of)
                for i in range(3)]
        refreshed = parse_data({"counted":as_of,"roles":rows}, now, overrides)
        found = [j for j in refreshed["jobs"] if j["id"] == manual["id"]]
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]["apply_url"], overrides["apply_urls"][manual["id"]])
        self.assertTrue(found[0]["manual"])
        expired_at = now + timedelta(days=31)
        expired_day = expired_at.date().isoformat()
        for row in rows:
            row["posted"] = expired_day
        refreshed = parse_data({"counted":expired_day,"roles":rows}, expired_at, overrides)
        self.assertFalse(any(j["id"] == manual["id"] for j in refreshed["jobs"]))

    def test_verified_location_requires_recent_exact_job_match(self):
        now=datetime(2026,12,27,17,0,tzinfo=timezone.utc)
        record={"job_id":"test","job_title":"ML Engineer","pay":"$60/hr",
                "region":"Global, fully remote","verified_at":"2026-12-27T16:30:00Z"}
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/"2026-12-27-19.json"
            path.write_text(json.dumps(record))
            job={"id":"test","title":"ML Engineer","pay":"$60/hr","apply_url":"https://example.com"}
            data={"jobs":[job]}
            result=add_verified_locations(data,now,Path(tmp))
            self.assertEqual(result["jobs"][0]["location"],"Global, fully remote")
            self.assertEqual(result["jobs"][0]["application_checked_at"],"2026-12-27")
            job["pay"]="$80/hr"
            self.assertNotIn("location",add_verified_locations(data,now,Path(tmp))["jobs"][0])
            job["pay"]="$60/hr"
            self.assertNotIn("location",add_verified_locations(data,now+timedelta(days=8),Path(tmp))["jobs"][0])
            self.assertNotIn("location",add_verified_locations(data,now-timedelta(days=1),Path(tmp))["jobs"][0])

    def test_invalid_manual_url_is_ignored(self):
        roles = [{"id":"test","apply_url":"https://untrusted.example"}]
        self.assertEqual(apply_referral_overrides(roles, {"apply_urls":{"test":"javascript:alert(1)"}}),
                         [{"id":"test"}])

if __name__ == "__main__":
    unittest.main()
