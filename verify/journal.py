import hashlib
import json
import sqlite3
from urllib.parse import urlsplit
from datetime import date
from pathlib import Path
from .model import CLAIMS,STAGES,compare_domain,day,email_domain,evaluate,field,hostname,risk_lines,source_url

class Journal:
    def __init__(self,filename,clock=date.today):
        path=Path(filename)
        path.parent.mkdir(parents=True,exist_ok=True)
        if path.is_symlink() or (path.exists() and (not path.is_file() or path.stat().st_nlink != 1)):
            raise ValueError("Choose a regular, unlinked database path in a private directory.")
        self.db=sqlite3.connect(path,timeout=5)
        self.db.row_factory=sqlite3.Row
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.executescript((Path(__file__).resolve().parents[1]/"migrations/001.sql").read_text())
        self.clock=clock
    def case(self,case_id):
        row=self.db.execute("SELECT * FROM cases WHERE id=?",(case_id,)).fetchone()
        if row is None:raise ValueError("Unknown case ID.")
        return dict(row)
    def create(self,employer,position,category,domain="",sender="",message=""):
        company=field(employer,"company",100);role=field(position,"position",120)
        if category not in {"job","internship"}:raise ValueError("Choose job or internship.")
        domain=hostname(domain) if domain else ""
        recruiter=email_domain(sender)
        indicators=risk_lines(message)
        stamp=self.clock().isoformat()
        with self.db:
            cur=self.db.execute("INSERT INTO cases(employer,position,category,domain,recruiter,opened,notes) VALUES(?,?,?,?,?,?,?)",
                                (company,role,category,domain,recruiter,stamp,json.dumps(indicators)))
            self.db.execute("INSERT INTO stages(case_id,stage,at) VALUES(?,'considering',?)",(cur.lastrowid,stamp))
            return cur.lastrowid
    def add(self,case_id,claim,stance,source,detail,observed,replaces=None):
        if claim not in CLAIMS or stance not in {"supports","contradicts","unverified"}:raise ValueError("Invalid claim or observation type.")
        url=source_url(source);note=field(detail,"observation",600);when=day(observed)
        now=self.clock()
        if when>now:raise ValueError("Evidence date is in the future.")
        with self.db:
            self.db.execute("BEGIN IMMEDIATE");self.case(case_id)
            prior=self.db.execute("SELECT id FROM observations WHERE case_id=? AND claim=? AND stance=? AND source=? AND detail=? AND observed=? AND replaces IS ?",(case_id,claim,stance,url,note,when.isoformat(),replaces)).fetchone()
            if prior:return prior["id"]
            if replaces is not None:
                old=self.db.execute("SELECT case_id,claim FROM observations WHERE id=?",(replaces,)).fetchone()
                if not old or old["case_id"]!=case_id or old["claim"]!=claim:raise ValueError("Replacement must belong to this case and claim.")
                if self.db.execute("SELECT 1 FROM observations WHERE replaces=?",(replaces,)).fetchone():raise ValueError("That observation was already replaced.")
            cur=self.db.execute("INSERT INTO observations(case_id,claim,stance,source,detail,observed,recorded,replaces) VALUES(?,?,?,?,?,?,?,?)",
                                (case_id,claim,stance,url,note,when.isoformat(),now.isoformat(),replaces))
            return cur.lastrowid
    def move(self,case_id,stage):
        if stage not in STAGES:raise ValueError("Unknown application stage.")
        with self.db:
            self.db.execute("BEGIN IMMEDIATE");self.case(case_id)
            latest=self.db.execute("SELECT stage FROM stages WHERE case_id=? ORDER BY id DESC LIMIT 1",(case_id,)).fetchone()
            if latest["stage"]!=stage:self.db.execute("INSERT INTO stages(case_id,stage,at) VALUES(?,?,?)",(case_id,stage,self.clock().isoformat()))
    def list(self):
        return [dict(row) for row in self.db.execute("SELECT id,employer,position,category,(SELECT stage FROM stages WHERE case_id=cases.id ORDER BY id DESC LIMIT 1) AS stage FROM cases ORDER BY id DESC")]
    def report(self,case_id):
        # Use one read transaction so corrections and stages cannot straddle snapshots.
        with self.db:
            self.db.execute("BEGIN")
            record = self.case(case_id)
            observations = [dict(row) for row in self.db.execute(
                "SELECT * FROM observations WHERE case_id=? ORDER BY id", (case_id,))]
            stages = [dict(row) for row in self.db.execute(
                "SELECT id,stage,at FROM stages WHERE case_id=? ORDER BY id", (case_id,))]
        material = ["rz-verify-case-v1", record, observations, stages]
        digest = hashlib.sha256(json.dumps(material, sort_keys=True, separators=(",", ":"),
                                           ensure_ascii=True).encode("ascii")).hexdigest()
        today = self.clock()
        flags = json.loads(record.pop("notes"))
        for row in stages:
            del row["id"]
        for row in observations:
            host = urlsplit(source_url(row["source"])).hostname
            row["source_relation"] = compare_domain(record["domain"], host)
        return dict(case=record, as_of=today.isoformat(), observations=observations,
                    stages=stages, flags=flags, case_sha256=digest,
                    domains=compare_domain(record["domain"], record["recruiter"]),
                    claims=evaluate(observations, today))
