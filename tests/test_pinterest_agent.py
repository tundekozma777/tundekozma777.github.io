import datetime as dt
import importlib.util
import pathlib
import json
import tempfile
from unittest.mock import patch
import unittest
spec=importlib.util.spec_from_file_location('agent',pathlib.Path(__file__).resolve().parents[1]/'scripts/pinterest_agent.py')
a=importlib.util.module_from_spec(spec);spec.loader.exec_module(a)
class Rules(unittest.TestCase):
    def test_dates(self):
        self.assertTrue(a.listed_by({'added_at':'2026-12-26'},dt.date(2026,12,27)))
        self.assertTrue(a.listed_by({'added_at':'2026-12-25'},dt.date(2026,12,27)))
        self.assertFalse(a.listed_by({'added_at':'invalid'},dt.date(2026,12,27)))
        self.assertFalse(a.listed_by({},dt.date(2026,12,27)))
        self.assertFalse(a.listed_by({'added_at':'2026-12-28'},dt.date(2026,12,27)))
    def test_dedup(self):
        self.assertTrue(a.duplicate('ML Engineer',[{'metadata':{'title':'Hiring: ML Engineer | $60/hour'}}]))
        self.assertFalse(a.duplicate('ML Engineer',[{'metadata':{'title':'Data Scientist'}}]))
    def test_duplicate_candidate_ids(self):
        one='00000000-0000-0000-0000-000000000001'
        two='00000000-0000-0000-0000-000000000002'
        jobs=[{'id':one,'title':'Senior Accounting Expert (CPA/EA)'},
              {'id':two,'title':'Pediatric Clinician'},
              {'id':'not-a-public-uuid','title':'Senior Accounting Expert (CPA/EA)'},
              {'id':one,'title':'Senior Accounting Expert (CPA/EA)'}]
        posts=[{'metadata':{'title':'Hiring: Senior Accounting Expert (CPA/EA) | Remote'},'text':'not logged'}]
        self.assertEqual(a.duplicate_candidate_ids(jobs,posts),[one])
    def test_daily_cap(self):
        d=dt.date(2026,12,27)
        rows=[{'id':'1','status':'sent','sentAt':'2026-12-26T23:00:00Z'},{'id':'2','status':'scheduled','dueAt':'2026-12-27T17:00:00Z'},{'id':'3','status':'draft','createdAt':'2026-12-27T17:00:00Z'}]
        self.assertEqual(a.day_posts(rows,d),{'1','2'})
    def test_athens_dst(self):
        self.assertEqual(dt.datetime(2027,7,1,15,tzinfo=a.TZ).astimezone(dt.timezone.utc).hour,12)
        self.assertEqual(dt.datetime(2027,1,1,15,tzinfo=a.TZ).astimezone(dt.timezone.utc).hour,13)
    def test_board(self):
        self.assertEqual(a.choose_board({'1':'Remote Healthcare & Medical Jobs','2':'Medical careers'},'healthcare-jobs'),'1')
        self.assertIsNone(a.choose_board({'2':'Legal Jobs'},'healthcare-jobs'))
        with self.assertRaises(a.Blocked):a.choose_board({'1':'Med & medical','2':'Healthcare'},'healthcare-jobs')
    def test_remote_board_exact_alias(self):
        rows={'a':'Remote Engineering & Robotics Jobs','b':'Remote Software Engineering & AI Jobs'}
        self.assertEqual(a.choose_board(rows,'engineering-jobs'),'a')
    def test_destination(self):
        self.assertFalse(a.verify_saved({'metadata':{'title':'T','url':None,'board':{'serviceId':'B'}}},'https://example.com','B','T'))
        self.assertTrue(a.verify_saved({'metadata':{'title':'T','url':'https://example.com','board':{'serviceId':'B'}}},'https://example.com','B','T'))
    def test_slots(self):
        self.assertEqual(a.SLOTS,{9,12,15,19,22})
        self.assertEqual(a.DAILY_CAP,5)
        for hour in a.SLOTS:
            self.assertTrue(a.SLOT.fullmatch(f'2026-12-29-{hour:02d}.json'))
        self.assertFalse(a.SLOT.fullmatch('2026-12-29-9.json'))
        self.assertFalse(a.SLOT.fullmatch('2026-12-27-16.json'))
        self.assertFalse(a.SLOT.fullmatch('../2026-12-27-15.json'))
    def test_five_slot_reservation_limit(self):
        jid='00000000-0000-0000-0000-000000000001'
        now=dt.datetime(2026,12,29,8,30,tzinfo=a.TZ)
        job={'id':jid,'title':'Test Role','pay':'$20/hr','added_at':'2026-12-28','apply_url':'https://example.com/post/'+jid}
        m={'job_id':jid,'job_title':'Test Role','pay':'$20/hr','region':'Remote',
           'verified_at':now.isoformat(),'title':'Test Role','description':'Test Role $20/hr Remote',
           'alt':'Test Role','image_sha256':'a'*64}
        with tempfile.TemporaryDirectory() as tmp:
            path=pathlib.Path(tmp)/'2026-12-29-09.json'
            path.write_text(json.dumps(m))
            entries=[(path,m)]+[(pathlib.Path(tmp)/f'2026-12-29-{hour:02d}.json',
                      {'job_id':str(hour),'job_title':f'Other role {hour}'}) for hour in (12,15,19,22)]
            with patch.object(a.subprocess,'check_output',return_value='engineering-jobs'):
                self.assertEqual(a.validate_manifest(path,now,[job],entries)[1].hour,9)
                with self.assertRaisesRegex(a.Blocked,'DAILY_RESERVATIONS_LIMIT'):
                    a.validate_manifest(path,now,[job],entries+[(pathlib.Path(tmp)/'2026-12-29-23.json',{'job_id':'23','job_title':'Another role'})])
    def test_scheduled_audit_after_midnight(self):
        paths=[pathlib.Path('2026-12-27-22.json')]
        self.assertTrue(a.recent_due_reservation(paths,dt.datetime(2026,12,28,1,54,tzinfo=a.TZ)))
    def test_scheduled_audit_normal_day(self):
        now=dt.datetime(2026,12,28,22,17,tzinfo=a.TZ)
        self.assertTrue(a.recent_due_reservation([pathlib.Path('2026-12-28-15.json')],now))
        self.assertFalse(a.recent_due_reservation([pathlib.Path('2026-12-27-22.json')],now))
        self.assertFalse(a.recent_due_reservation([],now))
    def test_scheduled_audit_not_due_or_invalid(self):
        now=dt.datetime(2026,12,28,21,30,tzinfo=a.TZ)
        self.assertFalse(a.recent_due_reservation([pathlib.Path('2026-12-28-22.json'),pathlib.Path('2026-99-99-15.json'),pathlib.Path('2026-12-28-20.json')],now))
    def test_owner_approved_dec29_recovery_slots(self):
        jid='522b2d9c-c511-4e01-a15a-862a055620f8'
        legal='ffd98004-ff80-4c36-9cf5-0b225fb46f2b'
        self.assertEqual(a.slot_due(pathlib.Path('2026-12-29-12.json'),jid).strftime('%H:%M'),'15:55')
        self.assertEqual(a.slot_due(pathlib.Path('2026-12-29-15.json'),legal).strftime('%H:%M'),'16:15')
        self.assertEqual(a.slot_due(pathlib.Path('2026-12-30-12.json'),jid).strftime('%H:%M'),'12:00')
        self.assertEqual(a.slot_due(pathlib.Path('2026-12-29-12.json'),'other').strftime('%H:%M'),'12:00')
    def test_owner_approved_one_time_slot(self):
        jid='36e76ca9-8c78-4508-ad3a-817e9a12dfea'
        self.assertEqual(a.slot_due(pathlib.Path('2026-12-28-15.json'),jid).minute,20)
        self.assertEqual(a.slot_due(pathlib.Path('2026-12-28-15.json'),'other').minute,0)
        self.assertEqual(a.slot_due(pathlib.Path('2026-12-29-15.json'),jid).minute,0)
        self.assertEqual(a.slot_due(pathlib.Path('2026-12-28-19.json'),jid).minute,0)
    def test_jan1_one_time_replacement(self):
        jid='56f60576-cc05-4348-8a6c-58b7f2b3f995'
        self.assertEqual(a.slot_due(pathlib.Path('2027-01-01-12.json'),jid).strftime('%H:%M'),'12:15')
        self.assertEqual(a.slot_due(pathlib.Path('2027-01-01-12.json'),'other').strftime('%H:%M'),'12:00')
        self.assertEqual(a.slot_due(pathlib.Path('2027-01-02-12.json'),jid).strftime('%H:%M'),'12:00')
class BlogRules(unittest.TestCase):
    def setUp(self):
        self.now=dt.datetime(2027,1,2,11,30,tzinfo=a.TZ)
        self.m={"kind":"blog","blog_slug":"prepare-for-an-ai-interview",
                "blog_title":"Preparing for an AI interview",
                "verified_at":self.now.isoformat(),"title":"How to Prepare for an AI Interview",
                "description":"Practical rehearsal tips. Read the guide on YourNextRole.",
                "alt":"A professional practices an interview.","image_sha256":"a"*64}
        self.url=a.ORIGIN+"/blog/prepare-for-an-ai-interview/"
    def test_blog_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=pathlib.Path(tmp)/"2027-01-02-12.json"; p.write_text(json.dumps(self.m))
            self.assertEqual(a.validate_manifest(p,self.now,[],[(p,self.m)])[2:],(self.url,"career-blog"))
            with self.assertRaisesRegex(a.Blocked,"BLOG_ALREADY_RESERVED_TODAY"):
                a.validate_manifest(p,self.now,[],[(p,self.m),(p.with_name("2027-01-02-09.json"),self.m)])
            with self.assertRaisesRegex(a.Blocked,"BLOG_RECENTLY_RESERVED"):
                a.validate_manifest(p,self.now,[],[(p,self.m),(p.with_name("2027-01-01-09.json"),self.m)])
            self.m["blog_slug"]="../jobs"
            p.write_text(json.dumps(self.m))
            with self.assertRaisesRegex(a.Blocked,"BLOG_SLUG_INVALID"):
                a.validate_manifest(p,self.now,[],[(p,self.m)])
    def test_live_blog_verification(self):
        good=f'<link rel="canonical" href="{self.url}"><h1>{self.m["blog_title"]}</h1><script>{{"@type":"BlogPosting"}}</script>'.encode()
        a.verify_blog_page(good,self.url,self.m["blog_title"])
        with self.assertRaisesRegex(a.Blocked,"BLOG_PAGE_NOT_VERIFIED"):
            a.verify_blog_page(good,self.url,"different")
        with self.assertRaisesRegex(a.Blocked,"BLOG_PAGE_NOT_VERIFIED"):
            a.verify_blog_page(good,a.ORIGIN+"/blog/wrong/",self.m["blog_title"])
    def test_mix_and_board(self):
        rows=[{"id":str(i),"status":"sent","dueAt":"2027-01-02T10:00:00+02:00","metadata":{"url":a.ORIGIN+"/categories/creative-jobs/"}} for i in range(4)]
        self.assertFalse(a.safe_mix({"job_id":"test"},rows,self.now.date()))
        self.assertTrue(a.safe_mix(self.m,rows,self.now.date()))
        blog={"id":"b","status":"sent","dueAt":"2027-01-02T09:00:00+02:00","metadata":{"url":self.url}}
        self.assertFalse(a.safe_mix(self.m,[blog],self.now.date()))
        self.assertTrue(a.safe_mix({"job_id":"test"},[blog]+rows[:3],self.now.date()))
        self.assertFalse(a.safe_mix({"job_id":"test"},[blog]+rows,self.now.date()))
        self.assertEqual(a.choose_board({"1":"Career Advice","2":"Legal Jobs"},"career-blog"),"1")
    def test_blog_duplicate_cooldown(self):
        p={"id":"1","status":"sent","sentAt":"2026-12-26T09:00:00+02:00","metadata":{"url":self.url,"title":"Previous angle"},"text":"Different description"}
        self.assertFalse(a.blog_duplicate(self.m,[p],self.now.date()))
        p["sentAt"]="2027-01-01T09:00:00+02:00"
        self.assertTrue(a.blog_duplicate(self.m,[p],self.now.date()))
        p["sentAt"]="2026-12-26T09:00:00+02:00"; p["status"]="draft"
        self.assertTrue(a.blog_duplicate(self.m,[p],self.now.date()))
        self.assertFalse(a.post_duplicate({"job_title":"AI Interview"},[p],self.now.date()))
    def test_blog_reservation_does_not_break_job(self):
        jid="00000000-0000-0000-0000-000000000001"
        job={"id":jid,"title":"Test Role","pay":"$20/hr","added_at":"2027-01-01","apply_url":"https://example.com/post/"+jid}
        m={"job_id":jid,"job_title":"Test Role","pay":"$20/hr","region":"Remote",
           "verified_at":self.now.isoformat(),"title":"Test Role","description":"Test Role $20/hr Remote",
           "alt":"Test Role","image_sha256":"a"*64}
        with tempfile.TemporaryDirectory() as tmp:
            p=pathlib.Path(tmp)/"2027-01-02-12.json";p.write_text(json.dumps(m))
            entries=[(p,m),(p.with_name("2027-01-02-09.json"),self.m)]
            with patch.object(a.subprocess,"check_output",return_value="engineering-jobs"):
                self.assertEqual(a.validate_manifest(p,self.now,[job],entries)[3],"engineering-jobs")
if __name__=='__main__':unittest.main()



