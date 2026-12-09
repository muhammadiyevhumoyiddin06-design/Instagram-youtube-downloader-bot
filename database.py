
import aiosqlite
from datetime import datetime

DB_NAME = "oromgina.db"


async def init_db():
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                username TEXT,
                full_name TEXT,
                joined_at TEXT
            )
        """)

        await db.execute("""
            CREATE TABLE IF NOT EXISTS history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                title TEXT,
                url TEXT,
                media_type TEXT,
                created_at TEXT
            )
        """)

        await db.execute("""
            CREATE TABLE IF NOT EXISTS favorites (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                title TEXT,
                url TEXT NOT NULL,
                created_at TEXT,
                UNIQUE(user_id, url)
            )
        """)

        await db.commit()


async def add_user(user_id, username=None, full_name=None):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("""
            INSERT OR IGNORE INTO users
            (user_id, username, full_name, joined_at)
            VALUES (?, ?, ?, ?)
        """, (
            user_id,
            username,
            full_name,
            datetime.now().isoformat()
        ))
        await db.commit()


async def add_history(user_id, title, url, kind="video"):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("""
            INSERT INTO history
            (user_id, title, url, media_type, created_at)
            VALUES (?, ?, ?, ?, ?)
        """, (
            user_id,
            title,
            url,
            kind,
            datetime.now().isoformat()
        ))
        await db.commit()


async def get_history(user_id, limit=20):
    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute("""
            SELECT title, url, media_type, created_at
            FROM history
            WHERE user_id = ?
            ORDER BY id DESC
            LIMIT ?
        """, (user_id, limit))
        rows = await cursor.fetchall()
        return [dict(row) for row in rows]


async def add_favorite(user_id, title, url, silent=False):
    if not url:
        return False

    async with aiosqlite.connect(DB_NAME) as db:
        cursor = await db.execute("""
            INSERT OR IGNORE INTO favorites
            (user_id, title, url, created_at)
            VALUES (?, ?, ?, ?)
        """, (
            user_id,
            title,
            url,
            datetime.now().isoformat()
        ))
        await db.commit()
        return cursor.rowcount > 0


async def get_favorites(user_id):
    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute("""
            SELECT title, url, created_at
            FROM favorites
            WHERE user_id = ?
            ORDER BY id DESC
        """, (user_id,))
        rows = await cursor.fetchall()
        return [dict(row) for row in rows]


async def remove_favorite(user_id, url):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("""
            DELETE FROM favorites
            WHERE user_id = ? AND url = ?
        """, (user_id, url))
        await db.commit()


async def get_stats():
    async with aiosqlite.connect(DB_NAME) as db:
        users = await (
            await db.execute("SELECT COUNT(*) FROM users")
        ).fetchone()

        history = await (
            await db.execute("SELECT COUNT(*) FROM history")
        ).fetchone()

        favorites = await (
            await db.execute("SELECT COUNT(*) FROM favorites")
        ).fetchone()

        return users[0], history[0], favorites[0]
