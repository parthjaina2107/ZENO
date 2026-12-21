"""
ZENO Memory Architecture
Provides dual-layer memory:
1. Short-Term Memory: Ephemeral multi-turn conversational context.
2. Long-Term Memory: Persistent disk-backed store for user preferences, facts, and custom aliases.
"""

import json
import logging
import os
import re
import tempfile
import time
from pathlib import Path
from typing import Dict, Any, List, Optional
from config import config
from user_paths import profile_update

logger = logging.getLogger("VoiceAgent.Memory")


class ZenoMemory:
    def __init__(self, storage_path: Optional[str] = None):
        self.storage_path = Path(storage_path or config.MEMORY_FILE)
        if (storage_path is None and not os.getenv("ZENO_DATA_DIR") and not os.getenv("MEMORY_FILE")
                and self.storage_path == config.DATA_DIR / "zeno_memory.json" and not self.storage_path.exists()):
            previous = config.BASE_DIR / "zeno_memory.json"
            if previous.is_file() and previous.resolve() != self.storage_path.resolve():
                from executor.file_publication import stage_new_file
                import shutil
                self.storage_path.parent.mkdir(parents=True, exist_ok=True)
                try:
                    with stage_new_file(self.storage_path) as staged:
                        shutil.copyfile(previous, staged)
                except FileExistsError:
                    pass  # Another process migrated the same profile.
        self.short_term_history: List[Dict[str, Any]] = []
        self.max_history_turns = 12
        self._load_long_term_memory()
        if not self.load_failed and not self.storage_path.exists():
            try:
                with profile_update(self.storage_path):
                    if self.storage_path.exists():
                        self._load_long_term_memory()
                    else:
                        self.load_failed = not self._save_long_term_memory()
            except OSError:
                self.load_failed = True

    def _load_long_term_memory(self):
        """Load persistent memory from JSON file if available."""
        current = {"facts": {}, "user_preferences": {}, "custom_aliases": {}}
        self.load_failed = False
        try:
            with open(self.storage_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if not isinstance(data, dict) or any(not isinstance(data.get(k, {}), dict) for k in current):
                raise ValueError("Invalid saved memory")
            current.update(data)
        except FileNotFoundError:
            pass
        except (ValueError, OSError, RecursionError) as exc:
            self.load_failed = True
            logger.warning("Could not load persistent memory (%s).", type(exc).__name__)
        self.long_term_data = current

    def _save_long_term_memory(self):
        """Persist long-term memory to disk atomically via temp file + os.replace."""
        if self.load_failed:
            return False
        tmp_path = None
        try:
            with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=self.storage_path.parent,
                                             prefix=".zeno-memory-", suffix=".tmp", delete=False) as f:
                tmp_path = Path(f.name)
                json.dump(self.long_term_data, f, indent=2, ensure_ascii=False)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp_path, self.storage_path)
            return True
        except Exception as e:
            logger.error(f"Failed to save persistent memory to {self.storage_path}: {e}")
            return False
        finally:
            if tmp_path is not None:
                try:
                    tmp_path.unlink(missing_ok=True)
                except OSError:
                    logger.warning("Could not remove a temporary memory file.")

    def review(self, data):
        """Review a single exact key from a freshly loaded local profile."""
        with profile_update(self.storage_path):
            self._load_long_term_memory()
            return self._review_current(data)

    def _review_current(self, data):
        from .companion import STYLES, PROFILES
        if self.load_failed:
            raise ValueError("Saved memory could not be read. Check your memory file.")
        categories = ("facts", "user_preferences")
        op = data.get("op", "list")
        if op != "list":
            category, key = data.get("category"), data.get("key")
            if category not in categories or not isinstance(key, str):
                raise ValueError("Choose a saved memory.")
            values = self.long_term_data[category]
            if key not in values or values[key] != data.get("previous"):
                raise ValueError("That entry changed. Reload saved memories.")
            if op == "delete":
                del values[key]
            elif op == "edit":
                value = data.get("value")
                if not isinstance(value, str) or not value.strip() or len(value) > 2000:
                    raise ValueError("Enter a value of up to 2,000 characters.")
                allowed = {"conversation_style": STYLES, "assistant_profile": PROFILES}.get(key)
                if category == "user_preferences" and allowed and value not in allowed:
                    raise ValueError("Choose one of " + ", ".join(sorted(allowed)) + ".")
                values[key] = value.strip()
            else:
                raise ValueError("Unknown memory action.")
            if not self._save_long_term_memory():
                values[key] = data["previous"]
                raise ValueError("Memory could not be saved. Check your data folder.")
        return [dict(category=c, key=k, value=v) for c in categories
                for k, v in self.long_term_data[c].items() if isinstance(v, str)]

    # === SHORT-TERM CONVERSATIONAL MEMORY ===

    def add_turn(self, role: str, text: str):
        """Record a single conversational turn ('user' or 'zeno')."""
        clean_text = text.strip()
        if not clean_text:
            return
        self.short_term_history.append({
            "role": role.lower(),
            "text": clean_text,
            "timestamp": time.time()
        })
        # Slide window if history exceeds max
        if len(self.short_term_history) > self.max_history_turns:
            self.short_term_history = self.short_term_history[-self.max_history_turns:]

    def get_recent_history(self, limit: int = 6) -> List[Dict[str, str]]:
        """Return the most recent dialogue turns formatted for LLM prompts."""
        recent = self.short_term_history[-limit:]
        return [{"role": item["role"], "text": item["text"]} for item in recent]

    def format_dialogue_context(self, limit: int = 6) -> str:
        """Format dialogue history into a prompt string."""
        turns = self.get_recent_history(limit)
        if not turns:
            return ""
        lines = []
        for t in turns:
            speaker = {"user": "User", "tool": "Observed execution result"}.get(t["role"], "ZENO")
            lines.append(f"{speaker}: {t['text']}")
        return "\n".join(lines)

    def clear_short_term(self):
        """Clear conversation history."""
        self.short_term_history.clear()

    # === LONG-TERM PERSISTENT MEMORY ===

    def remember_fact(self, key: str, value: str, category: str = "facts") -> str:
        """Save a key-value fact into long-term memory."""
        if not self.save_fact(key, value, category):
            return "I couldn't save that memory. Check your memory file."
        logger.info("Saved a memory entry.")
        return f"I've committed that to memory: {key} is {value}."

    def save_fact(self, key: str, value: str, category: str = "facts") -> bool:
        k = key.lower().strip().replace(" ", "_")
        if not k or not value.strip():
            return False
        try:
            with profile_update(self.storage_path):
                self._load_long_term_memory()
                if self.load_failed:
                    return False
                old = self.long_term_data.get(category, {})
                self.long_term_data[category] = {**old, k: value.strip()}
                if self._save_long_term_memory():
                    return True
                self.long_term_data[category] = old
        except OSError:
            logger.warning("Could not update saved memory.")
        return False

    def saved_values(self, category):
        """Read a complete snapshot without changing this session's history."""
        try:
            with profile_update(self.storage_path):
                self._load_long_term_memory()
                values = self.long_term_data.get(category)
                return dict(values) if isinstance(values, dict) else {}
        except OSError:
            return {}

    def recall_fact(self, key: str, category: str = "facts") -> Optional[str]:
        """Retrieve a specific fact by key."""
        k = key.lower().strip().replace(" ", "_")
        category_data = self.saved_values(category)
        return category_data.get(k)

    def forget_fact(self, key: str, category: str = "facts") -> bool:
        """Remove a fact from long-term memory."""
        k = key.lower().strip().replace(" ", "_")
        try:
            with profile_update(self.storage_path):
                self._load_long_term_memory()
                category_data = self.long_term_data.get(category, {})
                if k not in category_data:
                    return False
                previous = category_data.pop(k)
                if self._save_long_term_memory():
                    return True
                category_data[k] = previous
        except OSError:
            logger.warning("Could not remove saved memory.")
        return False

    def get_all_facts(self) -> Dict[str, Any]:
        """Return all stored memories."""
        return self.saved_values("facts")

    def format_memory_for_prompt(self) -> str:
        """Format persistent facts for injecting into LLM system prompt."""
        facts = self.get_all_facts()
        if not facts:
            return ""
        lines = [f"- {k.replace('_', ' ').capitalize()}: {v}" for k, v in facts.items()]
        return "User Personal Knowledge & Memories:\n" + "\n".join(lines)

    # === NATURAL LANGUAGE MEMORY PARSER ===

    def parse_memory_intent(self, text: str) -> Optional[Dict[str, Any]]:
        """
        Check if the user input is a direct memory instruction.
        Examples:
        - 'Remember that my favorite programming language is Python'
        - 'Remember my project path is C:\\Dev'
        - 'What is my favorite programming language?'
        - 'Forget my project path'
        - 'What do you remember about me?'
        """
        lowered = text.strip().lower()

        # 1. Listing all memories
        if any(lowered.startswith(p) for p in [
            "what do you remember", "list my memories", "show my memories",
            "what memories do you have", "what do you know about me"
        ]):
            facts = self.get_all_facts()
            if not facts:
                msg = "My memory is currently clear. You can ask me to remember anything by saying 'Remember that [thing] is [value]'."
            else:
                formatted = ", ".join([f"{k.replace('_', ' ')}: {v}" for k, v in facts.items()])
                msg = f"Here is what I remember about you: {formatted}."
            return {"action": "memory_list", "message": msg}

        # 2. Remembering a fact: "Remember that X is Y" or "Remember X is Y"
        remember_match = re.match(r"(?:please\s+)?remember\s+(?:that\s+)?(.+?)\s+(?:is|=|as)\s+(.+)", text.strip(), re.IGNORECASE)
        if remember_match:
            key = remember_match.group(1).strip()
            # Clean common filler prefixes
            key = re.sub(r"^(my|the)\s+", "", key, flags=re.IGNORECASE)
            val = remember_match.group(2).strip()
            msg = self.remember_fact(key, val)
            return {"action": "memory_store", "key": key, "value": val, "message": msg}

        # 3. Forgetting a fact: "Forget my X" or "Delete memory of X"
        forget_match = re.match(r"(?:please\s+)?(?:forget|delete\s+memory\s+of)\s+(?:that\s+)?(?:my\s+|the\s+)?(.+)", text.strip(), re.IGNORECASE)
        if forget_match:
            key = forget_match.group(1).strip().rstrip("?.!")
            success = self.forget_fact(key)
            if success:
                msg = f"I've removed {key} from my memory."
            else:
                msg = "I couldn't remove that exact entry. Review saved memories in desktop Preferences."
            return {"action": "memory_forget", "key": key, "message": msg}

        # 4. Recalling a specific fact: "What is my X?" or "What did I tell you about my X?"
        recall_match = re.match(r"(?:what\s+is\s+my|what's\s+my|do\s+you\s+remember\s+my|what\s+did\s+i\s+say\s+about\s+my)\s+(.+)", text.strip(), re.IGNORECASE)
        if recall_match:
            key = recall_match.group(1).strip().rstrip("?.!")
            val = self.recall_fact(key)
            if val:
                msg = f"According to my memory, your {key} is {val}."
                return {"action": "memory_recall", "key": key, "value": val, "message": msg}

        return None
