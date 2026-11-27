import json,sqlite3,subprocess,sys,tempfile,unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import date,timedelta
from pathlib import Path
from verify.__main__ import demo
from verify.journal import Journal
from verify.model import compare_domain,source_url,hostname,risk_lines
from verify.render import document
class Evidence(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/"store.db"
        self.today=date(2026,11,28);self.db=Journal(self.path,lambda:self.today);self.addCleanup(self.db.db.close)
        self.id=self.db.create("Synthetic Employer","Intern","internship","example.org","person@example.org","Share your OTP 123456.")
    def observe(self,stance="supports",observed=None,**kw):
        return self.db.add(self.id,"vacancy",stance,"https://example.org/jobs",kw.get("detail","Reviewed synthetic source"),(observed or self.today).isoformat(),kw.get("replaces"))
    def status(self):return self.db.report(self.id)["claims"]["vacancy"]["status"]
    def test_raw_message_and_personal_mailbox_omitted(self):
        body=json.dumps(self.db.report(self.id))
        self.assertNotIn("123456",body);self.assertNotIn("person@",body);self.assertIn("Credential request wording",body)
    def test_initial_missing_then_unverified(self):
        self.assertEqual(self.status(),"Missing evidence");self.observe("unverified");self.assertEqual(self.status(),"Unverified claim")
    def test_conflict_retained_with_sources(self):
        self.observe();self.observe("contradicts")
        self.assertEqual(self.status(),"Conflicting sources");self.assertEqual(len(self.db.report(self.id)["observations"]),2)
    def test_corrected_observations_preserve_history(self):
        old=self.observe();self.observe("contradicts",replaces=old)
        self.assertEqual(self.status(),"Contradicted by reviewer evidence")
        with self.assertRaises(ValueError):self.observe("unverified",replaces=old)
        self.assertEqual(len(self.db.report(self.id)["observations"]),2)
    def test_90_day_boundary(self):
        self.observe(observed=self.today-timedelta(days=90));self.assertEqual(self.status(),"Supported by reviewer evidence")
        self.today+=timedelta(days=1);self.assertEqual(self.status(),"Evidence needs renewal")
    def test_future_date_and_other_case_replacement(self):
        with self.assertRaises(ValueError):self.observe(observed=self.today+timedelta(days=1))
        old=self.observe()
        second=self.db.create("B","Role","job")
        with self.assertRaises(ValueError):self.db.add(second,"vacancy","supports","https://example.org/b","Other",self.today.isoformat(),old)
        with self.assertRaises(ValueError):self.db.add(self.id,"fees","supports","https://example.org/b","Other",self.today.isoformat(),old)
    def test_concurrent_identical_observation_is_idempotent(self):
        def insert(_):
            db=Journal(self.path,lambda:self.today)
            try:return db.add(self.id,"fees","supports","https://example.org/fee","Terms reviewed",self.today.isoformat())
            finally:db.db.close()
        with ThreadPoolExecutor(3) as pool:ids=list(pool.map(insert,range(3)))
        self.assertEqual(len(set(ids)),1)
    def test_application_stage_independent_and_retry_safe(self):
        self.db.move(self.id,"applied");self.db.move(self.id,"applied")
        self.assertEqual(len(self.db.report(self.id)["stages"]),2);self.assertEqual(self.status(),"Missing evidence")
    def test_untrusted_report_fields_escaped(self):
        self.observe(detail="<b>plain reviewer note</b>")
        page=document(self.db.report(self.id));self.assertNotIn("<b>plain reviewer note",page);self.assertIn("&lt;b&gt;plain",page);self.assertNotIn("<script",page)
    def test_source_validation(self):
        for s in ("javascript:alert(0)","http://example.org","https://name:pass@example.org/x","https://example.org/?secret=1","https://a.local/x","https://127.0.0.1/","https://example.org:8000/x","https://example.org/a b"):
            with self.subTest(s=s),self.assertRaises(ValueError):source_url(s)
        self.assertEqual(source_url("https://Example.org/jobs"),"https://example.org/jobs")
    def test_domain_comparison_does_not_promote_company(self):
        self.assertIn("Different",compare_domain("example.org","example.org.invalid"))
        self.assertIn("subdomain",compare_domain("example.org","jobs.example.org"))
        self.assertIn("Consumer",compare_domain("gmail.com","gmail.com"))
        self.assertEqual(self.db.report(self.id)["claims"]["company"]["status"],"Missing evidence")
    def test_fee_negation(self):
        self.assertEqual(risk_lines("No registration fee for this job."),[])
        self.assertEqual(risk_lines("Please pay a deposit.")[0]["line"],1)
    def test_demo_and_offline_export_round_trip(self):
        ident=demo(self.db);out=Path(self.tmp.name)/"report.html"
        cmd=[sys.executable,"-m","verify","--db",str(self.path),"export",str(ident),str(out)]
        self.assertEqual(subprocess.run(cmd,capture_output=True).returncode,0)
        self.assertIn("Conflicting sources",out.read_text())
        self.assertEqual(subprocess.run(cmd,capture_output=True).returncode,2)
    def test_unknown_id_and_invalid_category(self):
        with self.assertRaises(ValueError):self.db.move(999,"applied")
        with self.assertRaises(ValueError):self.db.create("X","Y","invalid")
        self.assertEqual(len(self.db.list()),1)
