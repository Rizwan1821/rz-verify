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
    def test_independent_requests_on_one_line(self):
        for sep in (". ", "; ", " but ", ", however ", " — "):
            with self.subTest(sep=sep):
                msg = "Hello\nNo registration fee" + sep + "pay a deposit. Pay a deposit."
                self.assertEqual(risk_lines(msg), [{"line":2, "kind":"Upfront payment wording"}])
        self.assertEqual(risk_lines("Never share your OTP. Do not submit a password."), [])
        self.assertEqual(risk_lines("Don't send your UPI PIN, but share your OTP."),
                         [{"line":1, "kind":"Credential request wording"}])
        self.assertEqual(risk_lines("Never pay a deposit. No processing fee."), [])
        self.assertEqual(risk_lines("No refundable deposit. Don’t pay a processing fee."), [])
        self.assertEqual(risk_lines("No registration fee and pay a deposit."),
                         [{"line":1, "kind":"Upfront payment wording"}])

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
    def test_fingerprint_ignores_time_and_other_cases(self):
        self.observe()
        original = self.db.report(self.id)["case_sha256"]
        demo(self.db)
        self.today += timedelta(days=91)
        self.assertEqual(self.status(), "Evidence needs renewal")
        self.assertEqual(self.db.report(self.id)["case_sha256"], original)

    def test_fingerprint_covers_superseded_notes_and_stages(self):
        first = self.observe()
        self.observe("contradicts", replaces=first)
        def digest():
            return self.db.report(self.id)["case_sha256"]
        before = digest()
        with self.db.db:
            self.db.db.execute("UPDATE observations SET detail='Changed' WHERE id=?", (first,))
        changed = digest()
        self.assertNotEqual(before, changed)
        self.db.move(self.id, "closed")
        self.assertNotEqual(changed, digest())

    def test_cli_fingerprint_and_export(self):
        import io
        import os
        from contextlib import redirect_stdout, redirect_stderr
        from unittest.mock import patch
        from verify.__main__ import main
        def command(*args, expected=0):
            output = io.StringIO()
            mask = os.umask(0o077)
            try:
                with patch.object(sys, "argv", ["verify", "--db", str(self.path), *args]), \
                     redirect_stdout(output), redirect_stderr(output):
                    self.assertEqual(main(), expected, output.getvalue())
            finally:
                os.umask(mask)
            return output.getvalue().strip()
        digest = command("digest", "1")
        self.assertRegex(digest, r"^[0-9a-f]{64}$")
        self.assertEqual(command("digest", "1", "--expect", digest), digest)
        command("stage", "1", "applied")
        self.assertIn("mismatch", command("digest", "1", "--expect", digest, expected=2))
        destination = self.path.with_suffix(".json")
        command("export", "1", str(destination))
        self.assertEqual(json.loads(destination.read_text())["case_sha256"], command("digest", "1"))
        command("export", "1", str(destination), expected=2)
        command("new", "Second", "Role")
        self.assertEqual(len(json.loads(command("list"))), 2)

    def test_relationship_has_no_effect_on_stance(self):
        self.db.add(self.id, "company", "unverified", "https://example.org.other.test/",
                    "Review required", self.today.isoformat())
        report = self.db.report(self.id)
        self.assertIn("misleading prefix", document(report))
        self.assertIn("recorded "+self.today.isoformat(), document(report))
        self.assertEqual(report["claims"]["company"]["status"], "Unverified claim")
        self.assertIn("internationalized", compare_domain("example.org", "xn--bcher-kva.example"))

    def test_negated_fee_does_not_mask_credential_request(self):
        self.assertEqual(risk_lines("No processing fee. Submit your password."),
                         [{"line": 1, "kind": "Credential request wording"}])

    def test_reject_linked_ledger(self):
        alias = self.path.with_suffix(".link")
        alias.hardlink_to(self.path)
        with self.assertRaises(ValueError):
            Journal(alias)
