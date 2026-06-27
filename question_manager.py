"""
Question Manager — loads questions from JSON packs and the database,
then serves them without repeating within a single game session.
"""

from __future__ import annotations

import json
import logging
import random
import uuid
from pathlib import Path
from typing import Optional, TYPE_CHECKING

if TYPE_CHECKING:
    from database.db_manager import DatabaseManager

from config import QUESTIONS_DIR, CATEGORIES

logger = logging.getLogger(__name__)

# ─── Sentinel value ───────────────────────────────────────────────────────────
_SENTINEL = object()


class Question:
    """Simple data class representing a single question."""

    __slots__ = ("id", "type", "category", "text", "language", "source")

    def __init__(
        self,
        id: str,
        q_type: str,
        category: str,
        text: str,
        language: str = "en",
        source: str = "json",
    ) -> None:
        self.id = id
        self.type = q_type
        self.category = category
        self.text = text
        self.language = language
        self.source = source

    def __repr__(self) -> str:
        return f"<Question id={self.id} type={self.type} cat={self.category}>"


class QuestionManager:
    """
    Manages loading, caching, and serving Truth or Dare questions.

    Questions are loaded from two sources:

    1. **JSON packs** — files under ``questions/<type>/<category>.json``
       (or ``questions/<category>.json`` for flat layouts).
    2. **Database** — admin-added questions stored in the ``questions`` table.

    Call ``load_json_questions()`` once at startup.  The DB questions are
    fetched on-demand per game request so that newly added questions are
    picked up without a restart.
    """

    def __init__(self, db: "DatabaseManager") -> None:
        self._db = db
        # Nested cache: {type: {category: [Question, ...]}}
        self._json_cache: dict[str, dict[str, list[Question]]] = {
            "truth": {},
            "dare": {},
        }
        self._loaded = False

    # ─── Loading ──────────────────────────────────────────────────────────────

    def load_json_questions(self) -> None:
        """
        Walk the questions directory and load all JSON files into the cache.

        Supported layouts
        -----------------
        1. ``questions/truths/<category>.json``  (list of strings)
        2. ``questions/dares/<category>.json``   (list of strings)
        3. ``questions/<category>.json``          (dict with 'truths'/'dares' keys)
        4. Single flat file ``questions/<type>_<category>.json``
        """
        if not QUESTIONS_DIR.exists():
            logger.warning("Questions directory not found: %s", QUESTIONS_DIR)
            return

        loaded_count = 0

        # Layout 1 & 2: subdirectories named 'truths' / 'dares'
        for q_type in ("truth", "dare"):
            subdir = QUESTIONS_DIR / f"{q_type}s"
            if subdir.is_dir():
                for json_file in subdir.glob("*.json"):
                    category = json_file.stem.lower()
                    count = self._load_file(json_file, q_type, category)
                    loaded_count += count

        # Layout 3: combined files per category {category}.json
        for json_file in QUESTIONS_DIR.glob("*.json"):
            category = json_file.stem.lower()
            try:
                with open(json_file, encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict):
                    for key in ("truth", "truths"):
                        if key in data:
                            count = self._load_list(data[key], "truth", category)
                            loaded_count += count
                    for key in ("dare", "dares"):
                        if key in data:
                            count = self._load_list(data[key], "dare", category)
                            loaded_count += count
                elif isinstance(data, list):
                    # Guess type from filename (truth_* / dare_*)
                    if json_file.stem.startswith("truth"):
                        loaded_count += self._load_list(data, "truth", category)
                    elif json_file.stem.startswith("dare"):
                        loaded_count += self._load_list(data, "dare", category)
            except (json.JSONDecodeError, OSError) as exc:
                logger.error("Failed to load %s: %s", json_file, exc)

        self._loaded = True
        logger.info("Loaded %d questions from JSON packs", loaded_count)

    def _load_file(self, path: Path, q_type: str, category: str) -> int:
        """Load a single JSON file (list of strings) into cache."""
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, list):
                return self._load_list(data, q_type, category)
            elif isinstance(data, dict):
                # Support {"questions": [...]} format
                items = data.get("questions", data.get("items", []))
                return self._load_list(items, q_type, category)
        except (json.JSONDecodeError, OSError) as exc:
            logger.error("Failed to load %s: %s", path, exc)
        return 0

    def _load_list(
        self,
        items: list,
        q_type: str,
        category: str,
    ) -> int:
        """Parse a list of question strings/dicts and add them to the cache."""
        count = 0
        for item in items:
            if isinstance(item, str):
                text = item.strip()
                lang = "en"
            elif isinstance(item, dict):
                text = item.get("text", "").strip()
                lang = item.get("language", "en")
            else:
                continue
            if not text:
                continue
            q = Question(
                id=f"json:{q_type}:{category}:{count}:{hash(text) & 0xFFFFFF}",
                q_type=q_type,
                category=category,
                text=text,
                language=lang,
                source="json",
            )
            self._json_cache.setdefault(q_type, {}).setdefault(category, []).append(q)
            count += 1
        return count

    def import_pack(self, file_path: str | Path) -> int:
        """
        Import a question pack from a JSON file at runtime without restarting.

        The file must follow one of the supported layouts (see ``load_json_questions``).
        Returns the number of questions imported.
        """
        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"Pack file not found: {path}")
        # Determine type and category from filename
        stem = path.stem.lower()
        if stem.startswith("truth"):
            q_type = "truth"
            category = stem.replace("truth_", "").replace("truths_", "")
        elif stem.startswith("dare"):
            q_type = "dare"
            category = stem.replace("dare_", "").replace("dares_", "")
        else:
            q_type = "truth"  # fallback; caller may also use structured dict
            category = stem
        count = self._load_file(path, q_type, category)
        logger.info("Imported %d questions from pack %s", count, path)
        return count

    # ─── Serving ──────────────────────────────────────────────────────────────

    async def get_question(
        self,
        q_type: str,
        category: str,
        used_ids: set[str],
        language: str = "en",
    ) -> Optional[Question]:
        """
        Return a random question of *q_type* for *category* that has NOT
        been used in the current game (tracked by *used_ids*).

        Draws from JSON cache first, then from DB questions.  Returns None
        if no unseen question is available.
        """
        pool: list[Question] = []

        # 1. JSON cache
        json_pool = self._json_cache.get(q_type, {}).get(category, [])
        pool.extend(json_pool)

        # 2. Database questions (language filtering is done via JSON packs /
        #    category naming; DB questions are served for all UI languages)
        db_rows = await self._db.get_questions(q_type, category)
        for row in db_rows:
            q = Question(
                id=f"db:{row['id']}",
                q_type=q_type,
                category=category,
                text=row["text"],
                language=row["language"],
                source="db",
            )
            pool.append(q)

        # Filter out already-used questions
        available = [q for q in pool if q.id not in used_ids]

        if not available:
            # All questions exhausted; reset (allow repeats) rather than failing
            logger.info(
                "All %d %s/%s questions used — resetting pool", len(pool), q_type, category
            )
            available = pool

        if not available:
            return None

        return random.choice(available)

    def count_json_questions(self, q_type: str, category: str) -> int:
        """Return the number of cached JSON questions for a type/category."""
        return len(self._json_cache.get(q_type, {}).get(category, []))

    def total_json_questions(self) -> int:
        """Return the total number of cached JSON questions."""
        return sum(
            len(qs)
            for cat_dict in self._json_cache.values()
            for qs in cat_dict.values()
        )
