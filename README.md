# RZ Verify
Keep a research dossier for each internship or job application. Record the specific claim, what a source says, who supplied the observation and when you checked it. A company record, a vacancy listing and an authorized recruiter answer different questions. Conflicting evidence remains visible.
![Exported dossier showing conflicting fee evidence for the bundled synthetic opportunity](screenshots/dossier.png)

Start with the claim register. Then compare the dated observations beneath it. The HTML export keeps those observations alongside the operator’s assessment for offline review.
## Try a synthetic case
Run from the extracted directory with Python 3.11+. No packages or accounts.
```sh
python3 -m verify --db runtime/demo.db demo
python3 -m verify --db runtime/demo.db show 1
python3 -m verify --db runtime/demo.db export 1 runtime/dossier.html
```
Use the printed case ID if your database already contains cases. Open the exported HTML in a browser; it needs no internet connection. It uses an original print-friendly two-column layout. The CLI creates cases, records observations, tracks application stages and exports HTML or JSON.
## Review a real opportunity
```sh
python3 -m verify new "Example Studio" "Graduate intern" --kind internship --domain example.org --sender recruiter@example.org
python3 -m verify evidence 1 vacancy supports https://example.org/careers "I reviewed the vacancy listed on the independently located careers page."
python3 -m verify stage 1 interview
python3 -m verify list
```
Examples use fictional entities. Use the actual case ID and an independently reviewed public source. Pass --message-file to new for local checks of English payment and credential wording. Only the flag type and line number are retained. Recruiter email is reduced to its domain. To correct source evidence use evidence with --replaces OLD_OBSERVATION_ID. Observations over 90 days old remain in the audit trail and lose current support. For the fees claim, “supports” means the source indicates an upfront fee **is required**. It does not increase a credibility score.
**Boundaries.** All evidence is reviewed by the local operator. Literal domain comparisons do not establish ownership. This version does not query a government registry, verify employment, rank companies, or publish/moderate community feedback. Website references are printed as inert text. The local owner can modify the underlying DB, so the record is unsuitable as tamper-proof evidence.
[Operating guide](docs/deployment.md) · [Architecture](docs/architecture.md) · [Tests](docs/testing.md) · [Security](SECURITY.md). MIT. Developed with AI assistance.

## Check a case after a handoff

Run `python3 -m verify digest 1` and keep the 64-character result in a separate, trusted record. Before the next change, run `python3 -m verify digest 1 --expect "$SAVED_DIGEST"` with that earlier value. A mismatch returns exit code 2. Compare both records before accepting a replacement. Legitimate edits also change the digest.

Reports include the case digest, observation and recording dates, and how each source hostname relates to the supplied employer domain. A matching host cannot establish source reliability. Keep the database and exports in a private directory. Existing files remain plaintext. Linked database files are rejected.
