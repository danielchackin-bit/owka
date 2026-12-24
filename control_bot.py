import asyncio
from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.types import (
    Message, CallbackQuery,
    InlineKeyboardMarkup, InlineKeyboardButton,
    BufferedInputFile,
)
from config import BOT_TOKEN, ADMIN_IDS, GITHUB_URL
import state
import userbot

bot = Bot(BOT_TOKEN)
dp = Dispatcher()
user_mode = {}

CREATOR = "@Arhederia"


def allowed(uid: int) -> bool:
    return uid in ADMIN_IDS


def main_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔗 Подключить аккаунт (QR)", callback_data="connect")],
        [
            InlineKeyboardButton(text="✏️ Задать текст", callback_data="set_text"),
            InlineKeyboardButton(text="🔢 Общее кол-во", callback_data="set_count"),
        ],
        [
            InlineKeyboardButton(text="🎯 Точечные лимиты", callback_data="perchat_menu"),
            InlineKeyboardButton(text="🚫 Исключения", callback_data="excl_menu"),
        ],
        [
            InlineKeyboardButton(text="🔥 Приоритетный чат", callback_data="priority_menu"),
            InlineKeyboardButton(text="⏱ Задержки", callback_data="set_delays"),
        ],
        [InlineKeyboardButton(text="🚀 Подтвердить и запустить", callback_data="confirm")],
        [InlineKeyboardButton(text="🛑 СТОП", callback_data="stop")],
        [InlineKeyboardButton(text="📖 Исходный код", url=GITHUB_URL)],
    ])


def panel_text(st: dict) -> str:
    status = "🟢" if st.get("running") else "⚪"
    confirmed = "🟢 да" if st["confirmed"] else "🔴 нет"
    perchat = len(st.get("per_chat", {}))
    pr = f"{st['priority_chat']} → {st['priority_count']}" if st.get("priority_chat") else "—"
    return (
        f"{status} <b>ПАНЕЛЬ РАССЫЛКИ</b>\n\n"
        f"📝 <b>Текст:</b>\n<blockquote>{st['text'][:80] or '—'}</blockquote>\n"
        f"🔥 <b>Приоритетный чат:</b> <code>{pr}</code>\n"
        f"🔢 <b>Общее кол-во на чат:</b> <code>{st['count']}</code>\n"
        f"🎯 <b>Точечных лимитов:</b> <code>{perchat}</code>\n"
        f"⚡ <b>Пауза между сообщ.:</b> <code>{st['delay']} с</code>\n"
        f"🌙 <b>Пауза между чатами:</b> <code>{st['chat_delay']} с</code>\n"
        f"🚫 <b>Исключений:</b> <code>{len(st['excluded'])}</code>\n"
        f"✅ <b>Подтверждено:</b> {confirmed}\n\n"
        f"👑 <b>Создательница:</b> {CREATOR}"
    )


@dp.message(Command("start"))
async def start(m: Message):
    if not allowed(m.from_user.id):
        await m.answer("⛔ Нет доступа.")
        return
    st = state.load(m.from_user.id)
    msg = await m.answer("⏳ Загрузка...")
    await asyncio.sleep(0.4)
    await msg.edit_text(panel_text(st), reply_markup=main_kb(), parse_mode="HTML")


@dp.callback_query(F.data == "stop")
async def stop(cb: CallbackQuery):
    if not allowed(cb.from_user.id):
        return
    st = state.load(cb.from_user.id)
    st["stop_flag"] = True
    st["running"] = False
    state.save(cb.from_user.id, st)
    await cb.answer("🛑 Остановка...")
    await cb.message.answer("🛑 Команда стоп принята. Рассылка остановится после текущего сообщения.")


@dp.callback_query(F.data == "priority_menu")
async def priority_menu(cb: CallbackQuery):
    if not allowed(cb.from_user.id):
        return
    st = state.load(cb.from_user.id)
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✏️ Задать приоритетный чат и лимит", callback_data="priority_set")],
        [InlineKeyboardButton(text="🗑 Очистить приоритет", callback_data="priority_clear")],
        [InlineKeyboardButton(text="⬅️ Назад", callback_data="back")],
    ])
    cur = f"{st['priority_chat']} → {st['priority_count']}" if st.get("priority_chat") else "—"
    await cb.message.edit_text(
        f"🔥 <b>Приоритетный чат</b>\n\nСейчас: <code>{cur}</code>\n\n"
        f"Сообщения в него пойдут первыми. Остальные чаты — потом.",
        reply_markup=kb,
        parse_mode="HTML",
    )


@dp.callback_query(F.data == "priority_set")
async def priority_set(cb: CallbackQuery):
    if not allowed(cb.from_user.id):
        return
    user_mode[cb.from_user.id] = "priority"
    await cb.message.answer(
        "🔥 Пришли: <code>ссылка или @username число</code>\nНапример: <code>t.me/chat 500</code>",
        parse_mode="HTML",
    )


@dp.callback_query(F.data == "priority_clear")
async def priority_clear(cb: CallbackQuery):
    if not allowed(cb.from_user.id):
        return
    st = state.load(cb.from_user.id)
    st["priority_chat"] = ""
    st["priority_count"] = 0
    state.save(cb.from_user.id, st)
    await cb.answer("🗑 Приоритет очищен")
    await priority_menu(cb)


@dp.callback_query(F.data == "connect")
async def connect(cb: CallbackQuery):
    if not allowed(cb.from_user.id):
        return
    uid = cb.from_user.id
    await cb.message.edit_text("⏳ Генерирую QR-код...")

    async def on_qr(png):
        await cb.message.answer_photo(
            BufferedInputFile(png, filename="qr.png"),
            caption="📲 Отсканируй QR: Настройки → Устройства → Подключить устройство",
        )

    async def on_success():
        await cb.message.answer("✅ Аккаунт подключён.")

    async def on_error(e):
        await cb.message.answer(f"❌ Ошибка: {e}")

    asyncio.create_task(userbot.qr_login_flow(uid, on_qr, on_success, on_error))


@dp.callback_query(F.data == "set_text")
async def set_text(cb: CallbackQuery):
    if not allowed(cb.from_user.id):
        return
    user_mode[cb.from_user.id] = "text"
    await cb.message.answer("✏️ Пришли текст рассылки.")


@dp.callback_query(F.data == "set_count")
async def set_count(cb: CallbackQuery):
    if not allowed(cb.from_user.id):
        return
    user_mode[cb.from_user.id] = "count"
    await cb.message.answer("🔢 Сколько сообщений отправлять в каждый чат по умолчанию?")


@dp.callback_query(F.data == "perchat_menu")
async def perchat_menu(cb: CallbackQuery):
    if not allowed(cb.from_user.id):
        return
    st = state.load(cb.from_user.id)
    rows = [[InlineKeyboardButton(text="➕ Добавить лимит", callback_data="perchat_add")]]
    for i, (chat, cnt) in enumerate(st.get("per_chat", {}).items()):
        rows.append([InlineKeyboardButton(text=f"❌ {chat} → {cnt}", callback_data=f"perchat_del:{i}")])
    rows.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="back")])
    text = (
        f"🎯 <b>Точечные лимиты</b>\n\n"
        + ("\n".join(f"• <code>{k}</code> → <b>{v}</b>" for k, v in st.get("per_chat", {}).items()) if st.get("per_chat") else "—")
    )
    await cb.message.edit_text(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=rows), parse_mode="HTML")


@dp.callback_query(F.data == "perchat_add")
async def perchat_add(cb: CallbackQuery):
    if not allowed(cb.from_user.id):
        return
    user_mode[cb.from_user.id] = "perchat"
    await cb.message.answer("🎯 Пришли: <code>ссылка или @username число</code>\nНапример: <code>t.me/chat 1000</code>", parse_mode="HTML")


@dp.callback_query(F.data.startswith("perchat_del:"))
async def perchat_del(cb: CallbackQuery):
    if not allowed(cb.from_user.id):
        return
    i = int(cb.data.split(":")[1])
    st = state.load(cb.from_user.id)
    items = list(st.get("per_chat", {}).items())
    if 0 <= i < len(items):
        k, _ = items[i]
        st["per_chat"].pop(k, None)
        state.save(cb.from_user.id, st)
    await perchat_menu(cb)


@dp.callback_query(F.data == "set_delays")
async def set_delays(cb: CallbackQuery):
    if not allowed(cb.from_user.id):
        return
    user_mode[cb.from_user.id] = "delays"
    await cb.message.answer("⏱ Пришли задержки через пробел: <code>пауза_сообщ пауза_чат</code>\nНапример: <code>1.5 5</code>", parse_mode="HTML")


@dp.callback_query(F.data == "excl_menu")
async def excl_menu(cb: CallbackQuery):
    if not allowed(cb.from_user.id):
        return
    st = state.load(cb.from_user.id)
    rows = [[InlineKeyboardButton(text="➕ Добавить исключение", callback_data="excl_add")]]
    for i, e in enumerate(st["excluded"]):
        rows.append([InlineKeyboardButton(text=f"❌ Удалить: {e}", callback_data=f"excl_del:{i}")])
    rows.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="back")])
    text = (
        f"🚫 <b>Исключения</b> (сюда НЕ рассылаем): <code>{len(st['excluded'])}</code>\n\n"
        + ("\n".join(f"• {e}" for e in st["excluded"]) if st["excluded"] else "—")
    )
    await cb.message.edit_text(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=rows), parse_mode="HTML")


@dp.callback_query(F.data == "excl_add")
async def excl_add(cb: CallbackQuery):
    if not allowed(cb.from_user.id):
        return
    user_mode[cb.from_user.id] = "exclude"
    await cb.message.answer("🔗 Пришли ссылку t.me/..., @username или числовой id.")


@dp.callback_query(F.data.startswith("excl_del:"))
async def excl_del(cb: CallbackQuery):
    if not allowed(cb.from_user.id):
        return
    i = int(cb.data.split(":")[1])
    st = state.load(cb.from_user.id)
    if 0 <= i < len(st["excluded"]):
        st["excluded"].pop(i)
        state.save(cb.from_user.id, st)
    await excl_menu(cb)


@dp.callback_query(F.data == "back")
async def back(cb: CallbackQuery):
    if not allowed(cb.from_user.id):
        return
    st = state.load(cb.from_user.id)
    await cb.message.edit_text(panel_text(st), reply_markup=main_kb(), parse_mode="HTML")


@dp.callback_query(F.data == "confirm")
async def confirm(cb: CallbackQuery):
    if not allowed(cb.from_user.id):
        return
    st = state.load(cb.from_user.id)
    if not st["text"]:
        await cb.message.answer("⚠️ Сначала задай текст.")
        return
    st["confirmed"] = True
    state.save(cb.from_user.id, st)
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🚀 Запустить рассылку", callback_data="run")],
        [InlineKeyboardButton(text="⬅️ Назад", callback_data="back")],
    ])
    perchat_lines = "\n".join(f"• <code>{k}</code> → <b>{v}</b>" for k, v in st.get("per_chat", {}).items()) or "—"
    pr = f"{st['priority_chat']} → {st['priority_count']}" if st.get("priority_chat") else "—"
    await cb.message.edit_text(
        f"✅ <b>Подтверждение</b>\n\n"
        f"📝 <b>Текст:</b>\n<blockquote>{st['text']}</blockquote>\n"
        f"🔥 <b>Приоритетный чат:</b> <code>{pr}</code>\n"
        f"🔢 <b>Общее кол-во:</b> <code>{st['count']}</code>\n"
        f"🎯 <b>Точечные лимиты:</b>\n{perchat_lines}\n"
        f"🚫 <b>Исключения:</b> <code>{', '.join(st['excluded']) if st['excluded'] else '—'}</code>\n\n"
        f"🚀 Запускаем?",
        reply_markup=kb,
        parse_mode="HTML",
    )


@dp.callback_query(F.data == "run")
async def run(cb: CallbackQuery):
    if not allowed(cb.from_user.id):
        return
    uid = cb.from_user.id
    st = state.load(uid)
    st["running"] = True
    st["stop_flag"] = False
    state.save(uid, st)
    await cb.message.edit_text("🚀 <b>Рассылка запущена...</b>", parse_mode="HTML")

    async def progress(name, ok):
        await bot.send_message(uid, name)

    async def done(sent, failed, err):
        st2 = state.load(uid)
        st2["running"] = False
        st2["confirmed"] = False
        st2["stop_flag"] = False
        state.save(uid, st2)
        msg = f"🏁 <b>Готово!</b>\n\n✅ Отправлено: <b>{sent}</b>\n❌ Ошибок: <b>{failed}</b>"
        if err:
            msg = f"🛑 {err}"
        await bot.send_message(uid, msg, parse_mode="HTML")

    async def stop_check():
        s = state.load(uid)
        return bool(s.get("stop_flag"))

    async def runner():
        try:
            await userbot.broadcast(
                uid, st["text"], st["excluded"], st.get("excluded_ids", []),
                st.get("per_chat", {}), st["count"],
                st["delay"], st["chat_delay"],
                st.get("priority_chat", ""), int(st.get("priority_count", 0)),
                progress, done,
                stop_check=stop_check
            )
        except Exception as e:
            await done(0, 0, str(e))

    asyncio.create_task(runner())


@dp.message()
async def handle_text(m: Message):
    if not allowed(m.from_user.id):
        return
    mode = user_mode.get(m.from_user.id)
    if mode == "text":
        st = state.load(m.from_user.id)
        st["text"] = m.text
        state.save(m.from_user.id, st)
        user_mode[m.from_user.id] = None
        await m.answer("✅ Текст сохранён.\n\n" + panel_text(st), reply_markup=main_kb(), parse_mode="HTML")
    elif mode == "count":
        st = state.load(m.from_user.id)
        try:
            st["count"] = max(1, int(m.text.strip()))
        except Exception:
            await m.answer("⚠️ Введи число.")
            return
        state.save(m.from_user.id, st)
        user_mode[m.from_user.id] = None
        await m.answer(f"✅ Общее кол-во на чат: <b>{st['count']}</b>\n\n" + panel_text(st), reply_markup=main_kb(), parse_mode="HTML")
    elif mode == "perchat":
        st = state.load(m.from_user.id)
        try:
            ref, cnt = m.text.strip().rsplit(" ", 1)
            cnt = int(cnt)
        except Exception:
            await m.answer("⚠️ Формат: <code>t.me/chat 1000</code>", parse_mode="HTML")
            return
        st.setdefault("per_chat", {})[ref] = cnt
        state.save(m.from_user.id, st)
        user_mode[m.from_user.id] = None
        await m.answer(f"✅ Лимит для <code>{ref}</code>: <b>{cnt}</b>\n\n" + panel_text(st), reply_markup=main_kb(), parse_mode="HTML")
    elif mode == "priority":
        st = state.load(m.from_user.id)
        try:
            ref, cnt = m.text.strip().rsplit(" ", 1)
            cnt = int(cnt)
        except Exception:
            await m.answer("⚠️ Формат: <code>t.me/chat 500</code>", parse_mode="HTML")
            return
        st["priority_chat"] = ref
        st["priority_count"] = cnt
        state.save(m.from_user.id, st)
        user_mode[m.from_user.id] = None
        await m.answer(f"✅ Приоритет: <code>{ref}</code> → <b>{cnt}</b>\n\n" + panel_text(st), reply_markup=main_kb(), parse_mode="HTML")
    elif mode == "delays":
        st = state.load(m.from_user.id)
        try:
            parts = m.text.strip().replace(",", ".").split()
            st["delay"] = max(0.1, float(parts[0]))
            st["chat_delay"] = max(0.1, float(parts[1]))
        except Exception:
            await m.answer("⚠️ Введи два числа, например: 1.5 5")
            return
        state.save(m.from_user.id, st)
        user_mode[m.from_user.id] = None
        await m.answer("✅ Задержки сохранены.\n\n" + panel_text(st), reply_markup=main_kb(), parse_mode="HTML")
    elif mode == "exclude":
        st = state.load(m.from_user.id)
        v = m.text.strip()
        if v not in st["excluded"]:
            st["excluded"].append(v)
            rid = await userbot.resolve_single(m.from_user.id, v)
            if rid and rid not in st.get("excluded_ids", []):
                st.setdefault("excluded_ids", []).append(rid)
            state.save(m.from_user.id, st)
        user_mode[m.from_user.id] = None
        rid = await userbot.resolve_single(m.from_user.id, v)
        if rid:
            note = f"✅ id найден: <code>{rid}</code>"
        else:
            note = "⚠️ id не найден сейчас — будет сверка по @username/названию при запуске"
        await m.answer(
            f"🚫 В исключения: <code>{v}</code>\n{note}\n\n" + panel_text(st),
            reply_markup=main_kb(),
            parse_mode="HTML",
        )
