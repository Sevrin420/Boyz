// SQLite, opened once and shared.
//
// There is no schema file: every table this game needs is created by
// initBoyzSchema() in routes/boyz.js, which runs at startup and is idempotent.
// Keeping the schema next to the code that owns it means a fresh checkout comes
// up with an empty database and no migration step.
//
// WAL is on because the points ledger is written on a hot path (every mission,
// every carjack) while the leaderboard reads concurrently; the default rollback
// journal serialises those and shows up as stutter under any real load.

import Database from 'better-sqlite3';
import fs from 'node:fs';
import path from 'node:path';

const dbPath = process.env.DATABASE_PATH || './data/boyz.db';
fs.mkdirSync(path.dirname(dbPath), { recursive: true });

const db = new Database(dbPath);
db.pragma('journal_mode = WAL');
db.pragma('foreign_keys = ON');

export default db;
