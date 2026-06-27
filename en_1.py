"""
English language strings for the Truth or Dare Bot.
"""

STRINGS: dict[str, str] = {
    # ── General ───────────────────────────────────────────────────────────────
    "welcome": (
        "🎮 *Welcome to Truth or Dare Bot, {name}!*\n\n"
        "Challenge your friends to an exciting game of Truth or Dare! 🔥\n\n"
        "Use the menu below to get started."
    ),
    "registered": "✅ You have been registered successfully! Welcome aboard!",
    "already_registered": "👋 Welcome back, *{name}*!",
    "error_generic": "❌ Something went wrong. Please try again.",
    "not_registered": "⚠️ Please start the bot first with /start.",
    "banned": "🚫 You have been banned from using this bot.",
    "rate_limited": "⏳ You are sending too many requests. Please wait {seconds} seconds.",

    # ── Main Menu ─────────────────────────────────────────────────────────────
    "main_menu": "🏠 *Main Menu*\n\nWhat would you like to do?",
    "btn_play": "🎮 Play",
    "btn_stats": "📊 My Stats",
    "btn_favorites": "❤️ Favorites",
    "btn_settings": "⚙️ Settings",
    "btn_help": "❓ Help",
    "btn_leaderboard": "🏆 Leaderboard",
    "btn_back": "🔙 Back",
    "btn_cancel": "❌ Cancel",
    "btn_confirm": "✅ Confirm",
    "btn_close": "✖️ Close",

    # ── Play Menu ─────────────────────────────────────────────────────────────
    "play_menu": "🎮 *Play Menu*\n\nHow do you want to play?",
    "btn_play_private": "🔒 Private Game",
    "btn_play_random": "🎲 Random Match",
    "btn_create_game": "➕ Create Game",
    "btn_join_game": "🔗 Join with Code",

    # ── Category Selection ────────────────────────────────────────────────────
    "select_category": "📂 *Select a Category*\n\nChoose the type of questions you want:",
    "category_selected": "✅ Category *{category}* selected!",
    "adults_warning": (
        "🔞 *Adults Category*\n\n"
        "This category contains content for adults only.\n\n"
        "• All content is legal and consensual.\n"
        "• No explicit sexual content.\n"
        "• No content involving minors.\n\n"
        "By continuing, you confirm that you are *18 years or older*."
    ),
    "btn_confirm_age": "✅ I am 18+ — Continue",
    "btn_decline_age": "❌ Cancel",
    "age_confirmed": "✅ Age confirmed. Adults category unlocked for this session.",
    "age_declined": "👍 No problem! Returning to category selection.",

    # ── Matchmaking ───────────────────────────────────────────────────────────
    "game_created": (
        "🎮 *Game Created!*\n\n"
        "📋 *Game Code:* `{code}`\n\n"
        "Share this code with your friend so they can join!\n"
        "The game will start as soon as they join."
    ),
    "enter_game_code": "🔗 *Join a Game*\n\nPlease enter the 6-character game code:",
    "game_not_found": "❌ Game not found. Please check the code and try again.",
    "game_full": "❌ This game is already full.",
    "game_already_started": "❌ This game has already started.",
    "searching_match": (
        "🔍 *Searching for a match...*\n\n"
        "Category: *{category}*\n\n"
        "⏳ Please wait. This may take up to 60 seconds.\n"
        "You will be notified when a match is found!"
    ),
    "btn_cancel_search": "❌ Cancel Search",
    "match_found": (
        "🎉 *Match Found!*\n\n"
        "You have been matched with *{opponent}*!\n"
        "Category: *{category}*\n\n"
        "Get ready to play! 🔥"
    ),
    "opponent_left_queue": "ℹ️ Your opponent left the queue. Still searching...",
    "search_cancelled": "🛑 Matchmaking cancelled. Returning to menu.",
    "search_timeout": "⏰ No match found in time. Please try again.",
    "anonymous_mode": "🕵️ You are playing in *Anonymous Mode*. Your identity is hidden.",
    "invite_link": "🔗 *Invite Link:*\nhttps://t.me/{bot_username}?start=join_{code}",

    # ── Game ──────────────────────────────────────────────────────────────────
    "game_starting": (
        "🎮 *Game Starting!*\n\n"
        "Players: *{player1}* vs *{player2}*\n"
        "Category: *{category}*\n\n"
        "🎲 Selecting the first player..."
    ),
    "game_turn": (
        "🎯 *{player}'s Turn!*\n\n"
        "What do you choose?"
    ),
    "btn_truth": "💬 Truth",
    "btn_dare": "💪 Dare",
    "btn_next_turn": "▶️ Next Turn",
    "btn_skip": "⏩ Skip ({remaining} left)",
    "btn_end_game": "🛑 End Game",
    "btn_rematch": "🔄 Rematch",
    "truth_question": (
        "💬 *TRUTH*\n\n"
        "_{question}_\n\n"
        "👤 *{player}* must answer honestly!"
    ),
    "dare_challenge": (
        "💪 *DARE*\n\n"
        "_{challenge}_\n\n"
        "🔥 *{player}* must complete this dare!"
    ),
    "skip_used": "⏩ Question skipped! ({remaining} skips left this game)",
    "no_skips_left": "❌ No skips left! You must answer or complete the dare.",
    "game_ended": (
        "🏁 *Game Over!*\n\n"
        "Thanks for playing, *{player1}* and *{player2}*!\n\n"
        "📊 *Game Stats:*\n"
        "• Turns played: {turns}\n"
        "• Duration: {duration}\n\n"
        "Want to play again?"
    ),
    "rematch_sent": "🔄 Rematch request sent to *{opponent}*!",
    "rematch_received": "🔄 *{player}* wants a rematch! Do you accept?",
    "btn_accept_rematch": "✅ Accept",
    "btn_decline_rematch": "❌ Decline",
    "rematch_accepted": "🎮 Rematch starting!",
    "rematch_declined": "❌ Rematch declined.",
    "opponent_left": "😔 *{player}* has left the game. Game over!",
    "game_inactive": "⏰ Game ended due to inactivity.",
    "no_questions_available": "❌ No questions available for this category. Please choose another.",

    # ── Statistics ────────────────────────────────────────────────────────────
    "stats_title": "📊 *Your Statistics*",
    "stats_body": (
        "👤 *{name}*\n\n"
        "🎮 Games Played: *{games_played}*\n"
        "✅ Games Completed: *{games_completed}*\n"
        "💬 Truths Answered: *{truths_answered}*\n"
        "💪 Dares Completed: *{dares_completed}*\n"
        "⏩ Questions Skipped: *{skips_used}*\n"
        "❤️ Favorite Questions: *{favorites_count}*\n"
        "📅 Member Since: *{member_since}*"
    ),

    # ── Leaderboard ───────────────────────────────────────────────────────────
    "leaderboard_title": "🏆 *Leaderboard — Top Players*",
    "leaderboard_entry": "{rank}. *{name}* — {games_played} games",
    "leaderboard_empty": "😢 No players yet. Be the first to play!",

    # ── Favorites ─────────────────────────────────────────────────────────────
    "favorites_title": "❤️ *Your Favorite Questions*",
    "favorites_empty": "📭 You have no favorite questions yet.\n\nAdd favorites during a game!",
    "btn_add_favorite": "❤️ Save to Favorites",
    "favorite_added": "❤️ Question saved to your favorites!",
    "favorite_removed": "💔 Question removed from favorites.",
    "favorite_already_exists": "⚠️ This question is already in your favorites.",

    # ── Settings ─────────────────────────────────────────────────────────────
    "settings_title": "⚙️ *Settings*",
    "settings_body": (
        "Customize your experience:\n\n"
        "🌐 Language: *{language}*\n"
        "🕵️ Anonymous Mode: *{anonymous}*\n"
        "🔞 Adults Category: *{adults_enabled}*"
    ),
    "btn_change_language": "🌐 Change Language",
    "btn_toggle_anonymous": "🕵️ Anonymous Mode: {status}",
    "language_changed": "✅ Language changed to *{language}*.",
    "anonymous_enabled": "🕵️ Anonymous mode *enabled*. Your name won't be shared.",
    "anonymous_disabled": "👤 Anonymous mode *disabled*. Your name will be shared.",
    "select_language": "🌐 *Select Language*\n\nChoose your preferred language:",

    # ── Help ──────────────────────────────────────────────────────────────────
    "help_title": "❓ *Help & Commands*",
    "help_body": (
        "Here's how to use the bot:\n\n"
        "🎮 *Playing*\n"
        "• Tap *Play* to start a game\n"
        "• Choose a category of questions\n"
        "• Play privately or find a random match\n"
        "• Invite friends using a game code\n\n"
        "🎯 *During the Game*\n"
        "• Choose *Truth* or *Dare* on your turn\n"
        "• Use *Skip* if you don't want to answer (limited!)\n"
        "• Use *Next Turn* after completing a question\n"
        "• Use *End Game* to stop at any time\n\n"
        "⚙️ *Other Features*\n"
        "• View your stats and leaderboard\n"
        "• Save favorite questions\n"
        "• Report or block players\n"
        "• Change language in Settings\n\n"
        "📞 *Commands*\n"
        "/start — Main menu\n"
        "/play — Start a game\n"
        "/stats — View your stats\n"
        "/help — This message\n"
        "/cancel — Cancel current action"
    ),

    # ── Safety ────────────────────────────────────────────────────────────────
    "btn_report": "🚨 Report Player",
    "btn_block": "🚫 Block Player",
    "report_sent": "✅ Report submitted. Our admins will review it shortly.",
    "blocked_player": "🚫 *{name}* has been blocked. You won't be matched together again.",
    "unblocked_player": "✅ *{name}* has been unblocked.",
    "report_reason_prompt": (
        "🚨 *Report Player*\n\n"
        "Why are you reporting *{name}*?\n"
        "Please provide a brief reason:"
    ),
    "already_blocked": "⚠️ This player is already blocked.",
    "cannot_block_self": "❌ You cannot block yourself.",

    # ── Admin ─────────────────────────────────────────────────────────────────
    "admin_panel": "🛠️ *Admin Panel*",
    "admin_body": (
        "Welcome, admin *{name}*!\n\n"
        "📊 *Bot Stats:*\n"
        "👥 Total Users: *{total_users}*\n"
        "🎮 Active Games: *{active_games}*\n"
        "📝 Total Questions: *{total_questions}*\n"
        "🚫 Banned Users: *{banned_users}*"
    ),
    "btn_admin_add_truth": "➕ Add Truth",
    "btn_admin_add_dare": "➕ Add Dare",
    "btn_admin_del_question": "🗑️ Delete Question",
    "btn_admin_edit_question": "✏️ Edit Question",
    "btn_admin_broadcast": "📢 Broadcast",
    "btn_admin_ban_user": "🚫 Ban User",
    "btn_admin_unban_user": "✅ Unban User",
    "btn_admin_view_reports": "📋 View Reports",
    "btn_admin_stats": "📊 Global Stats",
    "admin_prompt_truth": (
        "➕ *Add Truth Question*\n\n"
        "Category: *{category}*\n\n"
        "Send the truth question text:"
    ),
    "admin_prompt_dare": (
        "➕ *Add Dare Challenge*\n\n"
        "Category: *{category}*\n\n"
        "Send the dare challenge text:"
    ),
    "admin_question_added": "✅ Question added successfully! (ID: {question_id})",
    "admin_question_deleted": "🗑️ Question (ID: {question_id}) deleted.",
    "admin_prompt_question_id": "🔢 Send the question ID to delete or edit:",
    "admin_prompt_edit_text": "✏️ Send the new text for question ID *{question_id}*:",
    "admin_question_edited": "✅ Question ID *{question_id}* updated.",
    "admin_prompt_broadcast": (
        "📢 *Broadcast Message*\n\n"
        "Send the message you want to broadcast to all users:"
    ),
    "admin_broadcast_confirm": (
        "📢 *Confirm Broadcast*\n\n"
        "This will send the following message to *{count}* users:\n\n"
        "{message}\n\n"
        "Are you sure?"
    ),
    "admin_broadcast_sent": "✅ Broadcast sent to *{count}* users.",
    "admin_prompt_ban": "🚫 Send the user ID to ban:",
    "admin_user_banned": "✅ User *{user_id}* has been banned.",
    "admin_user_unbanned": "✅ User *{user_id}* has been unbanned.",
    "admin_user_not_found": "❌ User not found.",
    "admin_select_category": "📂 Select a category for the question:",
    "not_admin": "❌ You do not have admin privileges.",
    "reports_title": "📋 *Pending Reports*",
    "reports_empty": "✅ No pending reports.",
    "report_entry": "#{id} | Reporter: {reporter_id} | Target: {target_id}\n_{reason}_",
}
