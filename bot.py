
import logging
import os
from datetime import datetime
import sqlite3
import pandas as pd
from aiogram import Bot, Dispatcher, types
from aiogram.filters import Command
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(level=logging.INFO)

BOT_TOKEN = 8344350916:AAGLGe3Gcb5jyjN9-cyEfp7VJwcYXjAAj7s
CHANNEL_ID = 1003256820885

bot = Bot(token=BOT_TOKEN)
storage = MemoryStorage()
dp = Dispatcher(storage=storage)

class ReportStates(StatesGroup):
    choose_type = State()
    location = State()
    staff = State()
    photo = State()
    geo = State()
    comment = State()

def main_menu():
    kb = ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="Открытие смены")],
            [KeyboardButton(text="Закрытие смены")]
        ],
        resize_keyboard=True
    )
    return kb

def geo_button():
    kb = ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="📍 Отправить геопозицию", request_location=True)]],
        resize_keyboard=True,
        one_time_keyboard=True
    )
    return kb

def init_db():
    conn = sqlite3.connect("reports.db")
    cursor = conn.cursor()
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS reports (
        id INTEGER PRIMARY KEY,
        report_type TEXT,
        user_name TEXT,
        username TEXT,
        location TEXT,
        staff TEXT,
        photo_id TEXT,
        geo TEXT,
        comment TEXT,
        date TEXT
    )
    """)
    conn.commit()
    conn.close()

init_db()

def save_report(data):
    conn = sqlite3.connect("reports.db")
    cursor = conn.cursor()
    cursor.execute("""
    INSERT INTO reports (report_type, user_name, username, location, staff, photo_id, geo, comment, date)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        data["report_type"],
        data["user_name"],
        data["username"],
        data["location"],
        data["staff"],
        data["photo_id"],
        data["geo"],
        data["comment"],
        datetime.now().strftime("%d.%m.%Y %H:%M")
    ))
    conn.commit()
    conn.close()

@dp.message(Command("start"))
async def cmd_start(message: types.Message, state: FSMContext):
    await message.answer("Привет! 👋 Выберите тип отчёта:", reply_markup=main_menu())
    await state.set_state(ReportStates.choose_type)
    await state.update_data(user_name=message.from_user.full_name, username=message.from_user.username)

@dp.message()
async def process_report(message: types.Message, state: FSMContext):
    data = await state.get_data()
    current_state = await state.get_state()

    if current_state == ReportStates.choose_type.state:
        if message.text not in ["Открытие смены", "Закрытие смены"]:
            return await message.answer("Пожалуйста, выберите один из вариантов кнопками.")
        await state.update_data(report_type=message.text)
        await message.answer("📍 Укажите локацию:")
        await state.set_state(ReportStates.location)
        return

    if current_state == ReportStates.location.state:
        await state.update_data(location=message.text)
        await message.answer("👥 Фамилии работников (через запятую):")
        await state.set_state(ReportStates.staff)
        return

    if current_state == ReportStates.staff.state:
        await state.update_data(staff=message.text)
        await message.answer("📸 Отправьте фото:", reply_markup=types.ReplyKeyboardRemove())
        await state.set_state(ReportStates.photo)
        return

    if current_state == ReportStates.photo.state:
        if not message.photo:
            return await message.answer("Пожалуйста, отправьте фото.")
        await state.update_data(photo_id=message.photo[-1].file_id)
        await message.answer("📍 Отправьте геолокацию:", reply_markup=geo_button())
        await state.set_state(ReportStates.geo)
        return

@dp.message(lambda message: message.location is not None)
async def geo_received(message: types.Message, state: FSMContext):
    await state.update_data(geo=f"{message.location.latitude}, {message.location.longitude}")
    await message.answer("📝 Если есть комментарий/замечание по смене, напишите его. Если нет — отправьте 'Нет'.")
    await state.set_state(ReportStates.comment)

@dp.message(lambda message: True)
async def comment_received(message: types.Message, state: FSMContext):
    await state.update_data(comment=message.text if message.text.lower() != "нет" else "—")
    data = await state.get_data()
    save_report(data)

    report_type = data["report_type"]
    user_name = data.get("user_name", "—")
    username = data.get("username", "—")
    location = data.get("location", "—")
    staff = data.get("staff", "—")
    photo_id = data.get("photo_id")
    geo = data.get("geo", "—")
    comment = data.get("comment", "—")
    date_str = datetime.now().strftime("%d.%m.%Y %H:%M")

    caption = (
        f"🌟 Отчёт: {report_type}\n"
        f"👤 Сотрудник: {user_name} (@{username})\n\n"
        f"📍 Локация: {location}\n"
        f"👥 Работники: {staff}\n"
        f"📍 Геопозиция: {geo}\n"
        f"📝 Комментарий: {comment}\n"
        f"⏱ Дата и время: {date_str}"
    )

    await bot.send_photo(CHANNEL_ID, photo=photo_id, caption=caption)

    if report_type == "Открытие смены":
        await message.answer("🎉 Отличное начало! ✅ Смена открыта! Отличного дня 💥", reply_markup=main_menu())
    else:
        await message.answer("👏 Отлично справились! ✅ Смена закрыта! Ожидайте оплату 💰", reply_markup=main_menu())

    await state.clear()

@dp.message(Command("export"))
async def export_reports(message: types.Message):
    conn = sqlite3.connect("reports.db")
    df = pd.read_sql_query("SELECT * FROM reports", conn)
    conn.close()
    file_name = "reports.xlsx"
    df.to_excel(file_name, index=False)
    await message.answer_document(types.InputFile(file_name))

if __name__ == "__main__":
    import asyncio
    asyncio.run(dp.start_polling(bot))
