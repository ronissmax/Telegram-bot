"""
Inline keyboard factory for the Truth or Dare Bot.
All keyboards are built here for consistency and easy maintenance.
"""

from __future__ import annotations

from telegram import InlineKeyboardButton, InlineKeyboardMarkup

from config import CATEGORIES, MAX_SKIP_PER_GAME
from localization import t


class Keyboards:
    """Static factory methods that return InlineKeyboardMarkup objects."""

    # ─── Main Menu ────────────────────────────────────────────────────────────

    @staticmethod
    def main_menu(language: str = "en") -> InlineKeyboardMarkup:
        return InlineKeyboardMarkup([
            [
                InlineKeyboardButton(t("btn_play", language), callback_data="menu:play"),
                InlineKeyboardButton(t("btn_stats", language), callback_data="menu:stats"),
            ],
            [
                InlineKeyboardButton(t("btn_favorites", language), callback_data="menu:favorites"),
                InlineKeyboardButton(t("btn_leaderboard", language), callback_data="menu:leaderboard"),
            ],
            [
                InlineKeyboardButton(t("btn_settings", language), callback_data="menu:settings"),
                InlineKeyboardButton(t("btn_help", language), callback_data="menu:help"),
            ],
        ])

    # ─── Play Menu ────────────────────────────────────────────────────────────

    @staticmethod
    def play_menu(language: str = "en") -> InlineKeyboardMarkup:
        return InlineKeyboardMarkup([
            [
                InlineKeyboardButton(t("btn_create_game", language), callback_data="play:create"),
                InlineKeyboardButton(t("btn_join_game", language), callback_data="play:join"),
            ],
            [
                InlineKeyboardButton(t("btn_play_random", language), callback_data="play:random"),
            ],
            [
                InlineKeyboardButton(t("btn_back", language), callback_data="menu:main"),
            ],
        ])

    # ─── Category Selection ───────────────────────────────────────────────────

    @staticmethod
    def category_select(
        action: str,
        language: str = "en",
        show_adults: bool = True,
    ) -> InlineKeyboardMarkup:
        """
        Build a category grid keyboard.

        *action* is used as the prefix for callback_data, e.g. ``"create"`` →
        ``"category:create:friends"``.
        """
        buttons: list[list[InlineKeyboardButton]] = []
        row: list[InlineKeyboardButton] = []
        for key, meta in CATEGORIES.items():
            if key == "adults" and not show_adults:
                continue
            btn = InlineKeyboardButton(
                meta["label"],
                callback_data=f"category:{action}:{key}",
            )
            row.append(btn)
            if len(row) == 2:
                buttons.append(row)
                row = []
        if row:
            buttons.append(row)
        buttons.append([InlineKeyboardButton(t("btn_back", language), callback_data="play:menu")])
        return InlineKeyboardMarkup(buttons)

    # ─── Adults Confirmation ──────────────────────────────────────────────────

    @staticmethod
    def adults_confirm(language: str = "en") -> InlineKeyboardMarkup:
        return InlineKeyboardMarkup([
            [
                InlineKeyboardButton(t("btn_confirm_age", language), callback_data="adults:confirm"),
                InlineKeyboardButton(t("btn_decline_age", language), callback_data="adults:decline"),
            ],
        ])

    # ─── Game Turn ────────────────────────────────────────────────────────────

    @staticmethod
    def game_turn(language: str = "en") -> InlineKeyboardMarkup:
        return InlineKeyboardMarkup([
            [
                InlineKeyboardButton(t("btn_truth", language), callback_data="game:truth"),
                InlineKeyboardButton(t("btn_dare", language), callback_data="game:dare"),
            ],
            [
                InlineKeyboardButton(t("btn_end_game", language), callback_data="game:end"),
            ],
        ])

    @staticmethod
    def question_actions(
        skips_remaining: int,
        question_id: str,
        language: str = "en",
    ) -> InlineKeyboardMarkup:
        """Buttons shown after a question is displayed."""
        rows: list[list[InlineKeyboardButton]] = []
        action_row: list[InlineKeyboardButton] = []

        # Next Turn button
        action_row.append(
            InlineKeyboardButton(t("btn_next_turn", language), callback_data="game:next_turn")
        )

        # Skip button — only if skips remain
        if skips_remaining > 0:
            action_row.append(
                InlineKeyboardButton(
                    t("btn_skip", language, remaining=skips_remaining),
                    callback_data="game:skip",
                )
            )
        rows.append(action_row)

        # Favorite + End row
        rows.append([
            InlineKeyboardButton(
                t("btn_add_favorite", language),
                callback_data=f"game:favorite:{question_id}",
            ),
            InlineKeyboardButton(t("btn_end_game", language), callback_data="game:end"),
        ])

        # Safety row
        rows.append([
            InlineKeyboardButton(t("btn_report", language), callback_data="safety:report"),
            InlineKeyboardButton(t("btn_block", language), callback_data="safety:block"),
        ])

        return InlineKeyboardMarkup(rows)

    # ─── Post-Game ────────────────────────────────────────────────────────────

    @staticmethod
    def post_game(language: str = "en") -> InlineKeyboardMarkup:
        return InlineKeyboardMarkup([
            [
                InlineKeyboardButton(t("btn_rematch", language), callback_data="game:rematch"),
                InlineKeyboardButton(t("btn_play", language), callback_data="menu:play"),
            ],
            [
                InlineKeyboardButton(t("btn_back", language), callback_data="menu:main"),
            ],
        ])

    @staticmethod
    def rematch_response(language: str = "en") -> InlineKeyboardMarkup:
        return InlineKeyboardMarkup([
            [
                InlineKeyboardButton(t("btn_accept_rematch", language), callback_data="rematch:accept"),
                InlineKeyboardButton(t("btn_decline_rematch", language), callback_data="rematch:decline"),
            ],
        ])

    # ─── Settings ─────────────────────────────────────────────────────────────

    @staticmethod
    def settings(
        anonymous: bool,
        adults_enabled: bool,
        language: str = "en",
    ) -> InlineKeyboardMarkup:
        anon_status = "ON" if anonymous else "OFF"
        return InlineKeyboardMarkup([
            [
                InlineKeyboardButton(
                    t("btn_change_language", language),
                    callback_data="settings:language",
                ),
            ],
            [
                InlineKeyboardButton(
                    t("btn_toggle_anonymous", language, status=anon_status),
                    callback_data="settings:toggle_anon",
                ),
            ],
            [
                InlineKeyboardButton(t("btn_back", language), callback_data="menu:main"),
            ],
        ])

    @staticmethod
    def language_select(language: str = "en") -> InlineKeyboardMarkup:
        return InlineKeyboardMarkup([
            [
                InlineKeyboardButton("🇬🇧 English", callback_data="lang:en"),
                InlineKeyboardButton("🇮🇳 हिन्दी", callback_data="lang:hi"),
            ],
            [
                InlineKeyboardButton(t("btn_back", language), callback_data="menu:settings"),
            ],
        ])

    # ─── Favorites ────────────────────────────────────────────────────────────

    @staticmethod
    def favorites_item(question_id: str, language: str = "en") -> InlineKeyboardMarkup:
        return InlineKeyboardMarkup([
            [
                InlineKeyboardButton(
                    "💔 Remove",
                    callback_data=f"fav:remove:{question_id}",
                ),
            ],
        ])

    @staticmethod
    def favorites_nav(
        page: int,
        total_pages: int,
        language: str = "en",
    ) -> InlineKeyboardMarkup:
        nav: list[InlineKeyboardButton] = []
        if page > 0:
            nav.append(InlineKeyboardButton("⬅️ Prev", callback_data=f"fav:page:{page - 1}"))
        if page < total_pages - 1:
            nav.append(InlineKeyboardButton("➡️ Next", callback_data=f"fav:page:{page + 1}"))
        rows: list[list[InlineKeyboardButton]] = []
        if nav:
            rows.append(nav)
        rows.append([InlineKeyboardButton(t("btn_back", language), callback_data="menu:main")])
        return InlineKeyboardMarkup(rows)

    # ─── Admin ────────────────────────────────────────────────────────────────

    @staticmethod
    def admin_panel(language: str = "en") -> InlineKeyboardMarkup:
        return InlineKeyboardMarkup([
            [
                InlineKeyboardButton(t("btn_admin_add_truth", language), callback_data="admin:add_truth"),
                InlineKeyboardButton(t("btn_admin_add_dare", language), callback_data="admin:add_dare"),
            ],
            [
                InlineKeyboardButton(t("btn_admin_del_question", language), callback_data="admin:del_q"),
                InlineKeyboardButton(t("btn_admin_edit_question", language), callback_data="admin:edit_q"),
            ],
            [
                InlineKeyboardButton(t("btn_admin_broadcast", language), callback_data="admin:broadcast"),
                InlineKeyboardButton(t("btn_admin_view_reports", language), callback_data="admin:reports"),
            ],
            [
                InlineKeyboardButton(t("btn_admin_ban_user", language), callback_data="admin:ban"),
                InlineKeyboardButton(t("btn_admin_unban_user", language), callback_data="admin:unban"),
            ],
            [
                InlineKeyboardButton(t("btn_admin_stats", language), callback_data="admin:stats"),
            ],
        ])

    @staticmethod
    def admin_category_select(action: str, language: str = "en") -> InlineKeyboardMarkup:
        buttons: list[list[InlineKeyboardButton]] = []
        row: list[InlineKeyboardButton] = []
        for key, meta in CATEGORIES.items():
            btn = InlineKeyboardButton(
                meta["label"],
                callback_data=f"admin_cat:{action}:{key}",
            )
            row.append(btn)
            if len(row) == 2:
                buttons.append(row)
                row = []
        if row:
            buttons.append(row)
        buttons.append([InlineKeyboardButton(t("btn_cancel", language), callback_data="admin:panel")])
        return InlineKeyboardMarkup(buttons)

    @staticmethod
    def admin_broadcast_confirm(language: str = "en") -> InlineKeyboardMarkup:
        return InlineKeyboardMarkup([
            [
                InlineKeyboardButton(t("btn_confirm", language), callback_data="admin:broadcast_confirm"),
                InlineKeyboardButton(t("btn_cancel", language), callback_data="admin:panel"),
            ],
        ])

    # ─── Safety ───────────────────────────────────────────────────────────────

    @staticmethod
    def confirm_cancel(
        confirm_data: str,
        cancel_data: str = "menu:main",
        language: str = "en",
    ) -> InlineKeyboardMarkup:
        return InlineKeyboardMarkup([
            [
                InlineKeyboardButton(t("btn_confirm", language), callback_data=confirm_data),
                InlineKeyboardButton(t("btn_cancel", language), callback_data=cancel_data),
            ],
        ])

    @staticmethod
    def close(language: str = "en") -> InlineKeyboardMarkup:
        return InlineKeyboardMarkup([
            [InlineKeyboardButton(t("btn_close", language), callback_data="menu:close")],
        ])
