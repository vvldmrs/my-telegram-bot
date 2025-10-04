import asyncio
import platform
from datetime import datetime, timedelta
import os
from aiogram import Bot, Dispatcher, types
from aiogram.filters import Command

# Импортируем функции работы с базой
from database import add_shift, get_shifts, delete_shift, delete_month


# 🔑 Токен берём из переменной окружения
BOT_TOKEN = os.getenv("8167307721:AAGmgjk7ml-gPGhrycj4E1_qre4ufDHdvUc")

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

# Состояния пользователя
user_state = {}

# ------------------------ Меню ------------------------
def main_menu():
    kb = types.ReplyKeyboardMarkup(
        keyboard=[
            [types.KeyboardButton(text="🕑 Добавить смену")],
            [types.KeyboardButton(text="📊 Просмотр месяца")],
            [types.KeyboardButton(text="🗑 Удалить смену")],
            [types.KeyboardButton(text="❌ Удалить месяц")],
            [types.KeyboardButton(text="↩️ Отмена последнего действия")]
        ],
        resize_keyboard=True
    )
    return kb


# ------------------------ Разделение смен ------------------------
def split_shift_by_month(start_date_str, start_time_str, end_time_str):
    start_dt = datetime.strptime(f"{start_date_str} {start_time_str}", "%Y-%m-%d %H:%M")
    end_dt = datetime.strptime(f"{start_date_str} {end_time_str}", "%Y-%m-%d %H:%M")

    if end_dt <= start_dt:
        end_dt += timedelta(days=1)

    shifts = []
    current_start = start_dt

    while current_start < end_dt:
        # Конец текущего месяца
        next_month = (current_start.replace(day=28) + timedelta(days=4)).replace(day=1)
        current_end = min(end_dt, next_month)

        duration_seconds = int((current_end - current_start).total_seconds())
        shifts.append({
            'month': current_start.strftime("%Y-%m"),
            'date': current_start.strftime("%Y-%m-%d"),
            'start': current_start.strftime("%H:%M"),
            'end': current_end.strftime("%H:%M"),
            'duration_seconds': duration_seconds
        })
        current_start = current_end

    return shifts


# ------------------------ Команда /start ------------------------
@dp.message(Command("start"))
async def start(message: types.Message):
    await message.answer(
        "👋 Привет! Я бот для подсчета рабочих часов.\n"
        "Выбери действие ниже:",
        reply_markup=main_menu()
    )


# ------------------------ Основной обработчик ------------------------
@dp.message()
async def handle_message(message: types.Message):
    user_id = message.from_user.id
    text = message.text.strip()

    # ---------- Добавление смены ----------
    if user_state.get(user_id, {}).get("action") == "add_shift":
        state = user_state[user_id]

        # Ввод даты
        if state.get("step") == "date":
            try:
                date_obj = datetime.strptime(text, "%d.%m.%Y")
                state["date"] = date_obj.strftime("%Y-%m-%d")
                state["step"] = "start_time"
                await message.answer(f"Введи время начала смены (ЧЧ:ММ), например 09:00:")
            except ValueError:
                await message.answer("❌ Неверный формат даты. Используй ДД.ММ.ГГГГ")
            return

        # Ввод времени начала
        elif state.get("step") == "start_time":
            try:
                datetime.strptime(text, "%H:%M")
                state["start"] = text
                state["step"] = "end_time"
                await message.answer(f"Введи время окончания смены (ЧЧ:ММ), например 18:00:")
            except ValueError:
                await message.answer("❌ Неверный формат времени. Используй ЧЧ:ММ")
            return

        # Ввод времени окончания
        elif state.get("step") == "end_time":
            try:
                start_time = datetime.strptime(state["start"], "%H:%M")
                end_time = datetime.strptime(text, "%H:%M")
                if end_time <= start_time:
                    end_time += timedelta(days=1)
                duration = end_time - start_time
                state["end"] = text
                state["duration_seconds"] = int(duration.total_seconds())
                state["step"] = "confirm"
                kb = types.ReplyKeyboardMarkup(
                    keyboard=[[types.KeyboardButton(text="✅ Да"), types.KeyboardButton(text="❌ Нет")]],
                    resize_keyboard=True
                )
                await message.answer(
                    f"Проверь введенные данные:\n"
                    f"Дата: {state['date']}\n"
                    f"Начало: {state['start']}\n"
                    f"Конец: {state['end']}\n"
                    f"Длительность: {duration.seconds//3600} ч {(duration.seconds%3600)//60} мин\n\n"
                    f"Верно?",
                    reply_markup=kb
                )
            except ValueError:
                await message.answer("❌ Неверный формат времени. Используй ЧЧ:ММ")
            return

        # Подтверждение
        elif state.get("step") == "confirm":
            if text == "✅ Да":
                for s in split_shift_by_month(state["date"], state["start"], state["end"]):
                    add_shift(user_id, s["month"], s["date"], s["start"], s["end"], s["duration_seconds"])
                user_state.pop(user_id)
                await message.answer("✅ Смена добавлена и сохранена в базе!", reply_markup=main_menu())
            else:
                user_state.pop(user_id)
                await message.answer("❌ Добавление смены отменено", reply_markup=main_menu())
            return

    # ---------- Кнопки меню ----------
    if text == "🕑 Добавить смену":
        user_state[user_id] = {"action": "add_shift", "step": "date"}
        await message.answer("Введи дату смены в формате ДД.ММ.ГГГГ:")
        return

    elif text == "📊 Просмотр месяца":
        await message.answer("Введи месяц для просмотра (формат YYYY-MM):")
        user_state[user_id] = {"action": "view_month"}
        return

    elif user_state.get(user_id, {}).get("action") == "view_month":
        month = text
        shifts = get_shifts(user_id, month)
        if shifts:
            msg = f"📅 Смены за {month}:\n"
            total_seconds = 0
            for i, s in enumerate(shifts, 1):
                h, rem = divmod(s[4], 3600)
                m, _ = divmod(rem, 60)
                msg += f"{i}. {s[1]} {s[2]}–{s[3]} ({h}ч {m}м)\n"
                total_seconds += s[4]
            h_total, rem_total = divmod(total_seconds, 3600)
            m_total, _ = divmod(rem_total, 60)
            msg += f"\n📊 Итого за месяц: {h_total} ч {m_total} мин"
            await message.answer(msg, reply_markup=main_menu())
        else:
            await message.answer("❌ Нет данных за этот месяц", reply_markup=main_menu())
        user_state.pop(user_id)
        return

    elif text == "🗑 Удалить смену":
        await message.answer("Функция удаления смены по номеру пока не реализована. Можно удалять месяц целиком.")
        return

    elif text == "❌ Удалить месяц":
        await message.answer("Введи месяц для удаления (формат YYYY-MM):")
        user_state[user_id] = {"action": "delete_month"}
        return

    elif user_state.get(user_id, {}).get("action") == "delete_month":
        month = text
        delete_month(user_id, month)
        user_state.pop(user_id)
        await message.answer(f"✅ Месяц {month} удалён.", reply_markup=main_menu())
        return

    elif text == "↩️ Отмена последнего действия":
        await message.answer("Функция отмены пока не реализована.")
        return

    else:
        await message.answer("❌ Неизвестная команда. Выбери действие из меню.", reply_markup=main_menu())


# ------------------------ Запуск бота ------------------------
async def main():
    print("🚀 Бот-таймтрекер запущен! /start")
    await dp.start_polling(bot)

if __name__ == "__main__":
    if platform.system() == "Windows":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n🛑 Бот остановлен вручную")
