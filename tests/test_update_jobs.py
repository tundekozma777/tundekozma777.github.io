import sys
from pathlib import Path
from datetime import datetime, timezone
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from update_jobs import parse_feed, clean_title, parse_date

FEED=b'''<?xml version="1.0" encoding="utf-8"?>
<rss version="2.0"><channel><title>Recent opportunities</title>
<item><title>AI Language Evaluator at micro1</title><link>https://trainergigs.com/job-micro1-92adefba-ef8c-4d8f-8eee-ed78c1c663b8</link><description>Pay: $30-$60/hr, remote</description><pubDate>Sun, 13 Dec 2026 10:00:00 GMT</pubDate></item>
<item><title>Other Platform Job</title><link>https://trainergigs.com/job-company-abc</link><pubDate>Sun, 13 Dec 2026 10:00:00 GMT</pubDate></item>
<item><title>Old position</title><link>https://trainergigs.com/job-micro1-aabbccdd-eeff-1234-aabb-999999999999</link><pubDate>Wed, 01 Jul 2026 09:00:00 GMT</pubDate></item>
</channel></rss>'''

class TestFeed(unittest.TestCase):
    def test_only_recent_micro1(self):
        jobs=parse_feed(FEED,'Language & Audio',datetime(2026,12,14,tzinfo=timezone.utc))
        self.assertEqual(len(jobs),1)
        self.assertEqual(jobs[0]['title'],'AI Language Evaluator')
        self.assertEqual(jobs[0]['pay'],'$30-$60/hr')
        self.assertEqual(jobs[0]['posted_at'],'2026-12-13')
    def test_dates(self):
        self.assertEqual(parse_date('Sun, 13 Dec 2026 10:00:00 GMT'),'2026-12-13')
    def test_title_cleaning(self):
        self.assertEqual(clean_title(' Software Engineer | micro1 '),'Software Engineer')

if __name__=='__main__':unittest.main()