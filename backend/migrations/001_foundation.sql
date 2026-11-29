CREATE TABLE users (
    id INTEGER PRIMARY KEY,
    email TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('owner','friend')),
    password_hash TEXT NOT NULL,
    active INTEGER NOT NULL DEFAULT 1 CHECK (active IN (0,1))
);
CREATE UNIQUE INDEX single_owner ON users(role) WHERE role = 'owner';
CREATE TABLE sessions (
    token_hash TEXT PRIMARY KEY NOT NULL,
    user_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
    visitor_name TEXT,
    expires INTEGER NOT NULL,
    CHECK ((user_id IS NULL) != (visitor_name IS NULL))
);
CREATE INDEX session_expiry ON sessions(expires);
CREATE TABLE rate_limits (
    action TEXT NOT NULL,
    client TEXT NOT NULL,
    attempts INTEGER NOT NULL,
    expires INTEGER NOT NULL,
    PRIMARY KEY(action, client)
);
CREATE TABLE categories (
    key TEXT PRIMARY KEY NOT NULL,
    capacity INTEGER NOT NULL,
    title TEXT NOT NULL,
    CHECK ((key = 'friends' AND capacity = 10) OR
           (key IN ('interactions','everything') AND capacity = 5))
);
CREATE TABLE site_content (
    key TEXT PRIMARY KEY NOT NULL,
    value TEXT NOT NULL
);
