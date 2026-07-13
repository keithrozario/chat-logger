import os
import json
from typing import List, Dict, Any

DEFAULT_CONFIG_PATH = os.path.expanduser("~/.chatlog/config.json")

DEFAULT_CONFIG = {
    "auto_tmux": True,
    "auto_tmux_commands": ["claude", "agy", "agy-cli", "gemini-cli", "open-code"],
    "tmux_session_prefix": "chatlog"
}


def load_config() -> Dict[str, Any]:
    """Loads config from ~/.chatlog/config.json, creating it with defaults if missing."""
    os.makedirs(os.path.dirname(DEFAULT_CONFIG_PATH), exist_ok=True)
    
    if not os.path.exists(DEFAULT_CONFIG_PATH):
        try:
            with open(DEFAULT_CONFIG_PATH, "w", encoding="utf-8") as f:
                json.dump(DEFAULT_CONFIG, f, indent=4)
            return DEFAULT_CONFIG
        except Exception:
            return DEFAULT_CONFIG
            
    try:
        with open(DEFAULT_CONFIG_PATH, "r", encoding="utf-8") as f:
            user_config = json.load(f)
            # Merge with defaults to ensure all keys are present
            return {**DEFAULT_CONFIG, **user_config}
    except Exception:
        return DEFAULT_CONFIG
