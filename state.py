import json
import os
import base64
import urllib.request
from config import USERS_DIR

GH_TOKEN = os.getenv("GH_TOKEN")
GH_REPO = os.getenv("GH_REPO")
GH_BRANCH = os.getenv("GH_BRANCH", "main")

DEFAULT = {
    "excluded": [],         # список строк, как ввёл юзер
    "excluded_ids": [],     # числовые id для быстрого фильтра
    "text": "",
    "count": 1,             # сколько сообщений в каждый чат
    "delay": 1.0,           # пауза между сообщениями (сек)
    "chat_delay": 2.0,      # пауза между чатами (сек)
    "confirmed": False,
    "running": False,
}


def _path(uid: int) -> str:
    return os.path.join(USERS_DIR, f"{uid}.json")


def _gh_get(path):
    if not (GH_TOKEN and GH_REPO):
        return None, None
    url = f"https://api.github.com/repos/{GH_REPO}/contents/{path}?ref={GH_BRANCH}"
    req = urllib.request.Request(url, headers={
        "Authorization": f"token {GH_TOKEN}",
        "Accept": "application/vnd.github+json",
    })
    try:
        with urllib.request.urlopen(req) as r:
            data = json.loads(r.read())
            return data.get("sha"), base64.b64decode(data["content"]).decode()
    except Exception:
        return None, None


def _gh_put(path, content, sha=None):
    if not (GH_TOKEN and GH_REPO):
        return
    url = f"https://api.github.com/repos/{GH_REPO}/contents/{path}"
    body = {
        "message": f"update {path}",
        "content": base64.b64encode(content.encode()).decode(),
        "branch": GH_BRANCH,
    }
    if sha:
        body["sha"] = sha
    req = urllib.request.Request(
        url, data=json.dumps(body).encode(),
        headers={
            "Authorization": f"token {GH_TOKEN}",
            "Accept": "application/vnd.github+json",
            "Content-Type": "application/json",
        }, method="PUT",
    )
    try:
        urllib.request.urlopen(req)
    except Exception:
        pass


def _gh_path(uid: int) -> str:
    return f"users/{uid}.json"


def load(uid: int) -> dict:
    if GH_TOKEN and GH_REPO:
        _, txt = _gh_get(_gh_path(uid))
        if txt:
            try:
                data = json.loads(txt)
                for k, v in DEFAULT.items():
                    data.setdefault(k, v)
                return data
            except Exception:
                pass

    p = _path(uid)
    if not os.path.exists(p):
        return DEFAULT.copy()
    with open(p, "r", encoding="utf-8") as f:
        data = json.load(f)
    for k, v in DEFAULT.items():
        data.setdefault(k, v)
    return data


def save(uid: int, data: dict) -> None:
    os.makedirs(USERS_DIR, exist_ok=True)
    txt = json.dumps(data, ensure_ascii=False, indent=2)
    with open(_path(uid), "w", encoding="utf-8") as f:
        f.write(txt)

    if GH_TOKEN and GH_REPO:
        sha, _ = _gh_get(_gh_path(uid))
        _gh_put(_gh_path(uid), txt, sha)
