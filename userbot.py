import os
import asyncio
import qrcode
from io import BytesIO
from telethon import TelegramClient
from telethon.sessions import StringSession
from config import API_ID, API_HASH, USERS_DIR

_clients = {}

def get_client(uid: int) -> TelegramClient:
    if uid not in _clients:
        sess = os.getenv("TG_SESSION")
        if sess:
            _clients[uid] = TelegramClient(StringSession(sess), API_ID, API_HASH)
        else:
            session_path = os.path.join(USERS_DIR, str(uid))
            _clients[uid] = TelegramClient(session_path, API_ID, API_HASH)
    return _clients[uid]
