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
        sess = os.getenv("TG_SESSION", "").strip()
        if sess:
            try:
                _clients[uid] = TelegramClient(StringSession(sess), API_ID, API_HASH)
            except Exception:
                session_path = os.path.join(USERS_DIR, str(uid))
                _clients[uid] = TelegramClient(session_path, API_ID, API_HASH)
        else:
            session_path = os.path.join(USERS_DIR, str(uid))
            _clients[uid] = TelegramClient(session_path, API_ID, API_HASH)
    return _clients[uid]


async def qr_login_flow(uid, on_qr_bytes, on_success, on_error):
    client = get_client(uid)
    await client.connect()
    if await client.is_user_authorized():
        await on_success()
        return

    qr = await client.qr_login()
    while True:
        try:
            img = qrcode.make(qr.url)
            buf = BytesIO()
            img.save(buf, format="PNG")
            await on_qr_bytes(buf.getvalue())
            await qr.wait(timeout=30)
            await on_success()
            return
        except asyncio.TimeoutError:
            await qr.recreate()
        except Exception as e:
            await on_error(str(e))
            return


async def resolve_single(uid: int, value: str):
    """Возвращает числовой id или None."""
    client = get_client(uid)
    try:
        v = str(value).strip()
        if v.lstrip("-").isdigit():
            return int(v)
        ent = await client.get_entity(v)
        return ent.id
    except Exception:
        return None


async def broadcast(uid, text, excluded_values, excluded_ids_pre, per_chat, default_count, delay, chat_delay, progress_cb, done_cb):
    client = get_client(uid)
    if not await client.is_user_authorized():
        await done_cb(0, 0, "аккаунт не подключён")
        return

    # собираем все id исключений: сначала те, что уже сохранены, потом резолвим строки
    excluded_ids = set(excluded_ids_pre or [])
    for v in excluded_values:
        rid = await resolve_single(uid, v)
        if rid:
            excluded_ids.add(rid)

    # точечные лимиты -> id
    per_chat_ids = {}
    for ref, cnt in (per_chat or {}).items():
        rid = await resolve_single(uid, ref)
        if rid:
            per_chat_ids[rid] = int(cnt)

    total_sent = 0
    total_failed = 0

    dialogs = []
    async for dialog in client.iter_dialogs():
        if dialog.id in excluded_ids:
            continue
        if not (dialog.is_user or dialog.is_group):
            continue
        dialogs.append(dialog)

    for dialog in dialogs:
        cnt = per_chat_ids.get(dialog.id, default_count)
        sent_here = 0
        for _ in range(cnt):
            try:
                await client.send_message(dialog.id, text)
                total_sent += 1
                sent_here += 1
                await asyncio.sleep(delay)
            except Exception as e:
                total_failed += 1
                await progress_cb(f"🔴 {dialog.name}: {e}", False)
                break
        await progress_cb(f"🟢 {dialog.name}: {sent_here}/{cnt}", True)
        await asyncio.sleep(chat_delay)

    await done_cb(total_sent, total_failed, None)
