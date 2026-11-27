# Local deployment
Use a computer with Python 3.11+ and sqlite3 support. No application server, cloud account, TLS configuration, database service or environment secret is required. The default data path is ~/.local/share/rz-verify/cases.sqlite3. Use --db before a subcommand or set RZ_VERIFY_DB to select another file. On Windows use a private folder under your user profile. Local computation and storage are the operating costs.
```powershell
Set-Location "$HOME\Downloads"
Expand-Archive .\RZ-Verify.zip -DestinationPath .\RIZ-Verify-Release
Set-Location .\RIZ-Verify-Release\rz-verify
code .
py -3 -m compileall -q verify
py -3 -m unittest discover -s tests -v
py -3 -m verify --db runtime/demo.db demo
py -3 -m verify --db runtime/demo.db export 1 runtime/dossier.html
Start-Process .\runtime\dossier.html
```
For Linux substitute python3 and open the HTML report with your browser, or xdg-open. Use a fresh file for each export; an existing file is preserved. For backups, stop all writers, copy the DB to private encrypted storage and run list/show on the copy. For an upgrade, unpack a fresh release, run tests, try a database copy and compare a known case and its timeline. To roll back use the previous release and its matched backup. Retain or delete exported HTML and JSON separately. Local storage is not encrypted by the application. A report may include identifying notes typed by the reviewer.
Troubleshooting: unknown case usually indicates the wrong --db path or case ID. List cases in the same DB. An invalid source needs a public HTTPS hostname without query credentials, a fragment or angled brackets. A blocked export path needs a new filename in an existing directory. If SQLite is busy, let the active writer finish and retry. Repeating the exact evidence or stage change is safe.
