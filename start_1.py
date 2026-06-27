"""
Start, registration, menu navigation, stats, leaderboard, favorites,
and help handlers for the Truth or Dare Bot.
"""

from __future__ import annotations

import logging
from datetime import datetime

from telegram import Update
from telegram.ext import ContextTypes

from database.db_manager import DatabaseManager
from game.game_manager import GameManager
from localization import t
from utils.keyboards import Keyboards
from utils.messages import display_name, format_datetime
from utils.rate_limiter import RateLimiter
from config import ADMIN_IDS

logger = logging.getLogger(__name__)


# ─── Helper ───────────────────────────────────────────────────────────────────

async def _get_user_language(db: DatabaseManager, user_id: int) -> str:
    row = await db.get_user(user_id)
    return row["language"] if row else "en"


# ─── /start command ───────────────────────────────────────────────────────────

async def start(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    db: DatabaseManager,
    game_manager: GameManager,
    rate_limiter: RateLimiter,
) -> None:
    """Handle /start — register the user and show the main menu."""
    user = update.effective_user
    if not user:
        return

    # Rate-limit check
    wait = rate_limiter.check(user.id)
    if wait:
        await update.message.reply_text(
            t("rate_limited", "en", seconds=int(wait))
        )
        return

    # Register / update user
    is_new = await db.register_user(
        user_id=user.id,
        username=user.username,
        first_name=user.first_name,
        last_name=user.last_name,
    )

    # Check ban
    if await db.is_banned(user.id):
        await update.message.reply_text(t("banned", "en"))
        return

    lang = await _get_user_language(db, user.id)

    # Handle deep-link join (e.g., /start join_ABCD12)
    if context.args:
        arg = context.args[0]
        if arg.startswith("join_"):
            code = arg[5:].upper()
            # Set both flags so handle_text_game_code triggers on the next
            # message — but also try to process immediately via the fake message path.
            context.user_data["awaiting_game_code"] = True
            context.user_data["prefilled_code"] = code
            await update.message.reply_text(
                f"🔗 *Joining game* `{code}`...\n\nProcessing your invite link...",
                parse_mode="Markdown",
            )
            # Directly trigger join without waiting for user to type the code
            from handlers.matchmaking import _process_join_code
            await _process_join_code(
                code=code,
                update=update,
                context=context,
                db=db,
                game_manager=game_manager,
                user=user,
                lang=lang,
            )
            return

    greeting = t("registered", lang) if is_new else t("already_registered", lang, name=user.first_name)
    welcome = t("welcome", lang, name=user.first_name)

    await update.message.reply_text(
        f"{greeting}\n\n{welcome}",
        parse_mode="Markdown",
        reply_markup=Keyboards.main_menu(lang),
    )


# ─── /help command ────────────────────────────────────────────────────────────

async def help_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    db: DatabaseManager,
) -> None:
    user = update.effective_user
    if not user:
        return
    lang = await _get_user_language(db, user.id)
    await update.message.reply_text(
        f"{t('help_title', lang)}\n\n{t('help_body', lang)}",
        parse_mode="Markdown",
        reply_markup=Keyboards.close(lang),
    )


# ─── /stats command ───────────────────────────────────────────────────────────

async def stats_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    db: DatabaseManager,
) -> None:
    user = update.effective_user
    if not user:
        return
    lang = await _get_user_language(db, user.id)
    await _send_stats(update, db, user.id, lang)


async def _send_stats(
    update: Update,
    db: DatabaseManager,
    user_id: int,
    lang: str,
) -> None:
    user_row = await db.get_user(user_id)
    stats_row = await db.get_stats(user_id)
    if not user_row or not stats_row:
        await update.effective_message.reply_text(t("not_registered", lang))
        return

    fav_count = await db.count_favorites(user_id)
    member_since = format_datetime(user_row["created_at"])

    text = (
        f"{t('stats_title', lang)}\n\n"
        + t(
            "stats_body",
            lang,
            name=user_row["first_name"],
            games_played=stats_row["games_played"],
            games_completed=stats_row["games_completed"],
            truths_answered=stats_row["truths_answered"],
            dares_completed=stats_row["dares_completed"],
            skips_used=stats_row["skips_used"],
            favorites_count=fav_count,
            member_since=member_since,
        )
    )
    await update.effective_message.reply_text(
        text,
        parse_mode="Markdown",
        reply_markup=Keyboards.close(lang),
    )


# ─── Callback Query Handlers ──────────────────────────────────────────────────

async def handle_menu_callback(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    db: DatabaseManager,
    game_manager: GameManager,
    rate_limiter: RateLimiter,
) -> None:
    """Handle menu:* callback data."""
    query = update.callback_query
    await query.answer()

    user = update.effective_user
    lang = await _get_user_language(db, user.id)

    # Check ban
    if await db.is_banned(user.id):
        await query.edit_message_text(t("banned", lang))
        return

    data = query.data  # e.g. "menu:play"
    action = data.split(":", 1)[1] if ":" in data else data

    if action == "main":
        await query.edit_message_text(
            t("main_menu", lang),
            parse_mode="Markdown",
            reply_markup=Keyboards.main_menu(lang),
        )
    elif action == "play":
        await query.edit_message_text(
            t("play_menu", lang),
            parse_mode="Markdown",
            reply_markup=Keyboards.play_menu(lang),
        )
    elif action == "stats":
        user_row = await db.get_user(user.id)
        stats_row = await db.get_stats(user.id)
        fav_count = await db.count_favorites(user.id)
        if not user_row or not stats_row:
            await query.edit_message_text(t("not_registered", lang))
            return
        member_since = format_datetime(user_row["created_at"])
        text = (
            f"{t('stats_title', lang)}\n\n"
            + t(
                "stats_body",
                lang,
                name=user_row["first_name"],
                games_played=stats_row["games_played"],
                games_completed=stats_row["games_completed"],
                truths_answered=stats_row["truths_answered"],
                dares_completed=stats_row["dares_completed"],
                skips_used=stats_row["skips_used"],
                favorites_count=fav_count,
                member_since=member_since,
            )
        )
        await query.edit_message_text(
            text,
            parse_mode="Markdown",
            reply_markup=Keyboards.close(lang),
        )
    elif action == "leaderboard":
        rows = await db.get_leaderboard(limit=10)
        if not rows:
            text = f"{t('leaderboard_title', lang)}\n\n{t('leaderboard_empty', lang)}"
        else:
            entries = "\n".join(
                t("leaderboard_entry", lang, rank=i + 1, name=r["first_name"], games_played=r["games_played"])
                for i, r in enumerate(rows)
            )
            text = f"{t('leaderboard_title', lang)}\n\n{entries}"
        await query.edit_message_text(
            text,
            parse_mode="Markdown",
            reply_markup=Keyboards.close(lang),
        )
    elif action == "favorites":
        await _show_favorites(query, db, user.id, lang, page=0)
    elif action == "help":
        await query.edit_message_text(
            f"{t('help_title', lang)}\n\n{t('help_body', lang)}",
            parse_mode="Markdown",
            reply_markup=Keyboards.close(lang),
        )
    elif action == "settings":
        user_row = await db.get_user(user.id)
        anon = bool(user_row["is_anonymous"]) if user_row else False
        adults = bool(user_row["adults_verified"]) if user_row else False
        lang_label = "English" if lang == "en" else "हिन्दी"
        anon_label = "ON" if anon else "OFF"
        adults_label = "ON" if adults else "OFF"
        text = (
            f"{t('settings_title', lang)}\n\n"
            + t("settings_body", lang, language=lang_label, anonymous=anon_label, adults_enabled=adults_label)
        )
        await query.edit_message_text(
            text,
            parse_mode="Markdown",
            reply_markup=Keyboards.settings(anon, adults, lang),
        )
    elif action == "close":
        await query.delete_message()


async def _show_favorites(query, db: DatabaseManager, user_id: int, lang: str, page: int) -> None:
    PAGE_SIZE = 5
    favs = await db.get_favorites(user_id)
    if not favs:
        await query.edit_message_text(
            f"{t('favorites_title', lang)}\n\n{t('favorites_empty', lang)}",
            parse_mode="Markdown",
            reply_markup=Keyboards.close(lang),
        )
        return

    total_pages = max(1, (len(favs) + PAGE_SIZE - 1) // PAGE_SIZE)
    page = max(0, min(page, total_pages - 1))
    slice_ = favs[page * PAGE_SIZE: (page + 1) * PAGE_SIZE]

    lines = [t("favorites_title", lang), ""]
    for i, fav in enumerate(slice_, start=page * PAGE_SIZE + 1):
        emoji = "💬" if fav["question_type"] == "truth" else "💪"
        lines.append(f"{i}. {emoji} _{fav['question_text'][:120]}_")
        lines.append(f"   📂 {fav['category'].title()}")
        lines.append("")

    lines.append(f"_Page {page + 1}/{total_pages}_")

    await query.edit_message_text(
        "\n".join(lines),
        parse_mode="Markdown",
        reply_markup=Keyboards.favorites_nav(page, total_pages, lang),
    )


async def handle_favorites_callback(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    db: DatabaseManager,
) -> None:
    """Handle fav:* callback data."""
    query = update.callback_query
    await query.answer()
    user = update.effective_user
    lang = await _get_user_language(db, user.id)

    parts = query.data.split(":")
    action = parts[1]

    if action == "page":
        page = int(parts[2])
        await _show_favorites(query, db, user.id, lang, page)
    elif action == "remove":
        question_id = parts[2]
        await db.remove_favorite(user.id, question_id)
        await query.answer(t("favorite_removed", lang))
        await _show_favorites(query, db, user.id, lang, page=0)
