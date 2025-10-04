import psycopg2
import os

# Берем URL базы из переменной окружения
DATABASE_URL = os.getenv("DATABASE_URL")

# Подключение к базе
conn = psycopg2.connect(DATABASE_URL, sslmode="require")
cursor = conn.cursor()

# Создание таблицы, если её ещё нет
cursor.execute("""
CREATE TABLE IF NOT EXISTS shifts (
    id SERIAL PRIMARY KEY,
    user_id BIGINT,
    month TEXT,
    date TEXT,
    start_time TEXT,
    end_time TEXT,
    duration_seconds INTEGER
)
""")
conn.commit()


# ------------------- Добавление смены -------------------
def add_shift(user_id, month, date, start, end, duration_seconds):
    cursor.execute("""
        INSERT INTO shifts (user_id, month, date, start_time, end_time, duration_seconds)
        VALUES (%s, %s, %s, %s, %s, %s)
    """, (user_id, month, date, start, end, duration_seconds))
    conn.commit()


# ------------------- Получение смен -------------------
def get_shifts(user_id, month):
    cursor.execute("""
        SELECT id, date, start_time, end_time, duration_seconds
        FROM shifts
        WHERE user_id=%s AND month=%s
        ORDER BY date
    """, (user_id, month))
    return cursor.fetchall()


# ------------------- Удаление смены -------------------
def delete_shift(shift_id):
    cursor.execute("DELETE FROM shifts WHERE id=%s", (shift_id,))
    conn.commit()


# ------------------- Удаление месяца -------------------
def delete_month(user_id, month):
    cursor.execute("DELETE FROM shifts WHERE user_id=%s AND month=%s", (user_id, month))
    conn.commit()
