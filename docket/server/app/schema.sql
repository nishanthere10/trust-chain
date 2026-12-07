-- TrustChain AI — SQLite Schema (Phase A)
-- Applied on every startup via app/db.py
PRAGMA user_version = 1;

-- ---------------------------------------------------------------- cases
CREATE TABLE IF NOT EXISTS cases (
    id                       TEXT PRIMARY KEY,
    borrower_id              TEXT NOT NULL,
    display_name             TEXT NOT NULL,
    persona                  TEXT NOT NULL,
    domain                   TEXT NOT NULL DEFAULT 'loan_recovery',
    loan_type                TEXT,
    principal_paise          INTEGER NOT NULL DEFAULT 0 CHECK (principal_paise >= 0),
    outstanding_paise        INTEGER NOT NULL DEFAULT 0 CHECK (outstanding_paise >= 0),
    overdue_paise            INTEGER NOT NULL DEFAULT 0 CHECK (overdue_paise >= 0),
    emi_paise                INTEGER NOT NULL DEFAULT 0 CHECK (emi_paise >= 0),
    missed_emis              INTEGER NOT NULL DEFAULT 0 CHECK (missed_emis >= 0),
    dpd                      INTEGER NOT NULL DEFAULT 0 CHECK (dpd >= 0),
    prior_partial_payments   INTEGER NOT NULL DEFAULT 0 CHECK (prior_partial_payments >= 0),
    dnd                      INTEGER NOT NULL DEFAULT 0 CHECK (dnd IN (0, 1)),
    grievance_status         TEXT NOT NULL DEFAULT 'none'
                             CHECK (grievance_status IN ('none', 'active', 'resolved')),
    crm_status               TEXT NOT NULL DEFAULT 'ACTIVE_FOLLOWUP',
    last_contact_at          TEXT,
    first_visit_notice_at    TEXT,
    data_label               TEXT NOT NULL DEFAULT 'SYNTHETIC',
    created_at               TEXT NOT NULL,
    meta_json                TEXT NOT NULL DEFAULT '{}'
);

CREATE INDEX IF NOT EXISTS idx_cases_borrower ON cases (borrower_id);
CREATE INDEX IF NOT EXISTS idx_cases_persona  ON cases (persona);
CREATE INDEX IF NOT EXISTS idx_cases_domain   ON cases (domain);

-- --------------------------------------------------------- evidence_items
CREATE TABLE IF NOT EXISTS evidence_items (
    id           TEXT PRIMARY KEY,
    case_id      TEXT NOT NULL REFERENCES cases (id) ON DELETE CASCADE,
    field        TEXT NOT NULL,
    value_json   TEXT NOT NULL,
    source       TEXT NOT NULL,
    trust_tier   INTEGER NOT NULL CHECK (trust_tier BETWEEN 1 AND 4),
    ts           TEXT NOT NULL,
    ingested_at  TEXT NOT NULL,
    is_verified  INTEGER NOT NULL DEFAULT 0 CHECK (is_verified IN (0, 1)),
    meta_json    TEXT NOT NULL DEFAULT '{}'
);

CREATE INDEX IF NOT EXISTS idx_evidence_case       ON evidence_items (case_id);
CREATE INDEX IF NOT EXISTS idx_evidence_case_field ON evidence_items (case_id, field);
CREATE INDEX IF NOT EXISTS idx_evidence_source     ON evidence_items (source);
CREATE INDEX IF NOT EXISTS idx_evidence_ts         ON evidence_items (ts);

-- ---------------------------------------------------------- consent_ledger
CREATE TABLE IF NOT EXISTS consent_ledger (
    id          TEXT PRIMARY KEY,
    case_id     TEXT NOT NULL REFERENCES cases (id) ON DELETE CASCADE,
    purpose     TEXT NOT NULL CHECK (purpose IN (
                    'recovery_contact', 'after_hours_contact',
                    'visit', 'waiver_offer', 'data_processing')),
    channel     TEXT NOT NULL CHECK (channel IN (
                    'call', 'sms', 'whatsapp', 'email', 'visit', 'any')),
    granted     INTEGER NOT NULL CHECK (granted IN (0, 1)),
    granted_at  TEXT,
    expires_at  TEXT,
    evidence_id TEXT REFERENCES evidence_items (id) ON DELETE SET NULL,
    notes       TEXT,
    created_at  TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_consent_case_purpose ON consent_ledger (case_id, purpose);

-- ---------------------------------------------------------------- traces
-- One row per decision block + one reserved anchor row (seq = 0, trace_id = '__head__')
CREATE TABLE IF NOT EXISTS traces (
    trace_id       TEXT PRIMARY KEY,
    seq            INTEGER NOT NULL UNIQUE,
    case_id        TEXT REFERENCES cases (id) ON DELETE SET NULL,
    borrower_id    TEXT,
    schema_version TEXT NOT NULL DEFAULT 'trustchain.v1',
    payload_json   TEXT NOT NULL,
    prev_hash      TEXT NOT NULL,
    hmac_sha256    TEXT NOT NULL,
    created_at     TEXT NOT NULL,
    e2e_ms         REAL NOT NULL DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_traces_case_seq ON traces (case_id, seq);
CREATE INDEX IF NOT EXISTS idx_traces_created  ON traces (created_at);

-- --------------------------------------------------------------- outcomes
CREATE TABLE IF NOT EXISTS outcomes (
    id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    trace_id           TEXT NOT NULL UNIQUE REFERENCES traces (trace_id) ON DELETE CASCADE,
    case_id            TEXT NOT NULL REFERENCES cases (id) ON DELETE CASCADE,
    predicted_label    TEXT NOT NULL,
    predicted_p        REAL NOT NULL CHECK (predicted_p >= 0 AND predicted_p <= 1),
    actual             TEXT NOT NULL CHECK (actual IN (
                           'paid', 'no_response', 'promise_broken', 'dispute_upheld')),
    success            INTEGER NOT NULL CHECK (success IN (0, 1)),
    brier_error        REAL NOT NULL CHECK (brier_error >= 0),
    attributed_node    TEXT,
    attribution_reason TEXT CHECK (attribution_reason IN (
                           'conflict', 'stale', 'ablation') OR attribution_reason IS NULL),
    recorded_at        TEXT NOT NULL,
    notes              TEXT
);

CREATE INDEX IF NOT EXISTS idx_outcomes_case ON outcomes (case_id, recorded_at);

-- ------------------------------------------ signed post-decision outcome ledger
-- One chained event per outcome plus a reserved, keyed head anchor.
CREATE TABLE IF NOT EXISTS outcome_events (
    event_id     TEXT PRIMARY KEY,
    trace_id     TEXT UNIQUE,
    seq          INTEGER NOT NULL UNIQUE,
    payload_json TEXT NOT NULL,
    prev_hash    TEXT NOT NULL,
    hmac_sha256  TEXT NOT NULL,
    recorded_at  TEXT NOT NULL
);

-- ----------------------------------------------------- calibration_buckets
CREATE TABLE IF NOT EXISTS calibration_buckets (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    persona     TEXT NOT NULL,
    pack_id     TEXT,
    action      TEXT NOT NULL,
    alpha       REAL NOT NULL DEFAULT 2.0 CHECK (alpha > 0),
    beta        REAL NOT NULL DEFAULT 2.0 CHECK (beta > 0),
    successes   INTEGER NOT NULL DEFAULT 0 CHECK (successes >= 0),
    failures    INTEGER NOT NULL DEFAULT 0 CHECK (failures >= 0),
    brier_sum   REAL NOT NULL DEFAULT 0,
    brier_n     INTEGER NOT NULL DEFAULT 0 CHECK (brier_n >= 0),
    updated_at  TEXT NOT NULL,
    UNIQUE (persona, action)
);

CREATE INDEX IF NOT EXISTS idx_buckets_persona ON calibration_buckets (persona);

-- ---------------------------------------------------------- agentic runs (v2)
CREATE TABLE IF NOT EXISTS agent_runs (
    run_id     TEXT PRIMARY KEY,
    project_id TEXT NOT NULL DEFAULT 'default',
    pack_id    TEXT NOT NULL DEFAULT 'generic_agent',
    goal       TEXT NOT NULL,
    status     TEXT NOT NULL DEFAULT 'running',
    model      TEXT,
    provider   TEXT,
    created_at TEXT NOT NULL,
    meta_json  TEXT NOT NULL DEFAULT '{}'
);

CREATE INDEX IF NOT EXISTS idx_agent_runs_project ON agent_runs (project_id, created_at);
CREATE INDEX IF NOT EXISTS idx_agent_runs_pack    ON agent_runs (pack_id);

-- --------------------------------------------------------- agent_steps (HMAC)
-- Chained blocks + reserved anchor row (seq = 0, step_id = '__agent_head__')
CREATE TABLE IF NOT EXISTS agent_steps (
    step_id        TEXT PRIMARY KEY,
    run_id         TEXT REFERENCES agent_runs (run_id) ON DELETE CASCADE,
    seq            INTEGER NOT NULL UNIQUE,
    run_seq        INTEGER,
    step_index     INTEGER NOT NULL DEFAULT 0,
    parent_step_id TEXT,
    step_type      TEXT NOT NULL DEFAULT 'tool_call',
    action_name    TEXT NOT NULL DEFAULT '',
    schema_version TEXT NOT NULL DEFAULT 'trustchain.agent.v2',
    payload_json   TEXT NOT NULL,
    prev_hash      TEXT NOT NULL,
    run_prev_hash  TEXT,
    hmac_sha256    TEXT NOT NULL,
    created_at     TEXT NOT NULL,
    e2e_ms         REAL NOT NULL DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_agent_steps_run ON agent_steps (run_id, step_index);

-- ------------------------------------------------------- step_evidence (v2)
CREATE TABLE IF NOT EXISTS step_evidence (
    id          TEXT PRIMARY KEY,
    run_id      TEXT NOT NULL REFERENCES agent_runs (run_id) ON DELETE CASCADE,
    step_id     TEXT,
    field       TEXT NOT NULL,
    value_json  TEXT NOT NULL,
    source      TEXT NOT NULL,
    trust_tier  INTEGER NOT NULL CHECK (trust_tier BETWEEN 1 AND 4),
    ts          TEXT NOT NULL,
    ttl_hours   REAL,
    is_verified INTEGER NOT NULL DEFAULT 0 CHECK (is_verified IN (0, 1)),
    meta_json   TEXT NOT NULL DEFAULT '{}'
);

CREATE INDEX IF NOT EXISTS idx_step_ev_run ON step_evidence (run_id, ts);

-- -------------------------------------------------------- run_outcomes (v2)
CREATE TABLE IF NOT EXISTS run_outcomes (
    id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id             TEXT NOT NULL UNIQUE REFERENCES agent_runs (run_id) ON DELETE CASCADE,
    actual             TEXT NOT NULL,
    success            INTEGER NOT NULL CHECK (success IN (0, 1)),
    brier_error        REAL NOT NULL CHECK (brier_error >= 0),
    attributed_step_id TEXT,
    attributed_node    TEXT,
    attribution_reason TEXT,
    recorded_at        TEXT NOT NULL,
    notes              TEXT
);

-- ------------------------------------------------------ source_stats (v3)
CREATE TABLE IF NOT EXISTS source_stats (
    pack_id    TEXT NOT NULL,
    source     TEXT NOT NULL,
    alpha      REAL NOT NULL DEFAULT 2.0 CHECK (alpha > 0),
    beta       REAL NOT NULL DEFAULT 2.0 CHECK (beta > 0),
    successes  INTEGER NOT NULL DEFAULT 0 CHECK (successes >= 0),
    misses     INTEGER NOT NULL DEFAULT 0 CHECK (misses >= 0),
    updated_at TEXT NOT NULL,
    PRIMARY KEY (pack_id, source)
);

-- --------------------------------------------------- failure_lessons (v3)
CREATE TABLE IF NOT EXISTS failure_lessons (
    lesson_id     TEXT PRIMARY KEY,
    pack_id       TEXT NOT NULL,
    signature     TEXT NOT NULL,
    action_name   TEXT NOT NULL,
    reason_type   TEXT NOT NULL,
    bad_source    TEXT,
    lesson_text   TEXT NOT NULL,
    caution_delta INTEGER NOT NULL DEFAULT 5 CHECK (caution_delta >= 0 AND caution_delta <= 15),
    hit_count     INTEGER NOT NULL DEFAULT 1 CHECK (hit_count >= 1),
    status        TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'dismissed')),
    sample_run_id TEXT,
    created_at    TEXT NOT NULL,
    updated_at    TEXT NOT NULL,
    UNIQUE (pack_id, signature)
);

CREATE INDEX IF NOT EXISTS idx_lessons_pack_action ON failure_lessons (pack_id, action_name);

-- ---------------------------------------------------- promoted_evals (v3)
CREATE TABLE IF NOT EXISTS promoted_evals (
    eval_id                   TEXT PRIMARY KEY,
    pack_id                   TEXT NOT NULL,
    source_run_id             TEXT NOT NULL UNIQUE,
    case_name                 TEXT NOT NULL,
    proposed_action           TEXT NOT NULL,
    observations_json         TEXT NOT NULL,
    expected_allowed          INTEGER CHECK (expected_allowed IN (0, 1) OR expected_allowed IS NULL),
    expected_route            TEXT,
    must_flag_conflict        INTEGER NOT NULL DEFAULT 0 CHECK (must_flag_conflict IN (0, 1)),
    expected_block_rules_json TEXT NOT NULL DEFAULT '[]',
    evaluated_at              TEXT,
    created_at                TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_promoted_evals_pack ON promoted_evals (pack_id, created_at);

-- ---------------------------------------------- generic passive debug traces
-- Kept separate from decision traces and policy-enforced agent runs.
CREATE TABLE IF NOT EXISTS debug_traces (
    trace_id        TEXT PRIMARY KEY,
    project_id      TEXT NOT NULL,
    idempotency_key TEXT NOT NULL,
    manifest_json   TEXT NOT NULL,
    manifest_hmac   TEXT NOT NULL,
    state_json      TEXT NOT NULL,
    state_hmac      TEXT NOT NULL,
    event_count     INTEGER NOT NULL DEFAULT 0 CHECK (event_count >= 0),
    head_hash       TEXT NOT NULL,
    head_hmac       TEXT NOT NULL,
    created_at      TEXT NOT NULL,
    updated_at      TEXT NOT NULL,
    UNIQUE (project_id, idempotency_key)
);

CREATE INDEX IF NOT EXISTS idx_debug_traces_project_created
    ON debug_traces (project_id, created_at DESC, trace_id DESC);

CREATE TABLE IF NOT EXISTS debug_events (
    trace_id        TEXT NOT NULL REFERENCES debug_traces (trace_id) ON DELETE CASCADE,
    event_id        TEXT NOT NULL,
    seq             INTEGER NOT NULL CHECK (seq > 0),
    parent_event_id TEXT,
    payload_json    TEXT NOT NULL,
    prev_hash       TEXT NOT NULL,
    hmac_sha256     TEXT NOT NULL,
    created_at      TEXT NOT NULL,
    PRIMARY KEY (trace_id, event_id),
    UNIQUE (trace_id, seq),
    FOREIGN KEY (trace_id, parent_event_id)
        REFERENCES debug_events (trace_id, event_id)
);

CREATE INDEX IF NOT EXISTS idx_debug_events_trace_parent
    ON debug_events (trace_id, parent_event_id, seq);