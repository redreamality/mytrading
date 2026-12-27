CREATE TABLE IF NOT EXISTS cockpit_runs (
  id TEXT PRIMARY KEY,
  kind TEXT NOT NULL,
  run_date TEXT,
  status TEXT NOT NULL,
  source_path TEXT NOT NULL,
  metadata_json TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  UNIQUE(kind, source_path)
);

CREATE TABLE IF NOT EXISTS cockpit_artifacts (
  path TEXT PRIMARY KEY,
  artifact_type TEXT NOT NULL,
  entity_date TEXT,
  readable INTEGER NOT NULL DEFAULT 1,
  updated_at TEXT NOT NULL,
  metadata_json TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_cockpit_runs_kind_date ON cockpit_runs(kind, run_date);
CREATE INDEX IF NOT EXISTS idx_cockpit_artifacts_type_date ON cockpit_artifacts(artifact_type, entity_date);
