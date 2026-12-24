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


async def resolve_excluded(uid: int, values: list) -> list:
    client = get_client(uid)
    ids = set()
    for v in values:
        try:
            v2 = str(v).strip()
            if v2.lstrip("-").isdigit():
                ids.add(int(v2))
                continue
            ent = await client.get_entity(v2)
            ids.add(ent.id)
        except Exception:
            pass
    return list(ids)


async def broadcast(uid, text, excluded_values, progress_cb, done_cb):
    client = get_client(uid)
    if not await client.is_user_authorized():
        await done_cb(0, 0, "аккаунт не подключён")
        return

    excluded_ids = set(await resolve_excluded(uid, excluded_values))
    sent = 0
    failed = 0

    async for dialog in client.iter_dialogs():
        if dialog.id in excluded_ids:
            continue
        if not (dialog.is_user or dialog.is_group):
            continue
        try:
            await client.send_message(dialog.id, text)
            sent += 1
            await progress_cb(dialog.name, True)
            await asyncio.sleep(5)
        except Exception as e:
            failed += 1
            await progress_cb(f"{dialog.name}: {e}", False)
            await asyncio.sleep(3)

    await done_cb(sent, failed, None)
