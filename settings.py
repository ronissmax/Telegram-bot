"""
Settings handlers for the Truth or Dare Bot.
Handles language selection, anonymous mode toggle, and adults category.
"""

from __future__ import annotations

import logging

from telegram import Update
from telegram.ext import ContextTypes

from config import SUPPORTED_LANGUAGES
from database.db_manager import DatabaseManager
from localization import t
from utils.keyboards import Keyboards

logger = logging.getLogger(__name__)


async def _get_lang(db: DatabaseManager, user_id: int) -> str:
    row = await db.get_user(user_id)
    return row["language"] if row else "en"


async def handle_settings_callback(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    db: DatabaseManager,
) -> None:
    """Handle settings:* callback data."""
    query = update.callback_query
    await query.answer()

    user = update.effective_user
    lang = await _get_lang(db, user.id)
    user_row = await db.get_user(user.id)

    parts = query.data.split(":", 1)
    action = parts[1] if len(parts) > 1 else ""

    if action == "language":
        await query.edit_message_text(
            t("select_language", lang),
            parse_mode="Markdown",
            reply_markup=Keyboards.language_select(lang),
        )

    elif action == "toggle_anon":
        current = bool(user_row["is_anonymous"]) if user_row else False
        new_val = not current
        await db.set_anonymous(user.id, new_val)
        if new_val:
            await query.answer(t("anonymous_enabled", lang), show_alert=True)
        else:
            await query.answer(t("anonymous_disabled", lang), show_alert=True)

        # Refresh settings page
        user_row = await db.get_user(user.id)
        anon = bool(user_row["is_anonymous"])
        adults = bool(user_row["adults_verified"])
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


async def handle_language_callback(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    db: DatabaseManager,
) -> None:
    """Handle lang:<code> callback data."""
    query = update.callback_query
    user = update.effective_user

    new_lang = query.data.split(":")[1]

    if new_lang not in SUPPORTED_LANGUAGES:
        await query.answer("❌ Unsupported language.", show_alert=True)
        return

    await db.set_language(user.id, new_lang)
    await query.answer(t("language_changed", new_lang, language=new_lang.upper()), show_alert=True)

    # Show updated settings page in the new language
    user_row = await db.get_user(user.id)
    anon = bool(user_row["is_anonymous"]) if user_row else False
    adults = bool(user_row["adults_verified"]) if user_row else False
    lang_label = "English" if new_lang == "en" else "हिन्दी"
    anon_label = "ON" if anon else "OFF"
    adults_label = "ON" if adults else "OFF"
    text = (
        f"{t('settings_title', new_lang)}\n\n"
        + t("settings_body", new_lang, language=lang_label, anonymous=anon_label, adults_enabled=adults_label)
    )
    await query.edit_message_text(
        text,
        parse_mode="Markdown",
        reply_markup=Keyboards.settings(anon, adults, new_lang),
    )
