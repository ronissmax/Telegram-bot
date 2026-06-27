"""
SQL schema definitions for the Truth or Dare Bot database.
All tables are created here and referenced throughout the project.
"""

# ─────────────────────────────────────────────────────────────────────────────
# Table creation statements (SQLite dialect)
# ─────────────────────────────────────────────────────────────────────────────

CREATE_USERS_TABLE = """
CREATE TABLE IF NOT EXISTS users (
    user_id         INTEGER PRIMARY KEY,
    username        TEXT,
    first_name      TEXT    NOT NULL,
    last_name       TEXT,
    language        TEXT    NOT NULL DEFAULT 'en',
    is_banned       INTEGER NOT NULL DEFAULT 0,
    is_anonymous    INTEGER NOT NULL DEFAULT 0,
    adults_verified INTEGER NOT NULL DEFAULT 0,
    created_at      TEXT    NOT NULL DEFAULT (datetime('now')),
    last_seen       TEXT    NOT NULL DEFAULT (datetime('now'))
);
"""

CREATE_STATS_TABLE = """
CREATE TABLE IF NOT EXISTS stats (
    user_id          INTEGER PRIMARY KEY REFERENCES users(user_id) ON DELETE CASCADE,
    games_played     INTEGER NOT NULL DEFAULT 0,
    games_completed  INTEGER NOT NULL DEFAULT 0,
    truths_answered  INTEGER NOT NULL DEFAULT 0,
    dares_completed  INTEGER NOT NULL DEFAULT 0,
    skips_used       INTEGER NOT NULL DEFAULT 0,
    total_turns      INTEGER NOT NULL DEFAULT 0
);
"""

CREATE_GAMES_TABLE = """
CREATE TABLE IF NOT EXISTS games (
    game_id      TEXT    PRIMARY KEY,
    player1_id   INTEGER NOT NULL REFERENCES users(user_id),
    player2_id   INTEGER REFERENCES users(user_id),
    category     TEXT    NOT NULL,
    status       TEXT    NOT NULL DEFAULT 'waiting',
    current_turn INTEGER REFERENCES users(user_id),
    turns_played INTEGER NOT NULL DEFAULT 0,
    skips_p1     INTEGER NOT NULL DEFAULT 0,
    skips_p2     INTEGER NOT NULL DEFAULT 0,
    started_at   TEXT,
    ended_at     TEXT,
    created_at   TEXT    NOT NULL DEFAULT (datetime('now')),
    last_action  TEXT    NOT NULL DEFAULT (datetime('now'))
);
"""

CREATE_QUESTION_HISTORY_TABLE = """
CREATE TABLE IF NOT EXISTS question_history (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    game_id     TEXT    NOT NULL REFERENCES games(game_id) ON DELETE CASCADE,
    question_id TEXT    NOT NULL,
    asked_at    TEXT    NOT NULL DEFAULT (datetime('now'))
);
"""

CREATE_QUESTIONS_TABLE = """
CREATE TABLE IF NOT EXISTS questions (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    type        TEXT    NOT NULL CHECK(type IN ('truth', 'dare')),
    category    TEXT    NOT NULL,
    text        TEXT    NOT NULL,
    language    TEXT    NOT NULL DEFAULT 'en',
    is_active   INTEGER NOT NULL DEFAULT 1,
    source      TEXT    NOT NULL DEFAULT 'admin',
    created_at  TEXT    NOT NULL DEFAULT (datetime('now'))
);
"""

CREATE_FAVORITES_TABLE = """
CREATE TABLE IF NOT EXISTS favorites (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    question_id TEXT    NOT NULL,
    question_type TEXT  NOT NULL CHECK(question_type IN ('truth', 'dare')),
    question_text TEXT  NOT NULL,
    category    TEXT    NOT NULL,
    saved_at    TEXT    NOT NULL DEFAULT (datetime('now')),
    UNIQUE(user_id, question_id)
);
"""

CREATE_BLOCKS_TABLE = """
CREATE TABLE IF NOT EXISTS blocks (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    blocker_id  INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    blocked_id  INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    created_at  TEXT    NOT NULL DEFAULT (datetime('now')),
    UNIQUE(blocker_id, blocked_id)
);
"""

CREATE_REPORTS_TABLE = """
CREATE TABLE IF NOT EXISTS reports (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    reporter_id  INTEGER NOT NULL REFERENCES users(user_id),
    target_id    INTEGER NOT NULL REFERENCES users(user_id),
    game_id      TEXT,
    reason       TEXT    NOT NULL,
    status       TEXT    NOT NULL DEFAULT 'pending',
    reviewed_at  TEXT,
    created_at   TEXT    NOT NULL DEFAULT (datetime('now'))
);
"""

CREATE_MATCHMAKING_TABLE = """
CREATE TABLE IF NOT EXISTS matchmaking_queue (
    user_id     INTEGER PRIMARY KEY REFERENCES users(user_id) ON DELETE CASCADE,
    category    TEXT    NOT NULL,
    anonymous   INTEGER NOT NULL DEFAULT 0,
    joined_at   TEXT    NOT NULL DEFAULT (datetime('now'))
);
"""

# ─────────────────────────────────────────────────────────────────────────────
# Indexes for query performance
# ─────────────────────────────────────────────────────────────────────────────

CREATE_INDEXES = [
    "CREATE INDEX IF NOT EXISTS idx_games_player1 ON games(player1_id);",
    "CREATE INDEX IF NOT EXISTS idx_games_player2 ON games(player2_id);",
    "CREATE INDEX IF NOT EXISTS idx_games_status   ON games(status);",
    "CREATE INDEX IF NOT EXISTS idx_question_history_game ON question_history(game_id);",
    "CREATE INDEX IF NOT EXISTS idx_questions_category ON questions(category, type);",
    "CREATE INDEX IF NOT EXISTS idx_favorites_user ON favorites(user_id);",
    "CREATE INDEX IF NOT EXISTS idx_blocks_blocker ON blocks(blocker_id);",
    "CREATE INDEX IF NOT EXISTS idx_reports_status ON reports(status);",
]

# Ordered list of all schema statements to execute on first run
ALL_SCHEMA = [
    CREATE_USERS_TABLE,
    CREATE_STATS_TABLE,
    CREATE_GAMES_TABLE,
    CREATE_QUESTION_HISTORY_TABLE,
    CREATE_QUESTIONS_TABLE,
    CREATE_FAVORITES_TABLE,
    CREATE_BLOCKS_TABLE,
    CREATE_REPORTS_TABLE,
    CREATE_MATCHMAKING_TABLE,
    *CREATE_INDEXES,
]
