import sys
from pathlib import Path
from datetime import datetime, timezone
import json
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from update_jobs import apply_referral_overrides, clean_title, day, parse_data

class TestUpdate(unittest.TestCase):
    def test_title_cleaning(self):
        self.assertEqual(clean_title(" Software Engineer | micro1 "), "Software Engineer")

    def test_dates(self):
        self.assertEqual(str(day("2026-12-19")), "2026-12-19")
        self.assertIsNone(day("2026-02-30"))

    def test_refresh_preserves_manual_links_and_exclusions(self):
        overrides = json.loads((ROOT / "data/referral-overrides.json").read_text())
        current = json.loads((ROOT / "data/jobs.json").read_text())
        # Synthetic refresh of the current list, including the excluded ID.
        rows = [dict(id="job-micro1-" + j["id"], title=j["title"], field=j["field"],
                     platform="micro1", kind="role", posted="2026-12-19",
                     pay_unit="hr", pay_min=30, pay_max=45,
                     apply_url="https://untrusted.example") for j in current["jobs"]]
        for excluded in overrides["excluded_ids"]:
            rows.append(dict(rows[0], id="job-micro1-" + excluded, title="Family Medicine Physician"))
        refreshed = parse_data({"counted":"2026-12-19","roles":rows},
                               datetime(2026,12,19,tzinfo=timezone.utc), overrides)
        actual = {j["id"]:j for j in refreshed["jobs"]}
        self.assertTrue(set(actual).isdisjoint(overrides["excluded_ids"]))
        for j in current["jobs"]:
            self.assertEqual(actual[j["id"]].get("apply_url"), overrides["apply_urls"].get(j["id"]))
        self.assertEqual(sum("apply_url" in j for j in actual.values()),
                         sum(j["id"] in overrides["apply_urls"] for j in current["jobs"]))

    def test_manual_role_survives_missing_source_and_expires(self):
        overrides = json.loads((ROOT / "data/referral-overrides.json").read_text())
        manual = overrides["manual_jobs"][0]
        rows = [dict(id="job-micro1-" + str(i).zfill(8) + "-0000-0000-0000-000000000000",
                     title="Software Engineer", field="Software Engineering",
                     platform="micro1", kind="role", posted="2026-12-19")
                for i in range(3)]
        refreshed = parse_data({"counted":"2026-12-19","roles":rows},
                               datetime(2026,12,19,tzinfo=timezone.utc), overrides)
        found = [j for j in refreshed["jobs"] if j["id"] == manual["id"]]
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]["apply_url"], overrides["apply_urls"][manual["id"]])
        self.assertTrue(found[0]["manual"])
        for row in rows:
            row["posted"] = "2027-01-19"
        refreshed = parse_data({"counted":"2027-01-19","roles":rows},
                               datetime(2027,1,19,tzinfo=timezone.utc), overrides)
        self.assertFalse(any(j["id"] == manual["id"] for j in refreshed["jobs"]))

    def test_invalid_manual_url_is_ignored(self):
        roles = [{"id":"test","apply_url":"https://untrusted.example"}]
        self.assertEqual(apply_referral_overrides(roles, {"apply_urls":{"test":"javascript:alert(1)"}}),
                         [{"id":"test"}])

if __name__ == "__main__":
    unittest.main()
