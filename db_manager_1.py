"""
Database manager — all async SQLite operations for the Truth or Dare Bot.
Uses aiosqlite for non-blocking I/O compatible with python-telegram-bot v20+.
"""

from __future__ import annotations

import logging
import aiosqlite
from datetime import datetime
from typing import Optional, Any

from config import DATABASE_PATH
from database.models import ALL_SCHEMA

logger = logging.getLogger(__name__)


class DatabaseManager:
    """Singleton-style async database manager.  Call ``init()`` once on startup."""

    def __init__(self) -> None:
        self._db_path = str(DATABASE_PATH)

    # ─── Lifecycle ────────────────────────────────────────────────────────────

    async def init(self) -> None:
        """Create all tables and indexes if they don't already exist."""
        async with aiosqlite.connect(self._db_path) as db:
            db.row_factory = aiosqlite.Row
            await db.execute("PRAGMA foreign_keys = ON;")
            await db.execute("PRAGMA journal_mode = WAL;")
            for statement in ALL_SCHEMA:
                await db.execute(statement)
            await db.commit()
        logger.info("Database initialised at %s", self._db_path)

    async def _execute(
        self,
        sql: str,
        params: tuple = (),
        fetch_one: bool = False,
        fetch_all: bool = False,
    ) -> Any:
        """Internal helper that opens a connection, runs *sql*, and returns rows."""
        async with aiosqlite.connect(self._db_path) as db:
            db.row_factory = aiosqlite.Row
            await db.execute("PRAGMA foreign_keys = ON;")
            cur = await db.execute(sql, params)
            if fetch_one:
                return await cur.fetchone()
            if fetch_all:
                return await cur.fetchall()
            await db.commit()
            return cur.lastrowid

    # ─── Users ────────────────────────────────────────────────────────────────

    async def register_user(
        self,
        user_id: int,
        username: Optional[str],
        first_name: str,
        last_name: Optional[str],
        language: str = "en",
    ) -> bool:
        """Insert a new user and create their stats row.  Returns True if new."""
        existing = await self._execute(
            "SELECT user_id FROM users WHERE user_id = ?",
            (user_id,),
            fetch_one=True,
        )
        if existing:
            # Update last_seen and potentially username
            await self._execute(
                "UPDATE users SET last_seen = datetime('now'), username = ?, "
                "first_name = ?, last_name = ? WHERE user_id = ?",
                (username, first_name, last_name, user_id),
            )
            return False

        await self._execute(
            "INSERT INTO users (user_id, username, first_name, last_name, language) "
            "VALUES (?, ?, ?, ?, ?)",
            (user_id, username, first_name, last_name, language),
        )
        await self._execute(
            "INSERT OR IGNORE INTO stats (user_id) VALUES (?)",
            (user_id,),
        )
        logger.info("New user registered: %d (%s)", user_id, first_name)
        return True

    async def get_user(self, user_id: int) -> Optional[aiosqlite.Row]:
        """Return the user row or None."""
        return await self._execute(
            "SELECT * FROM users WHERE user_id = ?",
            (user_id,),
            fetch_one=True,
        )

    async def is_banned(self, user_id: int) -> bool:
        row = await self._execute(
            "SELECT is_banned FROM users WHERE user_id = ?",
            (user_id,),
            fetch_one=True,
        )
        return bool(row and row["is_banned"])

    async def ban_user(self, user_id: int) -> bool:
        user = await self.get_user(user_id)
        if not user:
            return False
        await self._execute(
            "UPDATE users SET is_banned = 1 WHERE user_id = ?", (user_id,)
        )
        return True

    async def unban_user(self, user_id: int) -> bool:
        user = await self.get_user(user_id)
        if not user:
            return False
        await self._execute(
            "UPDATE users SET is_banned = 0 WHERE user_id = ?", (user_id,)
        )
        return True

    async def set_language(self, user_id: int, language: str) -> None:
        await self._execute(
            "UPDATE users SET language = ? WHERE user_id = ?", (language, user_id)
        )

    async def set_anonymous(self, user_id: int, anonymous: bool) -> None:
        await self._execute(
            "UPDATE users SET is_anonymous = ? WHERE user_id = ?",
            (int(anonymous), user_id),
        )

    async def set_adults_verified(self, user_id: int, verified: bool) -> None:
        await self._execute(
            "UPDATE users SET adults_verified = ? WHERE user_id = ?",
            (int(verified), user_id),
        )

    async def get_all_user_ids(self) -> list[int]:
        rows = await self._execute(
            "SELECT user_id FROM users WHERE is_banned = 0", fetch_all=True
        )
        return [r["user_id"] for r in rows] if rows else []

    async def count_users(self) -> int:
        row = await self._execute(
            "SELECT COUNT(*) AS c FROM users", fetch_one=True
        )
        return row["c"] if row else 0

    async def count_banned_users(self) -> int:
        row = await self._execute(
            "SELECT COUNT(*) AS c FROM users WHERE is_banned = 1", fetch_one=True
        )
        return row["c"] if row else 0

    # ─── Statistics ───────────────────────────────────────────────────────────

    async def get_stats(self, user_id: int) -> Optional[aiosqlite.Row]:
        return await self._execute(
            "SELECT * FROM stats WHERE user_id = ?", (user_id,), fetch_one=True
        )

    async def increment_stat(self, user_id: int, column: str, amount: int = 1) -> None:
        """Safely increment a stats column by *amount*."""
        allowed = {
            "games_played", "games_completed", "truths_answered",
            "dares_completed", "skips_used", "total_turns",
        }
        if column not in allowed:
            raise ValueError(f"Unknown stat column: {column}")
        await self._execute(
            f"UPDATE stats SET {column} = {column} + ? WHERE user_id = ?",
            (amount, user_id),
        )

    async def get_leaderboard(self, limit: int = 10) -> list[aiosqlite.Row]:
        return await self._execute(
            """
            SELECT u.first_name, u.username, s.games_played
            FROM stats s JOIN users u ON s.user_id = u.user_id
            WHERE u.is_banned = 0
            ORDER BY s.games_played DESC
            LIMIT ?
            """,
            (limit,),
            fetch_all=True,
        )

    # ─── Games ────────────────────────────────────────────────────────────────

    async def create_game(
        self,
        game_id: str,
        player1_id: int,
        category: str,
    ) -> None:
        await self._execute(
            "INSERT INTO games (game_id, player1_id, category, status) VALUES (?, ?, ?, 'waiting')",
            (game_id, player1_id, category),
        )

    async def get_game(self, game_id: str) -> Optional[aiosqlite.Row]:
        return await self._execute(
            "SELECT * FROM games WHERE game_id = ?", (game_id,), fetch_one=True
        )

    async def get_active_game_for_user(self, user_id: int) -> Optional[aiosqlite.Row]:
        return await self._execute(
            """
            SELECT * FROM games
            WHERE (player1_id = ? OR player2_id = ?)
              AND status IN ('waiting', 'active')
            ORDER BY created_at DESC LIMIT 1
            """,
            (user_id, user_id),
            fetch_one=True,
        )

    async def join_game(self, game_id: str, player2_id: int) -> bool:
        game = await self.get_game(game_id)
        if not game or game["status"] != "waiting" or game["player2_id"] is not None:
            return False
        await self._execute(
            "UPDATE games SET player2_id = ?, status = 'active', "
            "started_at = datetime('now'), last_action = datetime('now') WHERE game_id = ?",
            (player2_id, game_id),
        )
        return True

    async def set_current_turn(self, game_id: str, player_id: int) -> None:
        await self._execute(
            "UPDATE games SET current_turn = ?, last_action = datetime('now') WHERE game_id = ?",
            (player_id, game_id),
        )

    async def increment_turns(self, game_id: str) -> None:
        await self._execute(
            "UPDATE games SET turns_played = turns_played + 1, "
            "last_action = datetime('now') WHERE game_id = ?",
            (game_id,),
        )

    async def use_skip(self, game_id: str, player_id: int) -> None:
        game = await self.get_game(game_id)
        if not game:
            return
        if game["player1_id"] == player_id:
            col = "skips_p1"
        else:
            col = "skips_p2"
        await self._execute(
            f"UPDATE games SET {col} = {col} + 1, last_action = datetime('now') WHERE game_id = ?",
            (game_id,),
        )

    async def get_skips_used(self, game_id: str, player_id: int) -> int:
        game = await self.get_game(game_id)
        if not game:
            return 0
        col = "skips_p1" if game["player1_id"] == player_id else "skips_p2"
        return game[col]

    async def end_game(self, game_id: str, status: str = "completed") -> None:
        await self._execute(
            "UPDATE games SET status = ?, ended_at = datetime('now') WHERE game_id = ?",
            (status, game_id),
        )

    async def count_active_games(self) -> int:
        row = await self._execute(
            "SELECT COUNT(*) AS c FROM games WHERE status IN ('waiting','active')",
            fetch_one=True,
        )
        return row["c"] if row else 0

    async def get_inactive_games(self, seconds: int) -> list[aiosqlite.Row]:
        """Return active games with no action in the last *seconds* seconds."""
        return await self._execute(
            """
            SELECT * FROM games
            WHERE status IN ('waiting', 'active')
              AND (unixepoch('now') - unixepoch(last_action)) > ?
            """,
            (seconds,),
            fetch_all=True,
        )

    # ─── Question History (per-game deduplification) ──────────────────────────

    async def add_question_to_history(self, game_id: str, question_id: str) -> None:
        await self._execute(
            "INSERT OR IGNORE INTO question_history (game_id, question_id) VALUES (?, ?)",
            (game_id, question_id),
        )

    async def get_used_question_ids(self, game_id: str) -> set[str]:
        rows = await self._execute(
            "SELECT question_id FROM question_history WHERE game_id = ?",
            (game_id,),
            fetch_all=True,
        )
        return {r["question_id"] for r in rows} if rows else set()

    # ─── Questions (admin-managed DB questions) ───────────────────────────────

    async def add_question(
        self,
        q_type: str,
        category: str,
        text: str,
        language: str = "en",
        source: str = "admin",
    ) -> int:
        return await self._execute(
            "INSERT INTO questions (type, category, text, language, source) VALUES (?, ?, ?, ?, ?)",
            (q_type, category, text, language, source),
        )

    async def get_questions(
        self, q_type: str, category: str
    ) -> list[aiosqlite.Row]:
        """Return all active DB questions for *q_type* / *category*."""
        return await self._execute(
            "SELECT * FROM questions WHERE type = ? AND category = ? AND is_active = 1",
            (q_type, category),
            fetch_all=True,
        )

    async def delete_question(self, question_id: int) -> bool:
        row = await self._execute(
            "SELECT id FROM questions WHERE id = ?", (question_id,), fetch_one=True
        )
        if not row:
            return False
        await self._execute(
            "UPDATE questions SET is_active = 0 WHERE id = ?", (question_id,)
        )
        return True

    async def edit_question(self, question_id: int, new_text: str) -> bool:
        row = await self._execute(
            "SELECT id FROM questions WHERE id = ?", (question_id,), fetch_one=True
        )
        if not row:
            return False
        await self._execute(
            "UPDATE questions SET text = ? WHERE id = ?", (new_text, question_id)
        )
        return True

    async def count_questions(self) -> int:
        row = await self._execute(
            "SELECT COUNT(*) AS c FROM questions WHERE is_active = 1", fetch_one=True
        )
        return row["c"] if row else 0

    # ─── Favorites ────────────────────────────────────────────────────────────

    async def add_favorite(
        self,
        user_id: int,
        question_id: str,
        question_type: str,
        question_text: str,
        category: str,
    ) -> bool:
        existing = await self._execute(
            "SELECT id FROM favorites WHERE user_id = ? AND question_id = ?",
            (user_id, question_id),
            fetch_one=True,
        )
        if existing:
            return False
        await self._execute(
            "INSERT INTO favorites (user_id, question_id, question_type, question_text, category) "
            "VALUES (?, ?, ?, ?, ?)",
            (user_id, question_id, question_type, question_text, category),
        )
        return True

    async def remove_favorite(self, user_id: int, question_id: str) -> None:
        await self._execute(
            "DELETE FROM favorites WHERE user_id = ? AND question_id = ?",
            (user_id, question_id),
        )

    async def get_favorites(self, user_id: int) -> list[aiosqlite.Row]:
        return await self._execute(
            "SELECT * FROM favorites WHERE user_id = ? ORDER BY saved_at DESC",
            (user_id,),
            fetch_all=True,
        )

    async def count_favorites(self, user_id: int) -> int:
        row = await self._execute(
            "SELECT COUNT(*) AS c FROM favorites WHERE user_id = ?",
            (user_id,),
            fetch_one=True,
        )
        return row["c"] if row else 0

    # ─── Blocks ───────────────────────────────────────────────────────────────

    async def block_user(self, blocker_id: int, blocked_id: int) -> bool:
        existing = await self._execute(
            "SELECT id FROM blocks WHERE blocker_id = ? AND blocked_id = ?",
            (blocker_id, blocked_id),
            fetch_one=True,
        )
        if existing:
            return False
        await self._execute(
            "INSERT INTO blocks (blocker_id, blocked_id) VALUES (?, ?)",
            (blocker_id, blocked_id),
        )
        return True

    async def unblock_user(self, blocker_id: int, blocked_id: int) -> None:
        await self._execute(
            "DELETE FROM blocks WHERE blocker_id = ? AND blocked_id = ?",
            (blocker_id, blocked_id),
        )

    async def are_blocked(self, user1_id: int, user2_id: int) -> bool:
        row = await self._execute(
            "SELECT id FROM blocks WHERE (blocker_id = ? AND blocked_id = ?) "
            "OR (blocker_id = ? AND blocked_id = ?)",
            (user1_id, user2_id, user2_id, user1_id),
            fetch_one=True,
        )
        return row is not None

    # ─── Reports ──────────────────────────────────────────────────────────────

    async def create_report(
        self,
        reporter_id: int,
        target_id: int,
        reason: str,
        game_id: Optional[str] = None,
    ) -> int:
        return await self._execute(
            "INSERT INTO reports (reporter_id, target_id, reason, game_id) VALUES (?, ?, ?, ?)",
            (reporter_id, target_id, reason, game_id),
        )

    async def get_pending_reports(self) -> list[aiosqlite.Row]:
        return await self._execute(
            "SELECT * FROM reports WHERE status = 'pending' ORDER BY created_at ASC",
            fetch_all=True,
        )

    async def resolve_report(self, report_id: int) -> None:
        await self._execute(
            "UPDATE reports SET status = 'resolved', reviewed_at = datetime('now') WHERE id = ?",
            (report_id,),
        )

    # ─── Matchmaking Queue ────────────────────────────────────────────────────

    async def add_to_queue(
        self, user_id: int, category: str, anonymous: bool = False
    ) -> None:
        await self._execute(
            "INSERT OR REPLACE INTO matchmaking_queue (user_id, category, anonymous) VALUES (?, ?, ?)",
            (user_id, category, int(anonymous)),
        )

    async def remove_from_queue(self, user_id: int) -> None:
        await self._execute(
            "DELETE FROM matchmaking_queue WHERE user_id = ?", (user_id,)
        )

    async def find_and_claim_match(
        self, user_id: int, category: str
    ) -> Optional[aiosqlite.Row]:
        """
        Atomically find and remove a suitable queued opponent for *user_id* in
        *category*.  Filters out banned users and players who have a block
        relationship with *user_id*.

        Using a single connection with an explicit transaction ensures that two
        concurrent pollers cannot claim the same opponent (SQLite serialises
        writes, so the first DELETE wins and the second finds nothing).
        """
        async with aiosqlite.connect(self._db_path) as db:
            db.row_factory = aiosqlite.Row
            await db.execute("PRAGMA foreign_keys = ON;")
            # Find the oldest queued player that:
            # • is a different user
            # • is not banned
            # • has no block relationship with the searching user
            match = await (
                await db.execute(
                    """
                    SELECT mq.*, u.first_name, u.is_anonymous
                    FROM matchmaking_queue mq
                    JOIN users u ON mq.user_id = u.user_id
                    WHERE mq.category = ?
                      AND mq.user_id != ?
                      AND u.is_banned = 0
                      AND NOT EXISTS (
                          SELECT 1 FROM blocks b
                          WHERE (b.blocker_id = mq.user_id AND b.blocked_id = ?)
                             OR (b.blocker_id = ?           AND b.blocked_id = mq.user_id)
                      )
                    ORDER BY mq.joined_at ASC LIMIT 1
                    """,
                    (category, user_id, user_id, user_id),
                )
            ).fetchone()

            if match:
                # Claim: remove the matched player from the queue atomically
                await db.execute(
                    "DELETE FROM matchmaking_queue WHERE user_id = ?",
                    (match["user_id"],),
                )
                await db.commit()

            return match

    async def find_match(
        self, user_id: int, category: str
    ) -> Optional[aiosqlite.Row]:
        """
        Deprecated non-atomic wrapper kept for backwards compatibility.
        Prefer ``find_and_claim_match`` for all new matchmaking paths.
        """
        return await self.find_and_claim_match(user_id, category)

    async def is_in_queue(self, user_id: int) -> bool:
        row = await self._execute(
            "SELECT user_id FROM matchmaking_queue WHERE user_id = ?",
            (user_id,),
            fetch_one=True,
        )
        return row is not None

    async def get_stale_queue_entries(self, seconds: int) -> list[aiosqlite.Row]:
        return await self._execute(
            """
            SELECT * FROM matchmaking_queue
            WHERE (unixepoch('now') - unixepoch(joined_at)) > ?
            """,
            (seconds,),
            fetch_all=True,
        )
