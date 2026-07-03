import sqlite3
import os

DATABASE_URL = os.getenv("DATABASE_URL")

# Psycopg2 kutubxonasi mavjud bo'lsa va DATABASE_URL o'rnatilgan bo'lsa PostgreSQL-dan foydalanamiz
IS_POSTGRES = False
if DATABASE_URL:
    try:
        import psycopg2
        from psycopg2.extras import RealDictCursor
        IS_POSTGRES = True
    except ImportError:
        IS_POSTGRES = False

def get_db_connection():
    if IS_POSTGRES:
        conn = psycopg2.connect(DATABASE_URL, sslmode='require')
        return conn
    else:
        conn = sqlite3.connect("plans.db")
        conn.row_factory = sqlite3.Row
        return conn

def execute_write(query: str, params: tuple = (), return_id: bool = False):
    """Ma'lumot yozish (INSERT, UPDATE, DELETE) amallarini bajarish"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    if IS_POSTGRES:
        # SQLite '?' o'rniga PostgreSQL '%s' placeholderini qo'llaymiz
        query = query.replace('?', '%s')
        if return_id:
            query += " RETURNING id"
        cursor.execute(query, params)
        res = None
        if return_id:
            res = cursor.fetchone()[0]
        conn.commit()
    else:
        cursor.execute(query, params)
        conn.commit()
        res = cursor.lastrowid if return_id else None
        
    conn.close()
    return res

def execute_read(query: str, params: tuple = (), fetch_one: bool = False):
    """Ma'lumotlarni o'qish (SELECT) amallarini bajarish"""
    conn = get_db_connection()
    if IS_POSTGRES:
        cursor = conn.cursor(cursor_factory=RealDictCursor)
        query = query.replace('?', '%s')
        cursor.execute(query, params)
        res = cursor.fetchone() if fetch_one else cursor.fetchall()
        if res is not None:
            res = dict(res) if fetch_one else [dict(row) for row in res]
    else:
        cursor = conn.cursor()
        cursor.execute(query, params)
        res = cursor.fetchone() if fetch_one else cursor.fetchall()
        if res is not None:
            res = dict(res) if fetch_one else [dict(row) for row in res]
            
    conn.close()
    return res

def init_db():
    """Ma'lumotlar bazasini va jadvallarni yaratish"""
    conn = get_db_connection()
    cursor = conn.cursor()
    if IS_POSTGRES:
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS plans (
                id SERIAL PRIMARY KEY,
                user_id BIGINT NOT NULL,
                title TEXT NOT NULL,
                plan_datetime TEXT NOT NULL
            )
        """)
    else:
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS plans (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                plan_datetime TEXT NOT NULL
            )
        """)
    conn.commit()
    conn.close()

def add_plan(user_id: int, title: str, plan_datetime: str) -> int:
    """Yangi reja qo'shish"""
    return execute_write(
        "INSERT INTO plans (user_id, title, plan_datetime) VALUES (?, ?, ?)",
        (user_id, title, plan_datetime),
        return_id=True
    )

def get_user_plans(user_id: int):
    """Foydalanuvchining barcha rejalarini olish"""
    return execute_read(
        "SELECT * FROM plans WHERE user_id = ? ORDER BY plan_datetime ASC",
        (user_id,)
    )

def get_plan_by_id(plan_id: int):
    """Rejani ID bo'yicha olish"""
    return execute_read(
        "SELECT * FROM plans WHERE id = ?",
        (plan_id,),
        fetch_one=True
    )

def update_plan_title(plan_id: int, new_title: str):
    """Reja matnini yangilash"""
    execute_write(
        "UPDATE plans SET title = ? WHERE id = ?",
        (new_title, plan_id)
    )

def update_plan_datetime(plan_id: int, new_datetime: str):
    """Reja vaqtini/sanasini yangilash"""
    execute_write(
        "UPDATE plans SET plan_datetime = ? WHERE id = ?",
        (new_datetime, plan_id)
    )

def delete_plan(plan_id: int):
    """Rejani o'chirish"""
    execute_write(
        "DELETE FROM plans WHERE id = ?",
        (plan_id,)
    )
