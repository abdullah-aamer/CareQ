PRAGMA journal_mode = WAL;
CREATE TABLE IF NOT EXISTS accounts (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    login TEXT NOT NULL UNIQUE,
    role TEXT NOT NULL CHECK(role IN ('patient','receptionist','doctor')),
    password_hash TEXT NOT NULL,
    created TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS visits (
    id INTEGER PRIMARY KEY,
    ref TEXT NOT NULL UNIQUE,
    owner INTEGER REFERENCES accounts(id),
    created_by INTEGER NOT NULL REFERENCES accounts(id),
    name TEXT NOT NULL,
    mobile TEXT NOT NULL,
    day TEXT NOT NULL,
    slot INTEGER,
    status TEXT NOT NULL CHECK(status IN
      ('Booked','Waiting','Serving','Skipped','Completed','Cancelled','Expired')),
    token INTEGER,
    position INTEGER,
    created TEXT NOT NULL,
    changed TEXT NOT NULL,
    UNIQUE(day,token)
);
CREATE UNIQUE INDEX IF NOT EXISTS one_active ON visits(mobile,day)
    WHERE status IN ('Booked','Waiting','Serving','Skipped');
CREATE UNIQUE INDEX IF NOT EXISTS one_serving ON visits(day) WHERE status='Serving';
CREATE INDEX IF NOT EXISTS daily_order ON visits(day,status,position);
CREATE TABLE IF NOT EXISTS service (
    day TEXT PRIMARY KEY,
    paused INTEGER NOT NULL DEFAULT 0 CHECK(paused IN (0,1)),
    delay INTEGER NOT NULL DEFAULT 0 CHECK(delay BETWEEN 0 AND 120)
);
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY,
    actor INTEGER REFERENCES accounts(id),
    visit INTEGER REFERENCES visits(id),
    action TEXT NOT NULL,
    stamp TEXT NOT NULL
);
