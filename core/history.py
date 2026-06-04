import json
import os

_HISTORY_FILE = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "history.json"
)
MAX_HISTORY = 20


def load_history() -> list[str]:
    try:
        with open(_HISTORY_FILE, encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return []


def save_to_history(url: str) -> None:
    history = load_history()
    if url in history:
        history.remove(url)
    history.insert(0, url)
    with open(_HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(history[:MAX_HISTORY], f, ensure_ascii=False, indent=2)
