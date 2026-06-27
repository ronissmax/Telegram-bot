"""
In-memory game state manager for the Truth or Dare Bot.

Keeps track of active games, current turns, pending rematches, and
in-game question history.  Works alongside the DatabaseManager which
provides persistent storage.
"""

from __future__ import annotations

import logging
import random
import string
import time
from dataclasses import dataclass, field
from typing import Optional

from config import GAME_CODE_LENGTH, MAX_SKIP_PER_GAME

logger = logging.getLogger(__name__)


# ─── Data Structures ──────────────────────────────────────────────────────────

@dataclass
class ActiveGame:
    """In-memory representation of a running game."""

    game_id: str
    player1_id: int
    player2_id: int
    category: str
    current_turn_id: int
    # Message IDs so we can edit/delete them later
    chat_id_p1: int
    chat_id_p2: int
    msg_id_p1: Optional[int] = None
    msg_id_p2: Optional[int] = None
    # Pending question state
    last_question_id: Optional[str] = None
    last_question_type: Optional[str] = None
    last_question_text: Optional[str] = None
    # Turn tracking
    turns_played: int = 0
    started_at: float = field(default_factory=time.monotonic)
    last_action: float = field(default_factory=time.monotonic)


@dataclass
class PendingRematch:
    """Tracks an outstanding rematch request between two players."""

    requester_id: int
    target_id: int
    game_id: str
    category: str
    created_at: float = field(default_factory=time.monotonic)


# ─── Manager ──────────────────────────────────────────────────────────────────

class GameManager:
    """
    Central registry for all in-memory game state.

    Keys:
    - ``_games``       : game_id → ActiveGame
    - ``_user_game``   : user_id → game_id  (fast reverse lookup)
    - ``_pending``     : target_user_id → PendingRematch
    """

    def __init__(self) -> None:
        self._games: dict[str, ActiveGame] = {}
        self._user_game: dict[int, str] = {}
        self._pending_rematches: dict[int, PendingRematch] = {}
        # Persist last-opponent info so post-game rematch works for both players
        self._last_opponents: dict[int, tuple[int, str]] = {}  # user_id → (opponent_id, category)

    # ─── Game Code Generation ─────────────────────────────────────────────────

    @staticmethod
    def generate_code() -> str:
        """Return a random alphanumeric game code of configured length."""
        chars = string.ascii_uppercase + string.digits
        return "".join(random.choices(chars, k=GAME_CODE_LENGTH))

    # ─── Game Lifecycle ───────────────────────────────────────────────────────

    def create_game(
        self,
        game_id: str,
        player1_id: int,
        player2_id: int,
        category: str,
        chat_id_p1: int,
        chat_id_p2: int,
    ) -> ActiveGame:
        """Register a new active game and map both players to it."""
        game = ActiveGame(
            game_id=game_id,
            player1_id=player1_id,
            player2_id=player2_id,
            category=category,
            current_turn_id=random.choice([player1_id, player2_id]),
            chat_id_p1=chat_id_p1,
            chat_id_p2=chat_id_p2,
        )
        self._games[game_id] = game
        self._user_game[player1_id] = game_id
        self._user_game[player2_id] = game_id
        logger.info(
            "Game %s started: %d vs %d (%s)", game_id, player1_id, player2_id, category
        )
        return game

    def get_game(self, game_id: str) -> Optional[ActiveGame]:
        return self._games.get(game_id)

    def get_game_for_user(self, user_id: int) -> Optional[ActiveGame]:
        game_id = self._user_game.get(user_id)
        if game_id:
            return self._games.get(game_id)
        return None

    def remove_game(self, game_id: str) -> None:
        game = self._games.pop(game_id, None)
        if game:
            self._user_game.pop(game.player1_id, None)
            self._user_game.pop(game.player2_id, None)
            logger.info("Game %s removed from memory", game_id)

    def is_in_game(self, user_id: int) -> bool:
        return user_id in self._user_game

    # ─── Turn Management ──────────────────────────────────────────────────────

    def next_turn(self, game: ActiveGame) -> int:
        """Flip the current turn to the other player and return that player's ID."""
        if game.current_turn_id == game.player1_id:
            game.current_turn_id = game.player2_id
        else:
            game.current_turn_id = game.player1_id
        game.turns_played += 1
        game.last_action = time.monotonic()
        return game.current_turn_id

    def opponent_of(self, game: ActiveGame, user_id: int) -> int:
        """Return the opponent's user_id."""
        if game.player1_id == user_id:
            return game.player2_id
        return game.player1_id

    def chat_id_for(self, game: ActiveGame, user_id: int) -> int:
        """Return the chat_id for *user_id* in *game*."""
        if game.player1_id == user_id:
            return game.chat_id_p1
        return game.chat_id_p2

    def touch(self, game: ActiveGame) -> None:
        """Update the last_action timestamp to prevent inactivity eviction."""
        game.last_action = time.monotonic()

    def set_last_question(
        self,
        game: ActiveGame,
        question_id: str,
        question_type: str,
        question_text: str,
    ) -> None:
        game.last_question_id = question_id
        game.last_question_type = question_type
        game.last_question_text = question_text

    def set_message_ids(
        self,
        game: ActiveGame,
        user_id: int,
        msg_id: int,
    ) -> None:
        """Store the message_id for a player so we can edit it later."""
        if game.player1_id == user_id:
            game.msg_id_p1 = msg_id
        else:
            game.msg_id_p2 = msg_id

    def get_message_id(self, game: ActiveGame, user_id: int) -> Optional[int]:
        if game.player1_id == user_id:
            return game.msg_id_p1
        return game.msg_id_p2

    # ─── Skip Tracking ────────────────────────────────────────────────────────

    def skips_remaining(self, game: ActiveGame, user_id: int, db_skips_used: int) -> int:
        return max(0, MAX_SKIP_PER_GAME - db_skips_used)

    # ─── Rematch ──────────────────────────────────────────────────────────────

    def send_rematch(
        self,
        requester_id: int,
        target_id: int,
        game_id: str,
        category: str,
    ) -> PendingRematch:
        pr = PendingRematch(
            requester_id=requester_id,
            target_id=target_id,
            game_id=game_id,
            category=category,
        )
        self._pending_rematches[target_id] = pr
        return pr

    def pop_rematch(self, target_id: int) -> Optional[PendingRematch]:
        return self._pending_rematches.pop(target_id, None)

    def has_pending_rematch(self, target_id: int) -> bool:
        pr = self._pending_rematches.get(target_id)
        if pr and time.monotonic() - pr.created_at > 120:
            # Expire after 2 minutes
            del self._pending_rematches[target_id]
            return False
        return pr is not None

    # ─── Last-opponent registry (post-game rematch for both players) ─────────

    def set_last_opponent(self, user_id: int, opponent_id: int, category: str) -> None:
        """Record the last opponent so both players can request a rematch."""
        self._last_opponents[user_id] = (opponent_id, category)

    def get_last_opponent(self, user_id: int) -> Optional[tuple[int, str]]:
        """Return (opponent_id, category) for the last completed game, or None."""
        return self._last_opponents.get(user_id)

    # ─── Diagnostics ──────────────────────────────────────────────────────────

    def active_count(self) -> int:
        return len(self._games)

    def list_active_game_ids(self) -> list[str]:
        return list(self._games.keys())
