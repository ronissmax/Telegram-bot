"""
Safety handlers — report and block players during/after a game.
"""

from __future__ import annotations

import logging

from telegram import Update
from telegram.ext import ContextTypes

from database.db_manager import DatabaseManager
from game.game_manager import GameManager
from localization import t
from utils.keyboards import Keyboards
from utils.messages import display_name

logger = logging.getLogger(__name__)


async def _get_lang(db: DatabaseManager, user_id: int) -> str:
    row = await db.get_user(user_id)
    return row["language"] if row else "en"


async def handle_safety_callback(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    db: DatabaseManager,
    game_manager: GameManager,
) -> None:
    """Handle safety:report and safety:block callbacks."""
    query = update.callback_query
    await query.answer()

    user = update.effective_user
    lang = await _get_lang(db, user.id)

    parts = query.data.split(":", 1)
    action = parts[1] if len(parts) > 1 else ""

    # We need the opponent's ID from the current game
    game = game_manager.get_game_for_user(user.id)
    if not game:
        # Try to get from user_data (post-game safety action)
        target_id = context.user_data.get("last_opponent_id")
    else:
        target_id = game_manager.opponent_of(game, user.id)

    if not target_id:
        await query.answer("⚠️ No player to act on.", show_alert=True)
        return

    target_row = await db.get_user(target_id)
    target_name = display_name(
        target_row["first_name"] if target_row else "Player",
        None,
        bool(target_row and target_row["is_anonymous"]),
    )

    if action == "report":
        context.user_data["reporting_user"] = target_id
        context.user_data["awaiting_report_reason"] = True
        await query.message.reply_text(
            t("report_reason_prompt", lang, name=target_name),
            parse_mode="Markdown",
        )

    elif action == "block":
        if target_id == user.id:
            await query.answer(t("cannot_block_self", lang), show_alert=True)
            return
        blocked = await db.block_user(user.id, target_id)
        if blocked:
            await query.answer(t("blocked_player", lang, name=target_name), show_alert=True)
        else:
            await query.answer(t("already_blocked", lang), show_alert=True)


async def handle_report_reason_text(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    db: DatabaseManager,
    game_manager: GameManager,
) -> bool:
    """
    Called from the main message handler.

    Returns True if this message was consumed as a report reason.
    """
    if not context.user_data.get("awaiting_report_reason"):
        return False

    context.user_data.pop("awaiting_report_reason", None)
    target_id = context.user_data.pop("reporting_user", None)
    user = update.effective_user
    lang = await _get_lang(db, user.id)

    if not target_id:
        return False

    reason = update.message.text.strip()[:500]
    game = game_manager.get_game_for_user(user.id)
    game_id = game.game_id if game else None

    await db.create_report(
        reporter_id=user.id,
        target_id=target_id,
        reason=reason,
        game_id=game_id,
    )

    await update.message.reply_text(
        t("report_sent", lang),
        parse_mode="Markdown",
        reply_markup=Keyboards.main_menu(lang),
    )
    logger.info("Report filed: %d reported %d — %s", user.id, target_id, reason[:50])
    return True
