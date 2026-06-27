"""
Configuration module for the Telegram Truth or Dare Bot.
Loads settings from environment variables or .env file.
"""

import os
from pathlib import Path
from dotenv import load_dotenv

# Load .env file if present
load_dotenv()

# ─── Paths ────────────────────────────────────────────────────────────────────
BASE_DIR = Path(__file__).parent
QUESTIONS_DIR = BASE_DIR / "questions"
DATABASE_PATH = BASE_DIR / "data" / "bot.db"
LOG_DIR = BASE_DIR / "logs"

# Ensure required directories exist
DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
LOG_DIR.mkdir(parents=True, exist_ok=True)

# ─── Bot Settings ─────────────────────────────────────────────────────────────
BOT_TOKEN: str = os.getenv("BOT_TOKEN", "YOUR_BOT_TOKEN_HERE")
BOT_USERNAME: str = os.getenv("BOT_USERNAME", "TruthOrDareBot")

# ─── Admin Settings ───────────────────────────────────────────────────────────
# Comma-separated list of admin Telegram user IDs
_admin_ids_raw: str = os.getenv("ADMIN_IDS", "")
ADMIN_IDS: list[int] = [
    int(uid.strip()) for uid in _admin_ids_raw.split(",") if uid.strip().isdigit()
]

# ─── Game Settings ────────────────────────────────────────────────────────────
MAX_SKIP_PER_GAME: int = int(os.getenv("MAX_SKIP_PER_GAME", "3"))
GAME_INACTIVITY_TIMEOUT: int = int(os.getenv("GAME_INACTIVITY_TIMEOUT", "1800"))  # seconds
MATCHMAKING_TIMEOUT: int = int(os.getenv("MATCHMAKING_TIMEOUT", "60"))  # seconds
GAME_CODE_LENGTH: int = int(os.getenv("GAME_CODE_LENGTH", "6"))
MAX_TURNS_PER_GAME: int = int(os.getenv("MAX_TURNS_PER_GAME", "50"))
CLEANUP_INTERVAL: int = int(os.getenv("CLEANUP_INTERVAL", "300"))  # seconds

# ─── Rate Limiting ────────────────────────────────────────────────────────────
RATE_LIMIT_MESSAGES: int = int(os.getenv("RATE_LIMIT_MESSAGES", "10"))
RATE_LIMIT_WINDOW: int = int(os.getenv("RATE_LIMIT_WINDOW", "10"))  # seconds

# ─── Adults Category ──────────────────────────────────────────────────────────
ADULTS_MIN_AGE: int = 18
ADULTS_CATEGORY_NAME: str = "adults"

# ─── Question Categories ──────────────────────────────────────────────────────
CATEGORIES: dict[str, dict] = {
    "friends":  {"label": "👫 Friends",   "emoji": "👫", "adult": False},
    "couples":  {"label": "💑 Couples",   "emoji": "💑", "adult": False},
    "party":    {"label": "🎉 Party",     "emoji": "🎉", "adult": False},
    "funny":    {"label": "😂 Funny",     "emoji": "😂", "adult": False},
    "romantic": {"label": "🌹 Romantic",  "emoji": "🌹", "adult": False},
    "easy":     {"label": "🟢 Easy",      "emoji": "🟢", "adult": False},
    "medium":   {"label": "🟡 Medium",    "emoji": "🟡", "adult": False},
    "hard":     {"label": "🔴 Hard",      "emoji": "🔴", "adult": False},
    "extreme":  {"label": "💀 Extreme",   "emoji": "💀", "adult": False},
    "hindi":    {"label": "🇮🇳 Hindi",    "emoji": "🇮🇳", "adult": False},
    "english":  {"label": "🇬🇧 English",  "emoji": "🇬🇧", "adult": False},
    "adults":   {"label": "🔞 Adults",    "emoji": "🔞", "adult": True},
}

# ─── Default Language ─────────────────────────────────────────────────────────
DEFAULT_LANGUAGE: str = "en"
SUPPORTED_LANGUAGES: list[str] = ["en", "hi"]

# ─── Logging ──────────────────────────────────────────────────────────────────
LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")
LOG_FILE: Path = LOG_DIR / "bot.log"

# ─── Webhook (optional — leave empty for polling) ─────────────────────────────
WEBHOOK_URL: str = os.getenv("WEBHOOK_URL", "")
WEBHOOK_PORT: int = int(os.getenv("WEBHOOK_PORT", "8443"))
WEBHOOK_SECRET: str = os.getenv("WEBHOOK_SECRET", "")
