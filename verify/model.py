import ipaddress
import re
from datetime import date
from urllib.parse import urlsplit

CLAIMS = {"company":"Employer identity is corroborated","vacancy":"Vacancy or internship exists","recruiter":"Recruiter is authorized","fees":"An upfront recruitment fee is required"}
STAGES = ("considering","applied","interview","offered","closed")
AGE = 90
CONSUMER_DOMAINS={"gmail.com","outlook.com","yahoo.com","hotmail.com","proton.me","icloud.com","live.com"}
def field(value,name,maximum=200):
    if not isinstance(value,str) or not value.strip() or len(value)>maximum or any(ord(c)<32 or ord(c)==127 for c in value):
        raise ValueError(f"Invalid {name} (1–{maximum} printable characters).")
    return value.strip()
def hostname(value):
    try:host=value.encode("idna").decode("ascii").lower().rstrip(".")
    except UnicodeError as exc:raise ValueError("Invalid domain.") from exc
    if (not host or len(host)>253 or "." not in host or host.endswith((".localhost",".local",".internal")) or
            not re.fullmatch(r"[a-z]{2,63}|xn--[a-z0-9-]{2,59}",host.rsplit(".",1)[-1]) or
            any(not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?",x) for x in host.split("."))):
        raise ValueError("Use a public domain name.")
    try:ipaddress.ip_address(host)
    except ValueError:return host
    raise ValueError("IP addresses are unsupported.")
def source_url(value):
    value=field(value,"source URL",350)
    if any(c.isspace() or c in "<>\\\"'" for c in value):raise ValueError("Invalid source URL.")
    p=urlsplit(value)
    if p.scheme!="https" or not p.hostname or p.username is not None or p.password is not None or p.port not in (443,None) or p.query or p.fragment:
        raise ValueError("Use a public HTTPS source URL without credentials, query or fragment.")
    return "https://"+hostname(p.hostname)+(p.path or "/")
def email_domain(value):
    if not value:return ""
    if value.count("@")!=1:raise ValueError("Enter a recruiter email or leave it blank.")
    local,host=value.rsplit("@",1)
    field(local,"email local part",64)
    return hostname(host)
def compare_domain(official,sender):
    if not official or not sender:return "Missing a domain for comparison"
    if sender in CONSUMER_DOMAINS or official in CONSUMER_DOMAINS:return "Consumer email domain · independent confirmation needed"
    if official==sender:return "Exact domain string match"
    if sender.endswith("."+official):return "A subdomain of the supplied domain"
    if sender.startswith(official+"."):
        return "Different domain · supplied name appears as a misleading prefix"
    if any(part.startswith("xn--") for part in sender.split(".")):
        return "Different internationalized domain · check spelling independently"
    return "Different domain strings · confirm independently"
def risk_lines(text):
    if len(text)>24000:raise ValueError("Message exceeds 24,000 characters.")
    result=[]
    for i,line in enumerate(text.splitlines(),1):
        # Keep negation local, but retain at most one flag of each kind per line.
        payment = credential = False
        for clause in re.split(r"[.!?;।—]|\b(?:but|however|yet)\b", line.lower().replace("’", "'")):
            clean = " ".join(clause.split())
            for fee in re.finditer(r"\b(?:registration fee|processing fee|pay (?:a |the )?deposit|refundable deposit)\b", clean):
                if not re.search(r"\b(?:no|never|do not|don't|never pay|don't pay|do not pay)(?: a| the| any)?\s+$", clean[max(0, fee.start()-32):fee.start()]):
                    payment = True
                    break
            for request in re.finditer(r"\b(?:send|share|submit)\b(?=.{0,30}\b(?:otp|upi pin|password)\b)", clean):
                if not re.search(r"\b(?:never|don't|do not)\s+$", clean[max(0, request.start()-32):request.start()]):
                    credential = True
                    break
        if payment:
            result.append({"line":i,"kind":"Upfront payment wording"})
        if credential:
            result.append({"line":i,"kind":"Credential request wording"})
    return result
def day(value):
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}",value):raise ValueError("Use YYYY-MM-DD.")
    return date.fromisoformat(value)
def evaluate(observations,today):
    replaced={o["replaces"] for o in observations if o["replaces"] is not None}
    result={}
    for key in CLAIMS:
        active=[o for o in observations if o["claim"]==key and o["id"] not in replaced]
        fresh=[o for o in active if 0<=(today-day(o["observed"])).days<=AGE]
        stale=len(active)-len(fresh)
        stances={o["stance"] for o in fresh}
        if {"supports","contradicts"}<=stances:status="Conflicting sources"
        elif "contradicts" in stances:status="Contradicted by reviewer evidence"
        elif "supports" in stances:status="Supported by reviewer evidence"
        elif fresh:status="Unverified claim"
        elif stale:status="Evidence needs renewal"
        else:status="Missing evidence"
        result[key]={"status":status,"current":len(fresh),"stale":stale,"observations":[o["id"] for o in fresh]}
    return result
