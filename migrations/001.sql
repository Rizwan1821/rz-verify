CREATE TABLE IF NOT EXISTS cases(
 id INTEGER PRIMARY KEY, employer TEXT NOT NULL, position TEXT NOT NULL, category TEXT NOT NULL,
 domain TEXT NOT NULL, recruiter TEXT NOT NULL, opened TEXT NOT NULL, notes TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS observations(
 id INTEGER PRIMARY KEY, case_id INTEGER NOT NULL REFERENCES cases(id), claim TEXT NOT NULL,
 stance TEXT NOT NULL, source TEXT NOT NULL, detail TEXT NOT NULL, observed TEXT NOT NULL,
 recorded TEXT NOT NULL, replaces INTEGER UNIQUE REFERENCES observations(id)
);
CREATE INDEX IF NOT EXISTS observations_by_case ON observations(case_id,id);
CREATE TABLE IF NOT EXISTS stages(id INTEGER PRIMARY KEY, case_id INTEGER NOT NULL REFERENCES cases(id), stage TEXT NOT NULL, at TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS stages_by_case ON stages(case_id,id);
PRAGMA user_version=1;
