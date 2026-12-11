import sqlite3

from config import DB_PATH


def _run(sql, params=()):
    con = sqlite3.connect(DB_PATH)
    try:
        with con:
            return con.execute(sql, params).fetchall()
    finally:
        con.close()


def init_db():
    _run("CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, name TEXT)")


def add_user(user_id, name):
    _run("INSERT OR IGNORE INTO users (id, name) VALUES (?, ?)", (user_id, name))


def get_user_ids():
    return [row[0] for row in _run("SELECT id FROM users")]


def count_users():
    return _run("SELECT COUNT(*) FROM users")[0][0]


def init_extra():
    _run("CREATE TABLE IF NOT EXISTS langs (user_id INTEGER PRIMARY KEY, lang TEXT)")
    _run("CREATE TABLE IF NOT EXISTS favorites (user_id INTEGER, track_id TEXT, title TEXT,"
         " UNIQUE(user_id, track_id))")
    _run("CREATE TABLE IF NOT EXISTS history (id INTEGER PRIMARY KEY, user_id INTEGER, item TEXT)")


def set_lang(user_id, lang):
    _run("INSERT OR REPLACE INTO langs VALUES (?, ?)", (user_id, lang))


def get_lang(user_id):
    rows = _run("SELECT lang FROM langs WHERE user_id = ?", (user_id,))
    return rows[0][0] if rows else "uz"


def add_favorite(user_id, track_id, title):
    _run("INSERT OR IGNORE INTO favorites VALUES (?, ?, ?)", (user_id, track_id, title))


def get_favorites(user_id):
    rows = _run("SELECT track_id, title FROM favorites WHERE user_id = ? "
                "ORDER BY rowid DESC LIMIT 10", (user_id,))
    return [{"id": r[0], "title": r[1]} for r in rows]


def add_history(user_id, item):
    _run("INSERT INTO history (user_id, item) VALUES (?, ?)", (user_id, item))


def get_history(user_id):
    return [r[0] for r in _run(
        "SELECT item FROM history WHERE user_id = ? ORDER BY id DESC LIMIT 10", (user_id,))]
    
