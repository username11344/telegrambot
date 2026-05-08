import asyncio
from datetime import datetime
from zoneinfo import ZoneInfo

from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import (
    Message,
    CallbackQuery,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
)

BOT_TOKEN = "8303758249:AAHWD1Ysl1kD7JJA_ChjEvE-txjMGz0ra6Y"
ADMIN_ID = 95482738
TZ = ZoneInfo("Asia/Dushanbe")

bot = Bot(BOT_TOKEN)
dp = Dispatcher(storage=MemoryStorage())

tickets = {}
banned = set()
last_ticket_id = 1000
admin_reply_mode = {}   # admin_id -> ticket_id
user_mode = {}          # user_id -> ticket_id


class NewTicket(StatesGroup):
    waiting_text = State()


def now_text():
    dt = datetime.now(TZ)
    return dt.strftime("%d.%m.%Y"), dt.strftime("%H:%M:%S")


def main_menu():
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="📩 Создать тикет", callback_data="create_ticket")],
            [InlineKeyboardButton(text="💬 Связаться с менеджером", callback_data="contact_manager")],
            [InlineKeyboardButton(text="❓ FAQ", callback_data="faq")],
            [InlineKeyboardButton(text="🌐 Сайт", url="https://businesswithamal.com")],
        ]
    )


def admin_menu():
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="📂 Открытые тикеты", callback_data="list_open")],
            [InlineKeyboardButton(text="🔒 Закрытые тикеты", callback_data="list_closed")],
        ]
    )


def ticket_controls(ticket_id: int):
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="✍️ Ответить", callback_data=f"reply_{ticket_id}"),
                InlineKeyboardButton(text="🔒 Закрыть", callback_data=f"close_{ticket_id}"),
            ],
            [
                InlineKeyboardButton(text="🚫 Бан", callback_data=f"ban_{ticket_id}"),
            ]
        ]
    )


@dp.message(CommandStart())
async def start(message: Message):
    if message.from_user.id in banned:
        return await message.answer("⛔ Доступ ограничен.")

    if message.from_user.id == ADMIN_ID:
        return await message.answer("👑 Панель администратора", reply_markup=admin_menu())

    await message.answer(
        "👋 Добро пожаловать в AmaDesk\n\nОфициальная поддержка.",
        reply_markup=main_menu()
    )


@dp.callback_query(F.data == "faq")
async def faq(call: CallbackQuery):
    await call.message.answer(
        "❓ FAQ\n\n"
        "• Напишите в поддержку — ответим в чате.\n"
        "• Можно отправлять текст / фото / видео / файлы."
    )


@dp.callback_query(F.data.in_(["create_ticket", "contact_manager"]))
async def create_ticket(call: CallbackQuery, state: FSMContext):
    if call.from_user.id in banned:
        return await call.answer("Вы заблокированы.")

    await state.set_state(NewTicket.waiting_text)
    await call.message.answer("✍️ Напишите сообщение для поддержки:")


@dp.message(NewTicket.waiting_text)
async def new_ticket(message: Message, state: FSMContext):
    global last_ticket_id

    if message.from_user.id in banned:
        return

    last_ticket_id += 1
    ticket_id = last_ticket_id

    d, t = now_text()

    tickets[ticket_id] = {
        "id": ticket_id,
        "user_id": message.from_user.id,
        "name": message.from_user.full_name,
        "username": message.from_user.username,
        "status": "open",
        "created_date": d,
        "created_time": t,
    }

    user_mode[message.from_user.id] = ticket_id

    text = (
        f"🆕 Новый тикет #{ticket_id}\n\n"
        f"👤 Имя: {message.from_user.full_name}\n"
        f"🔗 Username: @{message.from_user.username or 'none'}\n"
        f"🆔 ID: {message.from_user.id}\n\n"
        f"📅 {d}\n"
        f"🕒 {t} (Asia/Dushanbe)\n\n"
        f"💬 Сообщение:\n"
        f"{message.text or '[медиа]'}"
    )

    await bot.send_message(
        ADMIN_ID,
        text,
        reply_markup=ticket_controls(ticket_id)
    )

    if message.text:
        await bot.send_message(
            ADMIN_ID,
            f"📨 #{ticket_id}: {message.text}"
        )

    await message.answer(
        f"✅ Тикет #{ticket_id} создан.\nМенеджер ответит сюда.",
        reply_markup=main_menu()
    )

    await state.clear()


@dp.callback_query(F.data == "list_open")
async def list_open(call: CallbackQuery):
    rows = []
    for tid, data in tickets.items():
        if data["status"] == "open":
            rows.append([
                InlineKeyboardButton(
                    text=f"#{tid} | {data['name']}",
                    callback_data=f"open_{tid}"
                )
            ])

    if not rows:
        return await call.message.answer("Открытых тикетов нет.")

    await call.message.answer(
        "📂 Открытые тикеты:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=rows)
    )


@dp.callback_query(F.data.startswith("open_"))
async def open_ticket(call: CallbackQuery):
    tid = int(call.data.split("_")[1])

    if tid not in tickets:
        return

    data = tickets[tid]

    await call.message.answer(
        (
            f"🎫 Тикет #{tid}\n"
            f"👤 {data['name']}\n"
            f"🆔 {data['user_id']}\n"
            f"🔗 @{data['username'] or 'none'}"
        ),
        reply_markup=ticket_controls(tid)
    )


@dp.callback_query(F.data.startswith("reply_"))
async def reply_ticket(call: CallbackQuery):
    tid = int(call.data.split("_")[1])

    if tid not in tickets:
        return

    admin_reply_mode[ADMIN_ID] = tid
    await call.message.answer(
        f"✍️ Режим ответа для тикета #{tid}\nНапишите сообщение."
    )


@dp.callback_query(F.data.startswith("close_"))
async def close_ticket(call: CallbackQuery):
    tid = int(call.data.split("_")[1])

    if tid not in tickets:
        return

    tickets[tid]["status"] = "closed"
    uid = tickets[tid]["user_id"]

    await bot.send_message(uid, "🔒 Ваш тикет закрыт.")
    await call.message.answer(f"✅ Тикет #{tid} закрыт.")


@dp.callback_query(F.data.startswith("ban_"))
async def ban_user(call: CallbackQuery):
    tid = int(call.data.split("_")[1])

    if tid not in tickets:
        return

    uid = tickets[tid]["user_id"]
    banned.add(uid)

    await bot.send_message(uid, "🚫 Вы заблокированы в поддержке.")
    await call.message.answer("Пользователь заблокирован.")


@dp.message(F.from_user.id == ADMIN_ID)
async def admin_reply(message: Message):
    if ADMIN_ID not in admin_reply_mode:
        return

    tid = admin_reply_mode[ADMIN_ID]

    if tid not in tickets:
        return

    uid = tickets[tid]["user_id"]

    await bot.send_message(
        uid,
        f"💬 Ответ менеджера:\n\n{message.text}"
    )

    await message.answer("✅ Отправлено.")


@dp.message()
async def user_messages(message: Message):
    uid = message.from_user.id

    if uid == ADMIN_ID:
        return

    if uid in banned:
        return

    if uid not in user_mode:
        return

    tid = user_mode[uid]

    if tid not in tickets:
        return

    if tickets[tid]["status"] != "open":
        return

    d, t = now_text()

    await bot.send_message(
        ADMIN_ID,
        (
            f"📩 Ответ в тикет #{tid}\n\n"
            f"👤 {message.from_user.full_name}\n"
            f"🆔 {uid}\n"
            f"📅 {d}\n"
            f"🕒 {t} (Asia/Dushanbe)\n\n"
            f"{message.text}"
        ),
        reply_markup=ticket_controls(tid)
    )


async def main():
    print("AmaDesk started")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())