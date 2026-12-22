CREATE TABLE users (
    id    INTEGER PRIMARY KEY,
    name  TEXT NOT NULL,
    role  TEXT NOT NULL CHECK (role IN ('coordinator', 'operations_director'))
);

CREATE TABLE sessions (
    token_hash TEXT PRIMARY KEY,
    user_id    INTEGER NOT NULL REFERENCES users (id),
    expires_at TEXT NOT NULL
);

CREATE TABLE jobs (
    id           INTEGER PRIMARY KEY,
    description  TEXT NOT NULL,
    cost_pence   INTEGER NOT NULL CHECK (cost_pence >= 0),
    is_emergency INTEGER NOT NULL CHECK (is_emergency IN (0, 1)),
    status       TEXT NOT NULL
);
