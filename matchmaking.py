"""
Matchmaking handlers — create private games, random matchmaking,
and joining via game code for the Truth or Dare Bot.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Optional

from telegram import Update
from telegram.ext import ContextTypes

from config import CATEGORIES, MATCHMAKING_TIMEOUT, ADULTS_CATEGORY_NAME
from database.db_manager import DatabaseManager
from game.game_manager import GameManager
from localization import t
from utils.keyboards import Keyboards
from utils.messages import display_name
from utils.rate_limiter import RateLimiter

logger = logging.getLogger(__name__)


async def _get_lang(db: DatabaseManager, user_id: int) -> str:
    row = await db.get_user(user_id)
    return row["language"] if row else "en"


# ─── Play Menu ────────────────────────────────────────────────────────────────

async def handle_play_callback(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    db: DatabaseManager,
    game_manager: GameManager,
    rate_limiter: RateLimiter,
) -> None:
    """Handle play:* callback data (create, join, random)."""
    query = update.callback_query
    await query.answer()
    user = update.effective_user
    lang = await _get_lang(db, user.id)

    if await db.is_banned(user.id):
        await query.edit_message_text(t("banned", lang))
        return

    # Check if already in a game
    if game_manager.is_in_game(user.id):
        await query.answer("⚠️ You are already in a game!", show_alert=True)
        return

    parts = query.data.split(":", 1)
    action = parts[1] if len(parts) > 1 else ""

    if action == "menu":
        await query.edit_message_text(
            t("play_menu", lang),
            parse_mode="Markdown",
            reply_markup=Keyboards.play_menu(lang),
        )
    elif action == "create":
        user_row = await db.get_user(user.id)
        show_adults = bool(user_row and user_row["adults_verified"])
        await query.edit_message_text(
            t("select_category", lang),
            parse_mode="Markdown",
            reply_markup=Keyboards.category_select("create", lang, show_adults=show_adults),
        )
    elif action == "random":
        user_row = await db.get_user(user.id)
        show_adults = bool(user_row and user_row["adults_verified"])
        await query.edit_message_text(
            t("select_category", lang),
            parse_mode="Markdown",
            reply_markup=Keyboards.category_select("random", lang, show_adults=show_adults),
        )
    elif action == "join":
        context.user_data["awaiting_game_code"] = True
        await query.edit_message_text(
            t("enter_game_code", lang),
            parse_mode="Markdown",
        )


# ─── Category Selection ───────────────────────────────────────────────────────

async def handle_category_callback(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    db: DatabaseManager,
    game_manager: GameManager,
) -> None:
    """Handle category:<action>:<category> callback data."""
    query = update.callback_query
    await query.answer()
    user = update.effective_user
    lang = await _get_lang(db, user.id)

    parts = query.data.split(":")  # ['category', 'create'/'random', 'friends']
    if len(parts) < 3:
        return
    action = parts[1]
    category = parts[2].lower()

    # Adults gate
    if category == ADULTS_CATEGORY_NAME:
        user_row = await db.get_user(user.id)
        if not (user_row and user_row["adults_verified"]):
            context.user_data["pending_adults_action"] = action
            await query.edit_message_text(
                t("adults_warning", lang),
                parse_mode="Markdown",
                reply_markup=Keyboards.adults_confirm(lang),
            )
            return

    context.user_data["selected_category"] = category
    context.user_data["category_action"] = action

    if action == "create":
        await _create_private_game(query, context, db, game_manager, user, category, lang)
    elif action == "random":
        await _join_random_queue(query, context, db, game_manager, user, category, lang)


async def handle_adults_callback(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    db: DatabaseManager,
    game_manager: GameManager,
) -> None:
    """Handle adults:confirm / adults:decline."""
    query = update.callback_query
    await query.answer()
    user = update.effective_user
    lang = await _get_lang(db, user.id)

    action = query.data.split(":")[1]

    if action == "confirm":
        await db.set_adults_verified(user.id, True)
        pending_action = context.user_data.pop("pending_adults_action", "create")
        await query.answer(t("age_confirmed", lang), show_alert=True)
        # Retry the original action with adults category
        context.user_data["selected_category"] = ADULTS_CATEGORY_NAME
        if pending_action == "create":
            await _create_private_game(
                query, context, db, game_manager, user, ADULTS_CATEGORY_NAME, lang
            )
        elif pending_action == "random":
            await _join_random_queue(
                query, context, db, game_manager, user, ADULTS_CATEGORY_NAME, lang
            )
    elif action == "decline":
        context.user_data.pop("pending_adults_action", None)
        await query.answer(t("age_declined", lang), show_alert=True)
        user_row = await db.get_user(user.id)
        show_adults = bool(user_row and user_row["adults_verified"])
        await query.edit_message_text(
            t("select_category", lang),
            parse_mode="Markdown",
            reply_markup=Keyboards.category_select("create", lang, show_adults=show_adults),
        )


# ─── Private Game (Create) ────────────────────────────────────────────────────

async def _create_private_game(
    query,
    context: ContextTypes.DEFAULT_TYPE,
    db: DatabaseManager,
    game_manager: GameManager,
    user,
    category: str,
    lang: str,
) -> None:
    """Create a private game and show the invite code."""
    code = game_manager.generate_code()

    await db.create_game(
        game_id=code,
        player1_id=user.id,
        category=category,
    )

    # Store for game-start tracking
    context.user_data["pending_game_code"] = code
    context.user_data["pending_game_category"] = category

    bot_username = context.bot.username
    invite_link = t("invite_link", lang, bot_username=bot_username, code=code)

    await query.edit_message_text(
        t("game_created", lang, code=code) + "\n\n" + invite_link,
        parse_mode="Markdown",
        reply_markup=Keyboards.confirm_cancel(
            confirm_data=f"game:cancel_wait",
            cancel_data="menu:main",
            language=lang,
        ),
    )
    logger.info("Private game %s created by user %d", code, user.id)


# ─── Join Game by Code ────────────────────────────────────────────────────────

async def _process_join_code(
    code: str,
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    db: DatabaseManager,
    game_manager: GameManager,
    user,
    lang: str,
) -> None:
    """
    Core join-by-code logic, shared between the text message handler
    (user typed a code) and the deep-link handler (/start join_<code>).
    Sends a reply to update.message in all cases.
    """
    game_row = await db.get_game(code)
    if not game_row:
        await update.message.reply_text(t("game_not_found", lang), parse_mode="Markdown")
        return

    if game_row["status"] != "waiting":
        msg = (
            t("game_already_started", lang)
            if game_row["status"] == "active"
            else t("game_not_found", lang)
        )
        await update.message.reply_text(msg, parse_mode="Markdown")
        return

    if game_row["player2_id"] is not None:
        await update.message.reply_text(t("game_full", lang), parse_mode="Markdown")
        return

    if game_row["player1_id"] == user.id:
        await update.message.reply_text(
            "❌ You cannot join your own game!", parse_mode="Markdown"
        )
        return

    if await db.are_blocked(user.id, game_row["player1_id"]):
        await update.message.reply_text(
            "❌ You cannot join this game.", parse_mode="Markdown"
        )
        return

    # Join the game in the database — join_game returns False if the game was
    # already claimed by another concurrent joiner between our pre-checks and now.
    joined = await db.join_game(code, user.id)
    if not joined:
        await update.message.reply_text(
            t("game_already_started", lang), parse_mode="Markdown"
        )
        return

    player1_row = await db.get_user(game_row["player1_id"])
    player2_row = await db.get_user(user.id)
    category = game_row["category"]
    cat_label = CATEGORIES.get(category, {}).get("label", category.title())

    p1_lang = player1_row["language"] if player1_row else "en"
    p2_lang = lang
    p1_anonymous = bool(player1_row and player1_row["is_anonymous"])
    p2_anonymous = bool(player2_row and player2_row["is_anonymous"])

    p1_name = display_name(
        player1_row["first_name"] if player1_row else "Player 1", None, p1_anonymous
    )
    p2_name = display_name(user.first_name, user.username, p2_anonymous)

    # Notify player 1
    await context.bot.send_message(
        chat_id=game_row["player1_id"],
        text=t("match_found", p1_lang, opponent=p2_name, category=cat_label),
        parse_mode="Markdown",
    )
    # Notify player 2
    await update.message.reply_text(
        t("match_found", p2_lang, opponent=p1_name, category=cat_label),
        parse_mode="Markdown",
    )

    # Create in-memory game and start turns
    game = game_manager.create_game(
        game_id=code,
        player1_id=game_row["player1_id"],
        player2_id=user.id,
        category=category,
        chat_id_p1=game_row["player1_id"],
        chat_id_p2=user.id,
    )

    await db.increment_stat(game_row["player1_id"], "games_played")
    await db.increment_stat(user.id, "games_played")

    from handlers.game import send_turn_to_both
    await send_turn_to_both(context, db, game_manager, game, p1_lang, p2_lang)


async def handle_text_game_code(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    db: DatabaseManager,
    game_manager: GameManager,
) -> bool:
    """
    Called from the main message handler.  Returns True if it consumed the
    message (i.e. the user was waiting to enter a game code).
    """
    if not context.user_data.get("awaiting_game_code"):
        return False

    context.user_data.pop("awaiting_game_code", None)
    context.user_data.pop("prefilled_code", None)  # clear any deep-link residue

    user = update.effective_user
    lang = await _get_lang(db, user.id)
    code = update.message.text.strip().upper()

    await _process_join_code(
        code=code,
        update=update,
        context=context,
        db=db,
        game_manager=game_manager,
        user=user,
        lang=lang,
    )
    return True


# ─── Random Matchmaking ───────────────────────────────────────────────────────

async def _join_random_queue(
    query,
    context: ContextTypes.DEFAULT_TYPE,
    db: DatabaseManager,
    game_manager: GameManager,
    user,
    category: str,
    lang: str,
) -> None:
    """Add user to matchmaking queue and try to pair them immediately."""
    user_row = await db.get_user(user.id)
    anonymous = bool(user_row and user_row["is_anonymous"])

    # Try to find an existing match first
    match = await db.find_match(user.id, category)

    if match:
        opponent_id = match["user_id"]
        # Remove both from queue
        await db.remove_from_queue(opponent_id)

        opponent_row = await db.get_user(opponent_id)
        opp_lang = opponent_row["language"] if opponent_row else "en"
        opp_anonymous = bool(match["is_anonymous"])

        p1_name = display_name(user.first_name, user.username, anonymous)
        p2_name = display_name(
            opponent_row["first_name"] if opponent_row else "Player",
            None,
            opp_anonymous,
        )
        cat_label = CATEGORIES.get(category, {}).get("label", category.title())

        # Create game
        code = game_manager.generate_code()
        await db.create_game(code, user.id, category)
        await db.join_game(code, opponent_id)

        game = game_manager.create_game(
            game_id=code,
            player1_id=user.id,
            player2_id=opponent_id,
            category=category,
            chat_id_p1=user.id,
            chat_id_p2=opponent_id,
        )

        await db.increment_stat(user.id, "games_played")
        await db.increment_stat(opponent_id, "games_played")

        # Notify both
        await query.edit_message_text(
            t("match_found", lang, opponent=p2_name, category=cat_label),
            parse_mode="Markdown",
        )
        await context.bot.send_message(
            chat_id=opponent_id,
            text=t("match_found", opp_lang, opponent=p1_name, category=cat_label),
            parse_mode="Markdown",
        )

        from handlers.game import send_turn_to_both
        await send_turn_to_both(context, db, game_manager, game, lang, opp_lang)
        return

    # No match — add to queue and wait
    await db.add_to_queue(user.id, category, anonymous)
    cat_label = CATEGORIES.get(category, {}).get("label", category.title())

    msg = await query.edit_message_text(
        t("searching_match", lang, category=cat_label),
        parse_mode="Markdown",
        reply_markup=Keyboards.confirm_cancel(
            confirm_data="play:cancel_search",
            cancel_data="play:cancel_search",
            language=lang,
        ),
    )

    # Poll for a match for up to MATCHMAKING_TIMEOUT seconds
    asyncio.create_task(
        _poll_for_match(context, db, game_manager, user.id, category, lang, anonymous)
    )


async def _poll_for_match(
    context: ContextTypes.DEFAULT_TYPE,
    db: DatabaseManager,
    game_manager: GameManager,
    user_id: int,
    category: str,
    lang: str,
    anonymous: bool,
) -> None:
    """Background task that polls for a random match."""
    elapsed = 0
    poll_interval = 3  # seconds

    while elapsed < MATCHMAKING_TIMEOUT:
        await asyncio.sleep(poll_interval)
        elapsed += poll_interval

        # Check if user cancelled or already started a game
        if not await db.is_in_queue(user_id):
            return
        if game_manager.is_in_game(user_id):
            return

        match = await db.find_match(user_id, category)
        if match:
            opponent_id = match["user_id"]
            await db.remove_from_queue(user_id)
            await db.remove_from_queue(opponent_id)

            user_row = await db.get_user(user_id)
            opponent_row = await db.get_user(opponent_id)
            opp_lang = opponent_row["language"] if opponent_row else "en"
            opp_anonymous = bool(match["is_anonymous"])

            p1_name = display_name(
                user_row["first_name"] if user_row else "Player", None, anonymous
            )
            p2_name = display_name(
                opponent_row["first_name"] if opponent_row else "Player", None, opp_anonymous
            )
            cat_label = CATEGORIES.get(category, {}).get("label", category.title())

            code = game_manager.generate_code()
            await db.create_game(code, user_id, category)
            await db.join_game(code, opponent_id)

            game = game_manager.create_game(
                game_id=code,
                player1_id=user_id,
                player2_id=opponent_id,
                category=category,
                chat_id_p1=user_id,
                chat_id_p2=opponent_id,
            )

            await db.increment_stat(user_id, "games_played")
            await db.increment_stat(opponent_id, "games_played")

            await context.bot.send_message(
                chat_id=user_id,
                text=t("match_found", lang, opponent=p2_name, category=cat_label),
                parse_mode="Markdown",
            )
            await context.bot.send_message(
                chat_id=opponent_id,
                text=t("match_found", opp_lang, opponent=p1_name, category=cat_label),
                parse_mode="Markdown",
            )

            from handlers.game import send_turn_to_both
            await send_turn_to_both(context, db, game_manager, game, lang, opp_lang)
            return

    # Timeout — remove from queue and notify user
    await db.remove_from_queue(user_id)
    try:
        await context.bot.send_message(
            chat_id=user_id,
            text=t("search_timeout", lang),
            parse_mode="Markdown",
            reply_markup=Keyboards.main_menu(lang),
        )
    except Exception as exc:
        logger.warning("Could not send timeout message to %d: %s", user_id, exc)


async def handle_cancel_search(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    db: DatabaseManager,
) -> None:
    """Handle play:cancel_search callback."""
    query = update.callback_query
    await query.answer()
    user = update.effective_user
    lang = await _get_lang(db, user.id)
    await db.remove_from_queue(user.id)
    await query.edit_message_text(
        t("search_cancelled", lang),
        parse_mode="Markdown",
        reply_markup=Keyboards.main_menu(lang),
    )
