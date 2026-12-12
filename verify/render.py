from html import escape
from pathlib import Path
from .model import CLAIMS
def h(x):return escape(str(x),quote=True)
def document(report):
    case=report["case"];claims=report["claims"];obs=report["observations"]
    rows="".join(f'<tr><th scope="row">{h(CLAIMS[k])}</th><td>{h(v["status"])}</td><td>{v["current"]} current · {v["stale"]} stale</td></tr>' for k,v in claims.items())
    replaced={o["replaces"] for o in obs}
    timeline=[]
    for o in reversed(obs):
        current="superseded" if o["id"] in replaced else o["stance"]
        timeline.append(f'<li><small>#{o["id"]} · {h(o["observed"])} · recorded {h(o["recorded"])} · {h(current)}</small><h3>{h(CLAIMS[o["claim"]])}</h3><p>{h(o["detail"])}</p><code>{h(o["source"])}</code><p>{h(o["source_relation"])}</p></li>')
    flags="".join(f'<li>{h(f["kind"])} · line {f["line"]}</li>' for f in report["flags"]) or "<li>No supported wording matched.</li>"
    stages="".join(f'<li>{h(e["at"])} · {h(e["stage"])}</li>' for e in report["stages"])
    style=(Path(__file__).resolve().parents[1]/"assets"/"dossier.css").read_text()
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'"><title>{h(case["employer"])} · RZ Verify</title><style>{style}</style></head><body>
    <header><b>RZ Verify</b><span>Private opportunity dossier</span></header><main><div class="mast"><small>CASE {case["id"]:03d} · {h(case["category"]).upper()}</small><h1>{h(case["position"])}</h1><p>{h(case["employer"])} · Reviewed {h(report["as_of"])}</p></div><div class="cols"><article><h2>Claim register</h2><table><thead><tr><th>Claim</th><th>Assessment</th><th>Coverage</th></tr></thead><tbody>{rows}</tbody></table>
    <h2>Evidence timeline</h2><ol class="evidence">{"".join(timeline) or "<li>No reviewer observations yet.</li>"}</ol></article>
    <aside><h2>Application</h2><ul>{stages}</ul><h2>Domain comparison</h2><p>{h(report["domains"])}</p><small>Employer · {h(case["domain"] or "missing")}<br>Recruiter · {h(case["recruiter"] or "missing")}</small><h2>Message indicators</h2><ul>{flags}</ul></aside></div><footer>Case SHA-256 <code style="overflow-wrap:anywhere">{h(report["case_sha256"])}</code><br>Evidence comes from the reviewer. Domain similarity and fee wording alone cannot establish the authenticity of this vacancy.</footer></main></body></html>'''
