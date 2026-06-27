"""
Background cleanup tasks for the Truth or Dare Bot.
Runs periodically via APScheduler to remove inactive games and stale queue entries.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from database.db_manager import DatabaseManager
    from game.game_manager import GameManager

from config import GAME_INACTIVITY_TIMEOUT, MATCHMAKING_TIMEOUT

logger = logging.getLogger(__name__)


async def cleanup_inactive_games(
    db: "DatabaseManager",
    game_manager: "GameManager",
) -> None:
    """
    Find all games with no recent action and mark them as ended.
    Notifies players if their chat_id is tracked in the GameManager.
    """
    stale_games = await db.get_inactive_games(GAME_INACTIVITY_TIMEOUT)
    if not stale_games:
        return

    logger.info("Cleaning up %d inactive game(s)...", len(stale_games))
    for game_row in stale_games:
        game_id = game_row["game_id"]
        await db.end_game(game_id, status="abandoned")
        # Remove from in-memory state as well
        game_manager.remove_game(game_id)
        logger.info("Abandoned inactive game: %s", game_id)


async def cleanup_stale_queue(db: "DatabaseManager") -> None:
    """Remove matchmaking queue entries older than MATCHMAKING_TIMEOUT."""
    stale = await db.get_stale_queue_entries(MATCHMAKING_TIMEOUT * 2)
    if not stale:
        return
    logger.info("Removing %d stale queue entry(ies)...", len(stale))
    for entry in stale:
        await db.remove_from_queue(entry["user_id"])
