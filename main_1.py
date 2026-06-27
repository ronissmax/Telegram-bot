"""
Entry point for the Truth or Dare Telegram Bot.

Run with:
    python main.py

Requires the BOT_TOKEN environment variable (or .env file).
"""

from __future__ import annotations

import asyncio
import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from telegram import Update
from telegram.ext import (
    Application,
    ApplicationBuilder,
    CallbackQueryHandler,
    CommandHandler,
    MessageHandler,
    filters,
)

from config import (
    BOT_TOKEN,
    CLEANUP_INTERVAL,
    LOG_FILE,
    LOG_LEVEL,
    WEBHOOK_PORT,
    WEBHOOK_SECRET,
    WEBHOOK_URL,
)
from database.db_manager import DatabaseManager
from game.game_manager import GameManager
from game.question_manager import QuestionManager
from utils.cleanup import cleanup_inactive_games, cleanup_stale_queue
from utils.rate_limiter import RateLimiter

# ─── Import handlers ─────────────────────────────────────────────────────────
from handlers.start import (
    start,
    help_command,
    stats_command,
    handle_menu_callback,
    handle_favorites_callback,
)
from handlers.matchmaking import (
    handle_play_callback,
    handle_category_callback,
    handle_adults_callback,
    handle_text_game_code,
    handle_cancel_search,
)
from handlers.game import handle_game_callback, handle_rematch_callback
from handlers.settings import handle_settings_callback, handle_language_callback
from handlers.safety import handle_safety_callback, handle_report_reason_text
from handlers.admin import (
    admin_command,
    handle_admin_callback,
    handle_admin_category_callback,
    handle_admin_text_input,
)

# ─── Logging setup ────────────────────────────────────────────────────────────

def setup_logging() -> None:
    log_level = getattr(logging, LOG_LEVEL.upper(), logging.INFO)
    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    root_logger = logging.getLogger()
    root_logger.setLevel(log_level)

    # Console handler
    console = logging.StreamHandler(sys.stdout)
    console.setFormatter(formatter)
    root_logger.addHandler(console)

    # Rotating file handler
    file_handler = RotatingFileHandler(
        LOG_FILE, maxBytes=5 * 1024 * 1024, backupCount=3, encoding="utf-8"
    )
    file_handler.setFormatter(formatter)
    root_logger.addHandler(file_handler)

    # Silence noisy libraries
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("telegram").setLevel(logging.WARNING)
    logging.getLogger("apscheduler").setLevel(logging.WARNING)


logger = logging.getLogger(__name__)


# ─── Dependency container ────────────────────────────────────────────────────

class BotDependencies:
    """Holds shared singleton instances passed into every handler."""

    def __init__(self) -> None:
        self.db = DatabaseManager()
        self.game_manager = GameManager()
        self.question_manager = QuestionManager(self.db)
        self.rate_limiter = RateLimiter()
        self.scheduler = AsyncIOScheduler(timezone="UTC")


deps = BotDependencies()


# ─── Handler wrappers ─────────────────────────────────────────────────────────
# python-telegram-bot v20+ passes context objects, but we inject our deps
# via closures / partial application to keep handlers testable.

async def _start(update: Update, context) -> None:
    await start(update, context, deps.db, deps.game_manager, deps.rate_limiter)

async def _help(update: Update, context) -> None:
    await help_command(update, context, deps.db)

async def _stats(update: Update, context) -> None:
    await stats_command(update, context, deps.db)

async def _admin(update: Update, context) -> None:
    await admin_command(update, context, deps.db, deps.game_manager)

async def _cancel(update: Update, context) -> None:
    """Cancel any pending user_data state and return to main menu."""
    from localization import t
    from utils.keyboards import Keyboards
    user = update.effective_user
    if not user:
        return
    context.user_data.clear()
    lang = "en"
    try:
        row = await deps.db.get_user(user.id)
        if row:
            lang = row["language"]
    except Exception:
        pass
    await update.message.reply_text(
        t("main_menu", lang),
        parse_mode="Markdown",
        reply_markup=Keyboards.main_menu(lang),
    )

# ─── Unified message handler ──────────────────────────────────────────────────

async def _on_text_message(update: Update, context) -> None:
    """
    Catch-all text message handler.  Routes to specialised handlers in
    priority order: admin input → report reason → game code.
    """
    user = update.effective_user
    if not user:
        return

    # Ban check
    if await deps.db.is_banned(user.id):
        return

    # Rate limit
    from localization import t
    wait = deps.rate_limiter.check(user.id)
    if wait:
        await update.message.reply_text(t("rate_limited", "en", seconds=int(wait)))
        return

    # Admin text input
    if await handle_admin_text_input(
        update, context, deps.db, deps.game_manager, deps.question_manager
    ):
        return

    # Safety — report reason
    if await handle_report_reason_text(update, context, deps.db, deps.game_manager):
        return

    # Matchmaking — game code entry
    if await handle_text_game_code(update, context, deps.db, deps.game_manager):
        return


# ─── Unified callback query handler ──────────────────────────────────────────

async def _on_callback(update: Update, context) -> None:
    """Route all callback queries to the appropriate handler."""
    query = update.callback_query
    if not query or not query.data:
        return

    user = update.effective_user
    if not user:
        return

    # Ban check
    if await deps.db.is_banned(user.id):
        await query.answer("🚫 You are banned.", show_alert=True)
        return

    # Rate limit
    wait = deps.rate_limiter.check(user.id)
    if wait:
        from localization import t
        await query.answer(t("rate_limited", "en", seconds=int(wait)), show_alert=True)
        return

    data: str = query.data

    try:
        if data.startswith("menu:"):
            await handle_menu_callback(
                update, context, deps.db, deps.game_manager, deps.rate_limiter
            )
        elif data.startswith("play:"):
            if data == "play:cancel_search":
                await handle_cancel_search(update, context, deps.db)
            else:
                await handle_play_callback(
                    update, context, deps.db, deps.game_manager, deps.rate_limiter
                )
        elif data.startswith("category:"):
            await handle_category_callback(update, context, deps.db, deps.game_manager)
        elif data.startswith("adults:"):
            await handle_adults_callback(update, context, deps.db, deps.game_manager)
        elif data.startswith("game:"):
            await handle_game_callback(
                update, context, deps.db, deps.game_manager, deps.question_manager
            )
        elif data.startswith("rematch:"):
            await handle_rematch_callback(update, context, deps.db, deps.game_manager)
        elif data.startswith("settings:"):
            await handle_settings_callback(update, context, deps.db)
        elif data.startswith("lang:"):
            await handle_language_callback(update, context, deps.db)
        elif data.startswith("safety:"):
            await handle_safety_callback(update, context, deps.db, deps.game_manager)
        elif data.startswith("fav:"):
            await handle_favorites_callback(update, context, deps.db)
        elif data.startswith("admin:"):
            await handle_admin_callback(
                update, context, deps.db, deps.game_manager, deps.question_manager
            )
        elif data.startswith("admin_cat:"):
            await handle_admin_category_callback(update, context, deps.db)
        else:
            logger.debug("Unhandled callback data: %s", data)

    except Exception as exc:
        logger.exception("Error handling callback %s: %s", data, exc)
        try:
            from localization import t
            await query.answer(t("error_generic", "en"), show_alert=True)
        except Exception:
            pass


# ─── Error handler ────────────────────────────────────────────────────────────

async def _on_error(update: object, context) -> None:
    logger.error("Unhandled exception: %s", context.error, exc_info=context.error)


# ─── Scheduled jobs ───────────────────────────────────────────────────────────

async def _scheduled_cleanup() -> None:
    await cleanup_inactive_games(deps.db, deps.game_manager)
    await cleanup_stale_queue(deps.db)
    deps.rate_limiter.cleanup()


# ─── Bot startup ──────────────────────────────────────────────────────────────

async def post_init(application: Application) -> None:
    """Called after the bot is initialised but before polling/webhook starts."""
    await deps.db.init()
    deps.question_manager.load_json_questions()
    logger.info(
        "Question manager ready — %d JSON questions loaded",
        deps.question_manager.total_json_questions(),
    )

    deps.scheduler.add_job(
        _scheduled_cleanup,
        trigger="interval",
        seconds=CLEANUP_INTERVAL,
        id="cleanup_job",
        replace_existing=True,
    )
    deps.scheduler.start()
    logger.info("Scheduler started (cleanup every %ds)", CLEANUP_INTERVAL)


async def post_shutdown(application: Application) -> None:
    """Called on graceful shutdown."""
    if deps.scheduler.running:
        deps.scheduler.shutdown(wait=False)
    logger.info("Bot shut down gracefully.")


# ─── Build Application ────────────────────────────────────────────────────────

def build_application() -> Application:
    if not BOT_TOKEN or BOT_TOKEN == "YOUR_BOT_TOKEN_HERE":
        logger.critical(
            "BOT_TOKEN is not set!  Create a .env file or set the environment variable."
        )
        sys.exit(1)

    app = (
        ApplicationBuilder()
        .token(BOT_TOKEN)
        .post_init(post_init)
        .post_shutdown(post_shutdown)
        .build()
    )

    # ── Command handlers ───────────────────────────────────────────────────
    app.add_handler(CommandHandler("start", _start))
    app.add_handler(CommandHandler("help", _help))
    app.add_handler(CommandHandler("stats", _stats))
    app.add_handler(CommandHandler("admin", _admin))
    app.add_handler(CommandHandler("cancel", _cancel))
    app.add_handler(CommandHandler("play", _start))  # /play redirects to start menu

    # ── Callback query handler (single router) ────────────────────────────
    app.add_handler(CallbackQueryHandler(_on_callback))

    # ── Text message handler ───────────────────────────────────────────────
    app.add_handler(
        MessageHandler(filters.TEXT & ~filters.COMMAND, _on_text_message)
    )

    # ── Error handler ──────────────────────────────────────────────────────
    app.add_error_handler(_on_error)

    return app


# ─── Main ─────────────────────────────────────────────────────────────────────

def main() -> None:
    setup_logging()
    logger.info("Starting Truth or Dare Bot…")

    app = build_application()

    if WEBHOOK_URL:
        # Webhook mode (production / VPS deployment)
        app.run_webhook(
            listen="0.0.0.0",
            port=WEBHOOK_PORT,
            secret_token=WEBHOOK_SECRET or None,
            webhook_url=WEBHOOK_URL,
        )
    else:
        # Long-polling mode (development / Pydroid / local)
        app.run_polling(
            allowed_updates=Update.ALL_TYPES,
            drop_pending_updates=True,
        )


if __name__ == "__main__":
    main()
