import os
import asyncio
import qrcode
from io import BytesIO
from telethon import TelegramClient
from telethon.sessions import StringSession
from config import API_ID, API_HASH, USERS_DIR

_clients = {}


async def get_client(uid: int) -> TelegramClient:
    if uid not in _clients:
        sess = os.getenv("TG_SESSION", "").strip()
        if sess:
            try:
                client = TelegramClient(StringSession(sess), API_ID, API_HASH)
            except Exception:
                session_path = os.path.join(USERS_DIR, str(uid))
                client = TelegramClient(session_path, API_ID, API_HASH)
        else:
            session_path = os.path.join(USERS_DIR, str(uid))
            client = TelegramClient(session_path, API_ID, API_HASH)
        await client.connect()
        _clients[uid] = client
    else:
        if not _clients[uid].is_connected():
            await _clients[uid].connect()
    return _clients[uid]


async def qr_login_flow(uid, on_qr_bytes, on_success, on_error):
    client = await get_client(uid)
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
    client = await get_client(uid)
    v = str(value).strip()
    # 1) числовой id
    if v.lstrip("-").isdigit():
        return int(v)
    # 2) убираем t.me/ и https://t.me/
    cleaned = v
    for prefix in ("https://t.me/", "http://t.me/", "t.me/"):
        if cleaned.startswith(prefix):
            cleaned = cleaned[len(prefix):]
    cleaned = cleaned.split("?")[0].split("/")[0].lstrip("@")
    # 3) пробуем entity
    for attempt in (v, cleaned, "@" + cleaned):
        try:
            ent = await client.get_entity(attempt)
            return ent.id
        except Exception:
            continue
    return None


async def broadcast(uid, text, excluded_values, excluded_ids_pre, per_chat,
                    default_count, delay, chat_delay,
                    priority_chat, priority_count,
                    progress_cb, done_cb):
    client = await get_client(uid)
    if not await client.is_user_authorized():
        await done_cb(0, 0, "аккаунт не подключён")
        return

    # ---- собираем исключения: и id, и строки для сверки по имени/юзернейму ----
    excluded_ids = set(excluded_ids_pre or [])
    excluded_strings = []
    for v in excluded_values:
        v_s = str(v).strip().lower()
        excluded_strings.append(v_s)
        rid = await resolve_single(uid, v)
        if rid:
            excluded_ids.add(rid)

    await progress_cb(f"🚫 Исключений id: {len(excluded_ids)}, строк: {len(excluded_strings)}", True)

    def is_excluded(dialog) -> bool:
        if dialog.id in excluded_ids:
            return True
        # сверка по username / названию
        try:
            ent = dialog.entity
            uname = (getattr(ent, "username", "") or "").lower()
            title = (getattr(ent, "title", "") or "").lower()
            first = (getattr(ent, "first_name", "") or "").lower()
            for s in excluded_strings:
                s_clean = s.replace("https://t.me/", "").replace("http://t.me/", "").replace("t.me/", "").lstrip("@").split("/")[0]
                if s_clean and (s_clean == uname or s_clean == title or s_clean == first):
                    return True
        except Exception:
            pass
        return False

    per_chat_ids = {}
    for ref, cnt in (per_chat or {}).items():
        rid = await resolve_single(uid, ref)
        if rid:
            per_chat_ids[rid] = int(cnt)

    total_sent = 0
    total_failed = 0

    # ---- 1. ПРИОРИТЕТНЫЙ ЧАТ (без пауз) ----
    priority_id = None
    if priority_chat and int(priority_count) > 0:
        priority_id = await resolve_single(uid, priority_chat)
        if priority_id:
            await progress_cb(f"🔥 Приоритет: {priority_chat} → {priority_count} сообщений без пауз", True)
            sent_here = 0
            for _ in range(int(priority_count)):
                try:
                    await client.send_message(priority_id, text)
                    total_sent += 1
                    sent_here += 1
                except Exception as e:
                    total_failed += 1
                    await progress_cb(f"🔴 Приоритет: {e}", False)
                    break
            await progress_cb(f"🟢 Приоритет готов: {sent_here}/{priority_count}", True)
        else:
            await progress_cb(f"⚠️ Не удалось найти приоритетный чат: {priority_chat}", False)

    # ---- 2. ОСТАЛЬНЫЕ ЧАТЫ ----
    dialogs = []
    async for dialog in client.iter_dialogs():
        if is_excluded(dialog):
            continue
        if priority_id is not None and dialog.id == priority_id:
            continue
        if not (dialog.is_user or dialog.is_group):
            continue
        dialogs.append(dialog)

    await progress_cb(f"📋 Чатов к рассылке: {len(dialogs)}", True)

    for dialog in dialogs:
        cnt = per_chat_ids.get(dialog.id, default_count)
        sent_here = 0
        for _ in range(int(cnt)):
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
