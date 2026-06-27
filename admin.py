"""
Admin panel handlers for the Truth or Dare Bot.
Only accessible to user IDs listed in config.ADMIN_IDS.
"""

from __future__ import annotations

import logging

from telegram import Update
from telegram.ext import ContextTypes

from config import ADMIN_IDS, CATEGORIES
from database.db_manager import DatabaseManager
from game.game_manager import GameManager
from game.question_manager import QuestionManager
from localization import t
from utils.keyboards import Keyboards

logger = logging.getLogger(__name__)


def is_admin(user_id: int) -> bool:
    return user_id in ADMIN_IDS


async def _get_lang(db: DatabaseManager, user_id: int) -> str:
    row = await db.get_user(user_id)
    return row["language"] if row else "en"


# ─── /admin command ───────────────────────────────────────────────────────────

async def admin_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    db: DatabaseManager,
    game_manager: GameManager,
) -> None:
    user = update.effective_user
    if not user or not is_admin(user.id):
        lang = await _get_lang(db, user.id) if user else "en"
        await update.message.reply_text(t("not_admin", lang))
        return

    await _send_admin_panel(update.message, db, game_manager, user)


async def _send_admin_panel(message, db: DatabaseManager, game_manager: GameManager, user) -> None:
    lang = await _get_lang(db, user.id)
    total_users = await db.count_users()
    banned = await db.count_banned_users()
    active_games = game_manager.active_count()
    total_questions = await db.count_questions()

    text = (
        f"{t('admin_panel', lang)}\n\n"
        + t(
            "admin_body", lang,
            name=user.first_name,
            total_users=total_users,
            active_games=active_games,
            total_questions=total_questions,
            banned_users=banned,
        )
    )
    await message.reply_text(
        text,
        parse_mode="Markdown",
        reply_markup=Keyboards.admin_panel(lang),
    )


# ─── Admin Callback Handler ───────────────────────────────────────────────────

async def handle_admin_callback(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    db: DatabaseManager,
    game_manager: GameManager,
    question_manager: QuestionManager,
) -> None:
    """Handle admin:* callbacks."""
    query = update.callback_query
    await query.answer()

    user = update.effective_user
    if not user or not is_admin(user.id):
        await query.answer("❌ Not authorised.", show_alert=True)
        return

    lang = await _get_lang(db, user.id)
    parts = query.data.split(":", 1)
    action = parts[1] if len(parts) > 1 else ""

    if action == "panel":
        total_users = await db.count_users()
        banned = await db.count_banned_users()
        active_games = game_manager.active_count()
        total_questions = await db.count_questions()
        text = (
            f"{t('admin_panel', lang)}\n\n"
            + t(
                "admin_body", lang,
                name=user.first_name,
                total_users=total_users,
                active_games=active_games,
                total_questions=total_questions,
                banned_users=banned,
            )
        )
        await query.edit_message_text(
            text, parse_mode="Markdown", reply_markup=Keyboards.admin_panel(lang)
        )

    elif action in ("add_truth", "add_dare"):
        q_type = "truth" if action == "add_truth" else "dare"
        context.user_data["admin_add_type"] = q_type
        await query.edit_message_text(
            t("admin_select_category", lang),
            parse_mode="Markdown",
            reply_markup=Keyboards.admin_category_select(f"add_{q_type}", lang),
        )

    elif action == "del_q":
        context.user_data["admin_action"] = "del_q"
        context.user_data["awaiting_admin_input"] = True
        await query.edit_message_text(
            t("admin_prompt_question_id", lang),
            parse_mode="Markdown",
        )

    elif action == "edit_q":
        context.user_data["admin_action"] = "edit_q_id"
        context.user_data["awaiting_admin_input"] = True
        await query.edit_message_text(
            t("admin_prompt_question_id", lang),
            parse_mode="Markdown",
        )

    elif action == "broadcast":
        context.user_data["admin_action"] = "broadcast_text"
        context.user_data["awaiting_admin_input"] = True
        await query.edit_message_text(
            t("admin_prompt_broadcast", lang),
            parse_mode="Markdown",
        )

    elif action == "broadcast_confirm":
        broadcast_text = context.user_data.pop("broadcast_text", None)
        if not broadcast_text:
            await query.answer("❌ No text set.", show_alert=True)
            return
        all_ids = await db.get_all_user_ids()
        sent = 0
        for uid in all_ids:
            try:
                await query.get_bot().send_message(
                    chat_id=uid, text=broadcast_text, parse_mode="Markdown"
                )
                sent += 1
            except Exception:
                pass
        await query.edit_message_text(
            t("admin_broadcast_sent", lang, count=sent),
            parse_mode="Markdown",
            reply_markup=Keyboards.admin_panel(lang),
        )
        logger.info("Admin %d broadcast to %d users", user.id, sent)

    elif action == "ban":
        context.user_data["admin_action"] = "ban"
        context.user_data["awaiting_admin_input"] = True
        await query.edit_message_text(
            t("admin_prompt_ban", lang), parse_mode="Markdown"
        )

    elif action == "unban":
        context.user_data["admin_action"] = "unban"
        context.user_data["awaiting_admin_input"] = True
        await query.edit_message_text(
            t("admin_prompt_unban", lang) if "admin_prompt_unban" in t.__module__ else
            "✅ Send the user ID to unban:",
            parse_mode="Markdown",
        )

    elif action == "reports":
        reports = await db.get_pending_reports()
        if not reports:
            text = f"{t('reports_title', lang)}\n\n{t('reports_empty', lang)}"
        else:
            lines = [t("reports_title", lang), ""]
            for r in reports[:20]:
                lines.append(
                    t(
                        "report_entry", lang,
                        id=r["id"],
                        reporter_id=r["reporter_id"],
                        target_id=r["target_id"],
                        reason=r["reason"][:100],
                    )
                )
                lines.append("")
            text = "\n".join(lines)
        await query.edit_message_text(
            text,
            parse_mode="Markdown",
            reply_markup=Keyboards.close(lang),
        )

    elif action == "stats":
        total_users = await db.count_users()
        banned = await db.count_banned_users()
        active_games = game_manager.active_count()
        total_questions = await db.count_questions()
        json_questions = question_manager.total_json_questions()
        text = (
            "📊 *Global Statistics*\n\n"
            f"👥 Total Users: *{total_users}*\n"
            f"🚫 Banned: *{banned}*\n"
            f"🎮 Active Games (in memory): *{active_games}*\n"
            f"📝 DB Questions: *{total_questions}*\n"
            f"📁 JSON Questions: *{json_questions}*\n"
            f"📚 Total Questions: *{total_questions + json_questions}*\n"
        )
        await query.edit_message_text(
            text,
            parse_mode="Markdown",
            reply_markup=Keyboards.close(lang),
        )


# ─── Admin Category Select ────────────────────────────────────────────────────

async def handle_admin_category_callback(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    db: DatabaseManager,
) -> None:
    """Handle admin_cat:<action>:<category> callbacks."""
    query = update.callback_query
    await query.answer()

    user = update.effective_user
    if not user or not is_admin(user.id):
        await query.answer("❌ Not authorised.", show_alert=True)
        return

    lang = await _get_lang(db, user.id)
    parts = query.data.split(":")  # ['admin_cat', 'add_truth'/'add_dare', 'friends']
    if len(parts) < 3:
        return

    action = parts[1]  # e.g. 'add_truth' or 'add_dare'
    category = parts[2]

    q_type = "truth" if "truth" in action else "dare"
    context.user_data["admin_add_type"] = q_type
    context.user_data["admin_add_category"] = category
    context.user_data["admin_action"] = "add_question"
    context.user_data["awaiting_admin_input"] = True

    cat_label = CATEGORIES.get(category, {}).get("label", category.title())
    prompt_key = "admin_prompt_truth" if q_type == "truth" else "admin_prompt_dare"
    await query.edit_message_text(
        t(prompt_key, lang, category=cat_label),
        parse_mode="Markdown",
    )


# ─── Text Input Handler (admin state machine) ─────────────────────────────────

async def handle_admin_text_input(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    db: DatabaseManager,
    game_manager: GameManager,
    question_manager: QuestionManager,
) -> bool:
    """
    Handles text messages when an admin is mid-flow.
    Returns True if the message was consumed.
    """
    if not context.user_data.get("awaiting_admin_input"):
        return False

    user = update.effective_user
    if not user or not is_admin(user.id):
        return False

    lang = await _get_lang(db, user.id)
    text = update.message.text.strip()
    action = context.user_data.get("admin_action", "")

    if action == "add_question":
        context.user_data.pop("awaiting_admin_input", None)
        context.user_data.pop("admin_action", None)
        q_type = context.user_data.pop("admin_add_type", "truth")
        category = context.user_data.pop("admin_add_category", "friends")
        qid = await db.add_question(q_type, category, text)
        await update.message.reply_text(
            t("admin_question_added", lang, question_id=qid),
            parse_mode="Markdown",
            reply_markup=Keyboards.admin_panel(lang),
        )
        logger.info("Admin %d added %s question #%d in %s", user.id, q_type, qid, category)
        return True

    elif action == "del_q":
        context.user_data.pop("awaiting_admin_input", None)
        context.user_data.pop("admin_action", None)
        if not text.isdigit():
            await update.message.reply_text("❌ Invalid ID. Please enter a number.")
            return True
        deleted = await db.delete_question(int(text))
        if deleted:
            await update.message.reply_text(
                t("admin_question_deleted", lang, question_id=text),
                parse_mode="Markdown",
                reply_markup=Keyboards.admin_panel(lang),
            )
        else:
            await update.message.reply_text("❌ Question not found.")
        return True

    elif action == "edit_q_id":
        if not text.isdigit():
            await update.message.reply_text("❌ Invalid ID. Please enter a number.")
            return True
        context.user_data["admin_edit_id"] = int(text)
        context.user_data["admin_action"] = "edit_q_text"
        await update.message.reply_text(
            t("admin_prompt_edit_text", lang, question_id=text),
            parse_mode="Markdown",
        )
        return True

    elif action == "edit_q_text":
        context.user_data.pop("awaiting_admin_input", None)
        q_id = context.user_data.pop("admin_edit_id", None)
        context.user_data.pop("admin_action", None)
        if not q_id:
            return True
        edited = await db.edit_question(q_id, text)
        if edited:
            await update.message.reply_text(
                t("admin_question_edited", lang, question_id=q_id),
                parse_mode="Markdown",
                reply_markup=Keyboards.admin_panel(lang),
            )
        else:
            await update.message.reply_text("❌ Question not found.")
        return True

    elif action == "broadcast_text":
        # Store text and ask for confirmation
        context.user_data["broadcast_text"] = text
        context.user_data.pop("awaiting_admin_input", None)
        context.user_data.pop("admin_action", None)
        total = await db.count_users()
        await update.message.reply_text(
            t("admin_broadcast_confirm", lang, count=total, message=text[:300]),
            parse_mode="Markdown",
            reply_markup=Keyboards.admin_broadcast_confirm(lang),
        )
        return True

    elif action == "ban":
        context.user_data.pop("awaiting_admin_input", None)
        context.user_data.pop("admin_action", None)
        if not text.isdigit():
            await update.message.reply_text("❌ Invalid user ID.")
            return True
        uid = int(text)
        success = await db.ban_user(uid)
        if success:
            await update.message.reply_text(
                t("admin_user_banned", lang, user_id=uid),
                parse_mode="Markdown",
                reply_markup=Keyboards.admin_panel(lang),
            )
        else:
            await update.message.reply_text(t("admin_user_not_found", lang))
        return True

    elif action == "unban":
        context.user_data.pop("awaiting_admin_input", None)
        context.user_data.pop("admin_action", None)
        if not text.isdigit():
            await update.message.reply_text("❌ Invalid user ID.")
            return True
        uid = int(text)
        success = await db.unban_user(uid)
        if success:
            await update.message.reply_text(
                t("admin_user_unbanned", lang, user_id=uid),
                parse_mode="Markdown",
                reply_markup=Keyboards.admin_panel(lang),
            )
        else:
            await update.message.reply_text(t("admin_user_not_found", lang))
        return True

    return False
