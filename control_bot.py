import asyncio
from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.types import (
    Message,
    CallbackQuery,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
    BufferedInputFile,
)
from config import BOT_TOKEN, ADMIN_IDS, GITHUB_URL
import state
import userbot

bot = Bot(BOT_TOKEN)
dp = Dispatcher()
user_mode = {}


def allowed(uid: int) -> bool:
    return uid in ADMIN_IDS


def main_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔗 Подключить аккаунт (QR)", callback_data="connect")],
        [InlineKeyboardButton(text="✏️ Задать текст", callback_data="set_text")],
        [InlineKeyboardButton(text="🚫 Исключения", callback_data="excl_menu")],
        [InlineKeyboardButton(text="✅ Подтвердить и запустить", callback_data="confirm")],
        [InlineKeyboardButton(text="📖 Код на GitHub", url=GITHUB_URL)],
    ])


@dp.message(Command("start"))
async def start(m: Message):
    if not allowed(m.from_user.id):
        await m.answer("⛔ Нет доступа.")
        return
    st = state.load(m.from_user.id)
    await m.answer(
        f"Панель рассылки.\n\n"
        f"Текст: {st['text'][:50] or '—'}\n"
        f"Исключений: {len(st['excluded'])}\n"
        f"Подтверждено: {'да' if st['confirmed'] else 'нет'}\n\n"
        f"Код: {GITHUB_URL}",
        reply_markup=main_kb(),
    )


@dp.callback_query(F.data == "connect")
async def connect(cb: CallbackQuery):
    if not allowed(cb.from_user.id):
        return
    uid = cb.from_user.id
    await cb.message.edit_text("Генерирую QR...")

    async def on_qr(png):
        await cb.message.answer_photo(
            BufferedInputFile(png, filename="qr.png"),
            caption="Отсканируй QR: Настройки → Устройства → Подключить устройство",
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
    await cb.message.answer("Пришли текст рассылки.")


@dp.callback_query(F.data == "excl_menu")
async def excl_menu(cb: CallbackQuery):
    if not allowed(cb.from_user.id):
        return
    st = state.load(cb.from_user.id)
    rows = [[InlineKeyboardButton(text="➕ Добавить", callback_data="excl_add")]]
    for i, e in enumerate(st["excluded"]):
        rows.append([InlineKeyboardButton(text=f"❌ {e}", callback_data=f"excl_del:{i}")])
    rows.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="back")])
    await cb.message.edit_text(
        f"Исключения: {len(st['excluded'])}",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=rows),
    )


@dp.callback_query(F.data == "excl_add")
async def excl_add(cb: CallbackQuery):
    if not allowed(cb.from_user.id):
        return
    user_mode[cb.from_user.id] = "exclude"
    await cb.message.answer("Пришли ссылку t.me/..., @username или числовой id.")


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
    await cb.message.edit_text("Главное меню.", reply_markup=main_kb())


@dp.callback_query(F.data == "confirm")
async def confirm(cb: CallbackQuery):
    if not allowed(cb.from_user.id):
        return
    st = state.load(cb.from_user.id)
    if not st["text"]:
        await cb.message.answer("Сначала задай текст.")
        return
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🚀 Запустить", callback_data="run")],
        [InlineKeyboardButton(text="⬅️ Назад", callback_data="back")],
    ])
    await cb.message.edit_text(
        f"Текст:\n{st['text']}\n\nИсключения: {st['excluded'] or '—'}\n\nЗапускаем?",
        reply_markup=kb,
    )


@dp.callback_query(F.data == "run")
async def run(cb: CallbackQuery):
    if not allowed(cb.from_user.id):
        return
    uid = cb.from_user.id
    st = state.load(uid)
    st["running"] = True
    state.save(uid, st)
    await cb.message.answer("🚀 Рассылка пошла...")

    async def progress(name, ok):
        await bot.send_message(uid, ("✅ " if ok else "❌ ") + str(name))

    async def done(sent, failed, err):
        st2 = state.load(uid)
        st2["running"] = False
        st2["confirmed"] = False
        state.save(uid, st2)
        msg = f"Готово. Отправлено: {sent}, ошибок: {failed}"
        if err:
            msg = f"❌ {err}"
        await bot.send_message(uid, msg)

    asyncio.create_task(userbot.broadcast(uid, st["text"], st["excluded"], progress, done))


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
        await m.answer("✅ Текст сохранён.", reply_markup=main_kb())
    elif mode == "exclude":
        st = state.load(m.from_user.id)
        v = m.text.strip()
        if v not in st["excluded"]:
            st["excluded"].append(v)
            state.save(m.from_user.id, st)
        user_mode[m.from_user.id] = None
        await m.answer(f"✅ В исключения: {v}", reply_markup=main_kb())
