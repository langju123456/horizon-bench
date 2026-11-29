-- T14 runtime schema (Postgres 16). Applied by db.migrate(); owner = the admin role, workers connect as hb_app.
-- Platform tables (tasks, steps, outbox, ...) have no RLS: workers serve every tenant. Business tables do: a
-- worker sets app.tenant per transaction and a query that forgets its tenant filter still sees only that tenant.

CREATE SEQUENCE fencing_seq;

CREATE TABLE tasks (
    task_id          text PRIMARY KEY,
    tenant_id        text NOT NULL,
    scenario         text NOT NULL,                  -- rental | reactor
    spec             jsonb NOT NULL,                 -- the RunSpec, fixed at creation
    harness_version  text NOT NULL,                  -- pinned at creation: a run never changes version midway
    idempotency_key  text,                           -- the client's key from POST /v1/tasks, unique per tenant
    request_hash     text,                           -- fingerprint of that request: the same key with another body is refused
    status           text NOT NULL DEFAULT 'queued' CHECK (status IN
                     ('queued', 'running', 'waiting_approval', 'waiting_retry', 'done', 'failed', 'cancelled')),
    priority         int NOT NULL DEFAULT 0,
    next_run_at      timestamptz NOT NULL DEFAULT now(),
    lease_owner      text,
    lease_expires_at timestamptz,
    fencing_token    bigint NOT NULL DEFAULT 0,      -- raised on every claim; a write with an older one is refused
    claims           int NOT NULL DEFAULT 0,
    takeovers        int NOT NULL DEFAULT 0,         -- claims of a task whose lease had expired (holder died)
    failures         int NOT NULL DEFAULT 0,         -- unexpected errors; too many = dead letter
    retries          int NOT NULL DEFAULT 0,         -- model unavailable; drives the backoff
    current_step     int NOT NULL DEFAULT 0,
    cancel_requested boolean NOT NULL DEFAULT false,
    verdict          jsonb,
    error            text,
    created_at       timestamptz NOT NULL DEFAULT clock_timestamp(),
    started_at       timestamptz,
    finished_at      timestamptz,
    UNIQUE (tenant_id, idempotency_key)
);
CREATE INDEX tasks_claimable ON tasks (status, next_run_at);

CREATE TABLE task_steps (                            -- append-only: one row per executed step
    task_id   text NOT NULL REFERENCES tasks,
    step      int NOT NULL,
    record    jsonb NOT NULL,
    worker    text NOT NULL,
    fencing_token bigint NOT NULL,
    saved_at  timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (task_id, step)
);

CREATE TABLE task_events (                           -- append-only: what the model saw, to rebuild its requests
    task_id text NOT NULL, step int NOT NULL, idx int NOT NULL, event jsonb NOT NULL,
    PRIMARY KEY (task_id, step, idx)
);

CREATE TABLE task_snapshots (                        -- latest state to resume from, zlib-compressed JSON
    task_id   text PRIMARY KEY REFERENCES tasks,
    step      int NOT NULL,
    state     bytea NOT NULL,
    raw_bytes int NOT NULL
);

CREATE TABLE approvals (
    approval_id  bigserial PRIMARY KEY,
    task_id      text NOT NULL REFERENCES tasks,
    step         int NOT NULL,
    action       jsonb NOT NULL,
    status       text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'approved', 'rejected')),
    version      int NOT NULL DEFAULT 1,             -- optimistic concurrency: a decision names the version it saw
    decided_by   text,
    requested_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    decided_at   timestamptz,
    UNIQUE (task_id, step)
);

CREATE TABLE outbox (                                -- side effects, written in the step's transaction
    id              bigserial PRIMARY KEY,
    task_id         text NOT NULL REFERENCES tasks,
    step            int NOT NULL,
    tool            text NOT NULL,
    payload         jsonb NOT NULL,
    idempotency_key text NOT NULL UNIQUE,            -- task:step:tool, the same on every retry of that step
    status          text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'sent')),
    attempts        int NOT NULL DEFAULT 0,
    next_attempt_at timestamptz NOT NULL DEFAULT now(),
    created_at      timestamptz NOT NULL DEFAULT clock_timestamp(),
    sent_at         timestamptz
);
CREATE INDEX outbox_pending ON outbox (status, next_attempt_at);

CREATE TABLE stale_writes (                          -- refused writes of a worker whose lease had moved on
    id bigserial PRIMARY KEY, task_id text NOT NULL, worker text NOT NULL, token bigint NOT NULL,
    current_token bigint NOT NULL, step int NOT NULL, at timestamptz NOT NULL DEFAULT clock_timestamp()
);

CREATE TABLE quotas (
    tenant_id text PRIMARY KEY, max_running int NOT NULL DEFAULT 1000, usd_per_day numeric NOT NULL DEFAULT 100
);

CREATE TABLE audit_log (                             -- append-only: the app role may insert, never update or delete
    id bigserial PRIMARY KEY, at timestamptz NOT NULL DEFAULT clock_timestamp(), actor text NOT NULL,
    task_id text, action text NOT NULL, detail jsonb
);

-- business tables of the rental scenario, isolated per tenant by row-level security
CREATE TABLE rooms (tenant_id text NOT NULL, room_id text NOT NULL, data jsonb NOT NULL, PRIMARY KEY (tenant_id, room_id));
CREATE TABLE bills (tenant_id text NOT NULL, bill_id text NOT NULL, data jsonb NOT NULL, PRIMARY KEY (tenant_id, bill_id));
ALTER TABLE rooms ENABLE ROW LEVEL SECURITY;
ALTER TABLE rooms FORCE ROW LEVEL SECURITY;
ALTER TABLE bills ENABLE ROW LEVEL SECURITY;
ALTER TABLE bills FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_rooms ON rooms USING (tenant_id = current_setting('app.tenant', true));
CREATE POLICY tenant_bills ON bills USING (tenant_id = current_setting('app.tenant', true));
