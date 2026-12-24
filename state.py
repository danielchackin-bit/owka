import json
import os
from config import USERS_DIR

DEFAULT = {
    "excluded": [],
    "text": "",
    "confirmed": False,
    "running": False,
}


def _path(uid: int) -> str:
    return os.path.join(USERS_DIR, f"{uid}.json")


def load(uid: int) -> dict:
    p = _path(uid)
    if not os.path.exists(p):
        return DEFAULT.copy()
    with open(p, "r", encoding="utf-8") as f:
        data = json.load(f)
    for k, v in DEFAULT.items():
        data.setdefault(k, v)
    return data


def save(uid: int, data: dict) -> None:
    with open(_path(uid), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
