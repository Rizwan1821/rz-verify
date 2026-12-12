import argparse,json,os,sqlite3,sys
from datetime import date
from pathlib import Path
from .journal import Journal
from .model import CLAIMS,STAGES
from .render import document

def demo(db):
    ident=db.create("Example Cooperative","Software engineering intern","internship","example.org","talent@example.org","A registration fee is mentioned in the recruiter message.")
    today=db.clock().isoformat()
    db.add(ident,"vacancy","supports","https://example.org/careers","Synthetic careers listing displays this role.",today)
    db.add(ident,"fees","supports","https://example.org/careers/terms","Synthetic terms describe an upfront fee.",today)
    db.add(ident,"fees","contradicts","https://example.org/careers/notice","A second synthetic notice states applications are free.",today)
    db.move(ident,"applied");return ident
def main():
    p=argparse.ArgumentParser(description="Maintain a private employment evidence journal.")
    p.add_argument("--db",default=os.getenv("RZ_VERIFY_DB",str(Path.home()/".local/share/rz-verify/cases.sqlite3")))
    sub=p.add_subparsers(dest="action",required=True)
    new=sub.add_parser("new");new.add_argument("employer");new.add_argument("position")
    new.add_argument("--kind",choices=["job","internship"],default="internship");new.add_argument("--domain",default="");new.add_argument("--sender",default="");new.add_argument("--message-file",type=Path)
    ev=sub.add_parser("evidence");ev.add_argument("case",type=int);ev.add_argument("claim",choices=CLAIMS);ev.add_argument("stance",choices=["supports","contradicts","unverified"]);ev.add_argument("source");ev.add_argument("detail");ev.add_argument("--observed",default=date.today().isoformat());ev.add_argument("--replaces",type=int)
    stage=sub.add_parser("stage");stage.add_argument("case",type=int);stage.add_argument("stage",choices=STAGES)
    digest = sub.add_parser("digest", help="Print a case fingerprint or compare a trusted copy.")
    digest.add_argument("case", type=int)
    digest.add_argument("--expect")
    show=sub.add_parser("show");show.add_argument("case",type=int)
    out=sub.add_parser("export");out.add_argument("case",type=int);out.add_argument("file",type=Path)
    sub.add_parser("list");sub.add_parser("demo")
    a=p.parse_args();db=None
    try:
        os.umask(0o077);db=Journal(a.db)
        if a.action=="new":
            text=""
            if a.message_file:
                with a.message_file.open(encoding="utf-8-sig") as f:text=f.read(24001)
            print("Case",db.create(a.employer,a.position,a.kind,a.domain,a.sender,text))
        elif a.action=="evidence":print("Observation",db.add(a.case,a.claim,a.stance,a.source,a.detail,a.observed,a.replaces))
        elif a.action=="stage":db.move(a.case,a.stage);print("Stage recorded.")
        elif a.action=="demo":print("Synthetic case",demo(db))
        elif a.action=="list":print(json.dumps(db.list(),indent=2,ensure_ascii=False))
        elif a.action == "digest":
            current = db.report(a.case)["case_sha256"]
            if a.expect is not None and a.expect.lower() != current:
                raise ValueError("Case fingerprint mismatch. Review changes before relying on this dossier.")
            print(current)
        elif a.action=="show":print(json.dumps(db.report(a.case),indent=2,ensure_ascii=False))
        else:
            report=db.report(a.case);suffix=a.file.suffix.lower()
            if suffix not in {".json",".html"}:raise ValueError("Choose a new .json or .html output path.")
            value=document(report) if suffix==".html" else json.dumps(report,ensure_ascii=False,indent=2)
            with a.file.open("x",encoding="utf-8") as f:f.write(value)
            print("Saved",a.file)
    except (OSError,sqlite3.Error,ValueError) as exc:print(str(exc),file=sys.stderr);return 2
    finally:
        if db:db.db.close()
    return 0
if __name__=="__main__":raise SystemExit(main())
