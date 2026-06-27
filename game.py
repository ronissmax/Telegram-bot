"""
Game-play handlers for the Truth or Dare Bot.
Manages turn flow, question delivery, skips, favorites, end-game, and rematches.
"""

from __future__ import annotations

import logging
import time
from typing import Optional

from telegram import Update
from telegram.ext import ContextTypes

from config import MAX_SKIP_PER_GAME, CATEGORIES
from database.db_manager import DatabaseManager
from game.game_manager import GameManager, ActiveGame
from game.question_manager import QuestionManager, Question
from localization import t
from utils.keyboards import Keyboards
from utils.messages import display_name, format_duration

logger = logging.getLogger(__name__)


async def _get_lang(db: DatabaseManager, user_id: int) -> str:
    row = await db.get_user(user_id)
    return row["language"] if row else "en"


# ─── Public helper — send first / next turn to both players ──────────────────

async def send_turn_to_both(
    context: ContextTypes.DEFAULT_TYPE,
    db: DatabaseManager,
    game_manager: GameManager,
    game: ActiveGame,
    lang_p1: str,
    lang_p2: str,
) -> None:
    """Send a 'your turn' message to the current-turn player and a waiting message to the other."""
    current_id = game.current_turn_id
    opponent_id = game_manager.opponent_of(game, current_id)

    current_lang = lang_p1 if current_id == game.player1_id else lang_p2
    opp_lang = lang_p2 if current_id == game.player1_id else lang_p1

    current_row = await db.get_user(current_id)
    current_name = display_name(
        current_row["first_name"] if current_row else "Player",
        None,
        bool(current_row and current_row["is_anonymous"]),
    )

    # Message for the active player
    turn_msg = await context.bot.send_message(
        chat_id=current_id,
        text=t("game_turn", current_lang, player=current_name),
        parse_mode="Markdown",
        reply_markup=Keyboards.game_turn(current_lang),
    )
    game_manager.set_message_ids(game, current_id, turn_msg.message_id)

    # Message for the waiting player
    await context.bot.send_message(
        chat_id=opponent_id,
        text=f"⏳ Waiting for *{current_name}* to choose...",
        parse_mode="Markdown",
    )


# ─── Main game callback handler ───────────────────────────────────────────────

async def handle_game_callback(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    db: DatabaseManager,
    game_manager: GameManager,
    question_manager: QuestionManager,
) -> None:
    """Handle all game:* callback data."""
    query = update.callback_query
    await query.answer()

    user = update.effective_user
    lang = await _get_lang(db, user.id)

    parts = query.data.split(":", 2)
    action = parts[1] if len(parts) > 1 else ""
    extra = parts[2] if len(parts) > 2 else ""

    # ── Actions that do NOT require an active in-memory game ─────────────────

    if action == "rematch":
        # Post-game rematch — game already removed from memory; use stored context
        await _handle_rematch_post_game(query, context, db, game_manager, user, lang)
        return

    if action == "cancel_wait":
        # Cancel a waiting private game directly via DB (host only, pre-start)
        await _handle_cancel_wait_db(query, db, user, lang)
        return

    # ── All other actions require an active in-memory game ───────────────────

    game = game_manager.get_game_for_user(user.id)
    if not game:
        await query.answer("⚠️ No active game found.", show_alert=True)
        return

    game_manager.touch(game)

    if action in ("truth", "dare"):
        await _handle_question_request(
            query, context, db, game_manager, question_manager, game, user, lang, action
        )
    elif action == "next_turn":
        await _handle_next_turn(query, context, db, game_manager, game, user, lang)
    elif action == "skip":
        await _handle_skip(query, context, db, game_manager, question_manager, game, user, lang)
    elif action == "end":
        await _handle_end_game(query, context, db, game_manager, game, user, lang)
    elif action == "favorite" and extra:
        await _handle_add_favorite(query, db, game, user, lang, question_id=extra)


# ─── Question Request ─────────────────────────────────────────────────────────

async def _handle_question_request(
    query,
    context: ContextTypes.DEFAULT_TYPE,
    db: DatabaseManager,
    game_manager: GameManager,
    question_manager: QuestionManager,
    game: ActiveGame,
    user,
    lang: str,
    q_type: str,
) -> None:
    """Called when a player selects Truth or Dare."""
    # Only the current-turn player can pick
    if game.current_turn_id != user.id:
        await query.answer("⚠️ It's not your turn!", show_alert=True)
        return

    used_ids = await db.get_used_question_ids(game.game_id)
    question = await question_manager.get_question(
        q_type=q_type,
        category=game.category,
        used_ids=used_ids,
        language=lang,
    )

    if not question:
        await query.answer(t("no_questions_available", lang), show_alert=True)
        return

    # Record question in history to avoid repeats
    await db.add_question_to_history(game.game_id, question.id)
    game_manager.set_last_question(game, question.id, question.type, question.text)

    # Update stats
    if q_type == "truth":
        await db.increment_stat(user.id, "truths_answered")
    else:
        await db.increment_stat(user.id, "dares_completed")

    user_row = await db.get_user(user.id)
    player_name = display_name(
        user_row["first_name"] if user_row else "Player",
        None,
        bool(user_row and user_row["is_anonymous"]),
    )

    # How many skips does the current player have left?
    skips_used = await db.get_skips_used(game.game_id, user.id)
    skips_remaining = game_manager.skips_remaining(game, user.id, skips_used)

    if q_type == "truth":
        text = t("truth_question", lang, question=question.text, player=player_name)
    else:
        text = t("dare_challenge", lang, challenge=question.text, player=player_name)

    keyboard = Keyboards.question_actions(skips_remaining, question.id, lang)

    # Edit the turn message
    try:
        await query.edit_message_text(text, parse_mode="Markdown", reply_markup=keyboard)
    except Exception:
        await query.message.reply_text(text, parse_mode="Markdown", reply_markup=keyboard)

    # Notify the opponent
    opponent_id = game_manager.opponent_of(game, user.id)
    opp_lang = await _get_lang(db, opponent_id)
    opp_text = (
        t("truth_question", opp_lang, question=question.text, player=player_name)
        if q_type == "truth"
        else t("dare_challenge", opp_lang, challenge=question.text, player=player_name)
    )
    try:
        await context.bot.send_message(
            chat_id=opponent_id,
            text=opp_text,
            parse_mode="Markdown",
        )
    except Exception as exc:
        logger.warning("Could not notify opponent %d: %s", opponent_id, exc)


# ─── Next Turn ────────────────────────────────────────────────────────────────

async def _handle_next_turn(
    query,
    context: ContextTypes.DEFAULT_TYPE,
    db: DatabaseManager,
    game_manager: GameManager,
    game: ActiveGame,
    user,
    lang: str,
) -> None:
    """Advance to the next player's turn."""
    if game.current_turn_id != user.id:
        await query.answer("⚠️ It's not your turn!", show_alert=True)
        return

    next_player_id = game_manager.next_turn(game)
    await db.increment_turns(game.game_id)
    await db.set_current_turn(game.game_id, next_player_id)

    next_row = await db.get_user(next_player_id)
    next_name = display_name(
        next_row["first_name"] if next_row else "Player",
        None,
        bool(next_row and next_row["is_anonymous"]),
    )
    next_lang = next_row["language"] if next_row else "en"

    # Notify next player
    turn_msg = await context.bot.send_message(
        chat_id=next_player_id,
        text=t("game_turn", next_lang, player=next_name),
        parse_mode="Markdown",
        reply_markup=Keyboards.game_turn(next_lang),
    )
    game_manager.set_message_ids(game, next_player_id, turn_msg.message_id)

    # Notify current player (waiting)
    await query.edit_message_text(
        f"✅ Done! Waiting for *{next_name}*...",
        parse_mode="Markdown",
    )


# ─── Skip ─────────────────────────────────────────────────────────────────────

async def _handle_skip(
    query,
    context: ContextTypes.DEFAULT_TYPE,
    db: DatabaseManager,
    game_manager: GameManager,
    question_manager: QuestionManager,
    game: ActiveGame,
    user,
    lang: str,
) -> None:
    """Skip the current question and provide a new one."""
    if game.current_turn_id != user.id:
        await query.answer("⚠️ It's not your turn!", show_alert=True)
        return

    skips_used = await db.get_skips_used(game.game_id, user.id)
    if skips_used >= MAX_SKIP_PER_GAME:
        await query.answer(t("no_skips_left", lang), show_alert=True)
        return

    await db.use_skip(game.game_id, user.id)
    await db.increment_stat(user.id, "skips_used")

    new_skips_used = skips_used + 1
    remaining = MAX_SKIP_PER_GAME - new_skips_used

    await query.answer(t("skip_used", lang, remaining=remaining))

    # Get the last question type and serve a new one
    last_type = game.last_question_type or "truth"
    used_ids = await db.get_used_question_ids(game.game_id)
    new_question = await question_manager.get_question(
        q_type=last_type,
        category=game.category,
        used_ids=used_ids,
        language=lang,
    )

    if not new_question:
        await query.answer(t("no_questions_available", lang), show_alert=True)
        return

    await db.add_question_to_history(game.game_id, new_question.id)
    game_manager.set_last_question(game, new_question.id, new_question.type, new_question.text)

    user_row = await db.get_user(user.id)
    player_name = display_name(
        user_row["first_name"] if user_row else "Player",
        None,
        bool(user_row and user_row["is_anonymous"]),
    )

    if last_type == "truth":
        text = t("truth_question", lang, question=new_question.text, player=player_name)
    else:
        text = t("dare_challenge", lang, challenge=new_question.text, player=player_name)

    keyboard = Keyboards.question_actions(remaining, new_question.id, lang)
    try:
        await query.edit_message_text(text, parse_mode="Markdown", reply_markup=keyboard)
    except Exception:
        await query.message.reply_text(text, parse_mode="Markdown", reply_markup=keyboard)


# ─── End Game ─────────────────────────────────────────────────────────────────

async def _handle_end_game(
    query,
    context: ContextTypes.DEFAULT_TYPE,
    db: DatabaseManager,
    game_manager: GameManager,
    game: ActiveGame,
    user,
    lang: str,
) -> None:
    """End the current game and show summary."""
    # Stash opponent info BEFORE removing from memory so rematch works
    opponent_id = game_manager.opponent_of(game, user.id)
    context.user_data["last_opponent_id"] = opponent_id
    context.user_data["last_game_category"] = game.category
    context.user_data["last_game_id"] = game.game_id

    await _end_game_common(
        context=context,
        db=db,
        game_manager=game_manager,
        game=game,
        initiator_id=user.id,
        reason="ended",
    )
    # Edit the initiator's message
    duration_secs = int(time.monotonic() - game.started_at)
    p1_row = await db.get_user(game.player1_id)
    p2_row = await db.get_user(game.player2_id)
    p1_name = display_name(p1_row["first_name"] if p1_row else "P1", None, bool(p1_row and p1_row["is_anonymous"]))
    p2_name = display_name(p2_row["first_name"] if p2_row else "P2", None, bool(p2_row and p2_row["is_anonymous"]))

    summary = t(
        "game_ended", lang,
        player1=p1_name,
        player2=p2_name,
        turns=game.turns_played,
        duration=format_duration(duration_secs),
    )
    try:
        await query.edit_message_text(summary, parse_mode="Markdown", reply_markup=Keyboards.post_game(lang))
    except Exception:
        await query.message.reply_text(summary, parse_mode="Markdown", reply_markup=Keyboards.post_game(lang))


async def _end_game_common(
    context: ContextTypes.DEFAULT_TYPE,
    db: DatabaseManager,
    game_manager: GameManager,
    game: ActiveGame,
    initiator_id: int,
    reason: str = "completed",
) -> None:
    """Mark the game as ended in DB and memory, update stats for both players."""
    # Stash opponent info for the initiating player so they can rematch
    opponent_id = game_manager.opponent_of(game, initiator_id)
    try:
        context.user_data["last_opponent_id"] = opponent_id
        context.user_data["last_game_category"] = game.category
        context.user_data["last_game_id"] = game.game_id
    except Exception:
        pass

    # Persist last-opponent for BOTH players in GameManager so the non-initiator
    # can also request a rematch after the game disappears from memory.
    game_manager.set_last_opponent(initiator_id, opponent_id, game.category)
    game_manager.set_last_opponent(opponent_id, initiator_id, game.category)

    await db.end_game(game.game_id, status=reason)
    game_manager.remove_game(game.game_id)

    for player_id in (game.player1_id, game.player2_id):
        await db.increment_stat(player_id, "games_completed")

    # Notify the non-initiating player
    opponent_id = (
        game.player2_id if initiator_id == game.player1_id else game.player1_id
    )
    opp_lang = await _get_lang(db, opponent_id)
    initiator_row = await db.get_user(initiator_id)
    initiator_name = display_name(
        initiator_row["first_name"] if initiator_row else "Player",
        None,
        bool(initiator_row and initiator_row["is_anonymous"]),
    )

    duration_secs = int(time.monotonic() - game.started_at)
    p1_row = await db.get_user(game.player1_id)
    p2_row = await db.get_user(game.player2_id)
    p1_name = display_name(p1_row["first_name"] if p1_row else "P1", None, bool(p1_row and p1_row["is_anonymous"]))
    p2_name = display_name(p2_row["first_name"] if p2_row else "P2", None, bool(p2_row and p2_row["is_anonymous"]))

    try:
        await context.bot.send_message(
            chat_id=opponent_id,
            text=t(
                "game_ended", opp_lang,
                player1=p1_name,
                player2=p2_name,
                turns=game.turns_played,
                duration=format_duration(duration_secs),
            ),
            parse_mode="Markdown",
            reply_markup=Keyboards.post_game(opp_lang),
        )
    except Exception as exc:
        logger.warning("Could not notify opponent %d about game end: %s", opponent_id, exc)


# ─── Rematch ──────────────────────────────────────────────────────────────────

async def _handle_rematch_request(
    query,
    context: ContextTypes.DEFAULT_TYPE,
    db: DatabaseManager,
    game_manager: GameManager,
    game: ActiveGame,
    user,
    lang: str,
) -> None:
    """Send a rematch request to the opponent."""
    opponent_id = game_manager.opponent_of(game, user.id)
    opp_lang = await _get_lang(db, opponent_id)

    user_row = await db.get_user(user.id)
    player_name = display_name(
        user_row["first_name"] if user_row else "Player",
        None,
        bool(user_row and user_row["is_anonymous"]),
    )

    pr = game_manager.send_rematch(
        requester_id=user.id,
        target_id=opponent_id,
        game_id=game.game_id,
        category=game.category,
    )

    await query.answer(t("rematch_sent", lang, opponent=player_name))

    await context.bot.send_message(
        chat_id=opponent_id,
        text=t("rematch_received", opp_lang, player=player_name),
        parse_mode="Markdown",
        reply_markup=Keyboards.rematch_response(opp_lang),
    )


async def handle_rematch_callback(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    db: DatabaseManager,
    game_manager: GameManager,
) -> None:
    """Handle rematch:accept / rematch:decline callback."""
    query = update.callback_query
    await query.answer()
    user = update.effective_user
    lang = await _get_lang(db, user.id)

    action = query.data.split(":")[1]
    pr = game_manager.pop_rematch(user.id)

    if not pr:
        await query.edit_message_text("⚠️ Rematch request expired.", parse_mode="Markdown")
        return

    requester_id = pr.requester_id
    req_lang = await _get_lang(db, requester_id)

    if action == "accept":
        await query.edit_message_text(t("rematch_accepted", lang), parse_mode="Markdown")
        await context.bot.send_message(
            chat_id=requester_id,
            text=t("rematch_accepted", req_lang),
            parse_mode="Markdown",
        )

        # Create a fresh game with the same category
        code = game_manager.generate_code()
        category = pr.category
        await db.create_game(code, requester_id, category)
        await db.join_game(code, user.id)

        game = game_manager.create_game(
            game_id=code,
            player1_id=requester_id,
            player2_id=user.id,
            category=category,
            chat_id_p1=requester_id,
            chat_id_p2=user.id,
        )

        await db.increment_stat(requester_id, "games_played")
        await db.increment_stat(user.id, "games_played")

        await send_turn_to_both(context, db, game_manager, game, req_lang, lang)

    elif action == "decline":
        await query.edit_message_text(t("rematch_declined", lang), parse_mode="Markdown")
        try:
            await context.bot.send_message(
                chat_id=requester_id,
                text=t("rematch_declined", req_lang),
                parse_mode="Markdown",
                reply_markup=Keyboards.main_menu(req_lang),
            )
        except Exception as exc:
            logger.warning("Could not notify requester %d of decline: %s", requester_id, exc)


# ─── Add to Favorites ─────────────────────────────────────────────────────────

async def _handle_add_favorite(
    query,
    db: DatabaseManager,
    game: ActiveGame,
    user,
    lang: str,
    question_id: str,
) -> None:
    if not game.last_question_text:
        await query.answer("⚠️ No question to save.", show_alert=True)
        return

    added = await db.add_favorite(
        user_id=user.id,
        question_id=question_id,
        question_type=game.last_question_type or "truth",
        question_text=game.last_question_text,
        category=game.category,
    )
    if added:
        await query.answer(t("favorite_added", lang))
    else:
        await query.answer(t("favorite_already_exists", lang), show_alert=True)


# ─── Rematch post-game (no in-memory game needed) ────────────────────────────

async def _handle_rematch_post_game(
    query,
    context: ContextTypes.DEFAULT_TYPE,
    db: DatabaseManager,
    game_manager: GameManager,
    user,
    lang: str,
) -> None:
    """
    Send a rematch request using context.user_data stashed when the game ended.
    This runs after the game has already been removed from memory.
    """
    opponent_id = context.user_data.get("last_opponent_id")
    category = context.user_data.get("last_game_category", "friends")

    # Fallback: look up last opponent from GameManager (covers the non-initiator
    # who never had context.user_data["last_opponent_id"] set).
    if not opponent_id:
        pair = game_manager.get_last_opponent(user.id)
        if pair:
            opponent_id, category = pair

    if not opponent_id:
        await query.answer("⚠️ No recent opponent found.", show_alert=True)
        return

    if game_manager.is_in_game(user.id) or game_manager.is_in_game(opponent_id):
        await query.answer("⚠️ One of the players is already in a game.", show_alert=True)
        return

    opp_lang = await _get_lang(db, opponent_id)
    user_row = await db.get_user(user.id)
    player_name = display_name(
        user_row["first_name"] if user_row else "Player",
        None,
        bool(user_row and user_row["is_anonymous"]),
    )

    # Register the pending rematch in memory (uses a dummy game_id)
    game_manager.send_rematch(
        requester_id=user.id,
        target_id=opponent_id,
        game_id="pending",
        category=category,
    )

    await query.edit_message_text(
        t("rematch_sent", lang, opponent=player_name),
        parse_mode="Markdown",
    )
    try:
        await context.bot.send_message(
            chat_id=opponent_id,
            text=t("rematch_received", opp_lang, player=player_name),
            parse_mode="Markdown",
            reply_markup=Keyboards.rematch_response(opp_lang),
        )
    except Exception as exc:
        logger.warning("Could not notify opponent %d of rematch request: %s", opponent_id, exc)


# ─── Cancel Wait (DB-only — no in-memory game needed) ────────────────────────

async def _handle_cancel_wait_db(
    query,
    db: DatabaseManager,
    user,
    lang: str,
) -> None:
    """
    Cancel a waiting private game by looking it up from the database.
    The host can cancel before anyone joins, even if the game was never
    registered in GameManager (which only tracks active games).
    """
    game_row = await db.get_active_game_for_user(user.id)
    if not game_row or game_row["status"] != "waiting":
        await query.edit_message_text(
            "🛑 Game cancelled.",
            parse_mode="Markdown",
            reply_markup=Keyboards.main_menu(lang),
        )
        return

    await db.end_game(game_row["game_id"], status="cancelled")
    await query.edit_message_text(
        "🛑 Game cancelled.",
        parse_mode="Markdown",
        reply_markup=Keyboards.main_menu(lang),
    )
