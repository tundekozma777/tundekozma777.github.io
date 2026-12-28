import datetime as dt
import importlib.util
import pathlib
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
    def test_destination(self):
        self.assertFalse(a.verify_saved({'metadata':{'title':'T','url':None,'board':{'serviceId':'B'}}},'https://example.com','B','T'))
        self.assertTrue(a.verify_saved({'metadata':{'title':'T','url':'https://example.com','board':{'serviceId':'B'}}},'https://example.com','B','T'))
    def test_slots(self):
        self.assertTrue(a.SLOT.fullmatch('2026-12-27-15.json'))
        self.assertFalse(a.SLOT.fullmatch('2026-12-27-16.json'))
        self.assertFalse(a.SLOT.fullmatch('../2026-12-27-15.json'))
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
    def test_owner_approved_one_time_slot(self):
        jid='36e76ca9-8c78-4508-ad3a-817e9a12dfea'
        self.assertEqual(a.slot_due(pathlib.Path('2026-12-28-15.json'),jid).minute,20)
        self.assertEqual(a.slot_due(pathlib.Path('2026-12-28-15.json'),'other').minute,0)
        self.assertEqual(a.slot_due(pathlib.Path('2026-12-29-15.json'),jid).minute,0)
        self.assertEqual(a.slot_due(pathlib.Path('2026-12-28-19.json'),jid).minute,0)
if __name__=='__main__':unittest.main()
