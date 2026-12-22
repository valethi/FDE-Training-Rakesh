-- One decision per job: the primary key makes a second decision impossible.
CREATE TABLE approval_decisions (
    job_id     INTEGER PRIMARY KEY REFERENCES jobs (id),
    decision   TEXT NOT NULL CHECK (decision IN ('approved', 'refused')),
    reason     TEXT,
    decided_by INTEGER NOT NULL REFERENCES users (id),
    decided_at TEXT NOT NULL,
    CHECK (decision = 'approved' OR length(trim(reason)) > 0)
);

-- Jobs that had not started when the rule arrived are held like new ones (Q2).
UPDATE jobs
SET status = 'awaiting_approval'
WHERE status = 'ready' AND is_emergency = 0 AND cost_pence > 50000;

CREATE INDEX jobs_by_status ON jobs (status);
