
import asyncio
import html
import logging
import os
import re
import shutil
import sqlite3
import tempfile
from pathlib import Path
from urllib.parse import quote_plus

import aiosqlite
import qrcode
from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command, CommandStart
from aiogram.types import (
    Message, CallbackQuery, FSInputFile, ReplyKeyboardMarkup,
    KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton,
)

from config import BOT_TOKEN, BOT_USERNAME, CHANNEL, DOWNLOAD_DIR
from downloader import download_media
from music import get_lyrics, recognize_music

# ============================================================
# OROMGINABOT — asosiy bot fayli
# Qo'shimcha shartlar: config.py, downloader.py, music.py,
# requirements.txt va .env fayllari ham mavjud bo'lishi kerak.
# ============================================================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
log = logging.getLogger("OromginaBot")

if not BOT_TOKEN:
    raise RuntimeError("BOT_TOKEN .env faylida kiritilmagan")

os.makedirs(DOWNLOAD_DIR, exist_ok=True)
DB_FILE = os.getenv("DB_PATH", "oromgina.db")
MAX_UPLOAD = 49 * 1024 * 1024
MAX_PARALLEL_DOWNLOADS = int(os.getenv("MAX_PARALLEL_DOWNLOADS", "2"))
DOWNLOAD_SEMAPHORE = asyncio.Semaphore(max(1, MAX_PARALLEL_DOWNLOADS))
BOT_LINK = "https://t.me/" + BOT_USERNAME.lstrip("@")
URL_RE = re.compile(r"https?://\S+", re.I)

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

USER_MODE = {}
USER_QUALITY = {}
LAST_ITEMS = {}
BUSY_USERS = set()

LANGS = {
    "uz": {
        "welcome": "✨ <b>OROMGinaBOT</b>\n\nXush kelibsiz! Kerakli xizmatni tanlang.",
        "choose": "Quyidagi menyudan xizmatni tanlang.",
        "need_url": "Havolani yuboring.",
        "bad_url": "Havola topilmadi. To‘g‘ri havola yuboring.",
        "busy": "⏳ Oldingi so‘rovingiz bajarilmoqda. Biroz kuting.",
        "downloading": "⏳ Yuklanmoqda...",
        "download_error": "❌ Yuklab bo‘lmadi. Havola ochiqligini tekshiring yoki boshqa sifatni tanlang.",
        "no_favorites": "⭐ Sevimlilar ro‘yxati bo‘sh.",
        "no_history": "🕘 Yuklash tarixi bo‘sh.",
        "identify_hint": "Audio, ovozli xabar yoki video yuboring. Musiqani aniqlash uchun AudD API kaliti kerak.",
    },
    "ru": {
        "welcome": "✨ <b>OROMGinaBOT</b>\n\nДобро пожаловать! Выберите услугу.",
        "choose": "Выберите нужную услугу в меню.",
        "need_url": "Отправьте ссылку.",
        "bad_url": "Ссылка не найдена. Отправьте корректную ссылку.",
        "busy": "⏳ Ваш предыдущий запрос ещё выполняется. Подождите.",
        "downloading": "⏳ Загружаю...",
        "download_error": "❌ Не удалось скачать. Проверьте ссылку или выберите другое качество.",
        "no_favorites": "⭐ Список избранного пуст.",
        "no_history": "🕘 История загрузок пуста.",
        "identify_hint": "Отправьте аудио, голосовое сообщение или видео. Для распознавания нужен ключ AudD API.",
    },
    "en": {
        "welcome": "✨ <b>OROMGinaBOT</b>\n\nWelcome! Choose a service.",
        "choose": "Choose a service from the menu.",
        "need_url": "Send a link.",
        "bad_url": "No link found. Please send a valid link.",
        "busy": "⏳ Your previous request is still running. Please wait.",
        "downloading": "⏳ Downloading...",
        "download_error": "❌ Download failed. Check the link or choose another quality.",
        "no_favorites": "⭐ Your favorites list is empty.",
        "no_history": "🕘 Your download history is empty.",
        "identify_hint": "Send an audio, voice message, or video. An AudD API key is required for recognition.",
    },
}

BUTTONS = {
    "uz": [["🎵 Musiqa", "📹 Video"], ["🔎 Musiqa qidirish", "🎧 Musiqani aniqlash"],
           ["⭐ Sevimlilar", "🕘 Tarix"], ["🎼 Musiqa kutubxonam", "📷 QR-kod"],
           ["🌐 Til", "👤 Profil"], ["ℹ️ Yordam"]],
    "ru": [["🎵 Музыка", "📹 Видео"], ["🔎 Поиск музыки", "🎧 Распознать музыку"],
           ["⭐ Избранное", "🕘 История"], ["🎼 Моя фонотека", "📷 QR-код"],
           ["🌐 Язык", "👤 Профиль"], ["ℹ️ Помощь"]],
    "en": [["🎵 Music", "📹 Video"], ["🔎 Search music", "🎧 Identify music"],
           ["⭐ Favorites", "🕘 History"], ["🎼 My library", "📷 QR code"],
           ["🌐 Language", "👤 Profile"], ["ℹ️ Help"]],
}

TEXT_TO_MODE = {
    "🎵 Musiqa": "audio", "🎵 Музыка": "audio", "🎵 Music": "audio",
    "📹 Video": "video", "📹 Видео": "video",
    "🔎 Musiqa qidirish": "search", "🔎 Поиск музыки": "search", "🔎 Search music": "search",
    "🎧 Musiqani aniqlash": "identify", "🎧 Распознать музыку": "identify", "🎧 Identify music": "identify",
}


def tr(user_id, key):
    lang = USER_LANG.get(user_id, "uz")
    return LANGS.get(lang, LANGS["uz"]).get(key, LANGS["uz"].get(key, key))


USER_LANG = {}


def main_menu(user_id):
    lang = USER_LANG.get(user_id, "uz")
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text=x) for x in row] for row in BUTTONS[lang]],
        resize_keyboard=True,
    )


def quality_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="360p", callback_data="quality:360"),
         InlineKeyboardButton(text="480p", callback_data="quality:480")],
        [InlineKeyboardButton(text="720p", callback_data="quality:720"),
         InlineKeyboardButton(text="1080p", callback_data="quality:1080")],
        [InlineKeyboardButton(text="🏆 Eng yaxshi", callback_data="quality:best")],
    ])


def media_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⭐ Sevimlilarga saqlash", callback_data="favorite:last")],
        [InlineKeyboardButton(text="🤖 OromginaBot", url=BOT_LINK)],
    ])


def language_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🇺🇿 O‘zbekcha", callback_data="lang:uz")],
        [InlineKeyboardButton(text="🇷🇺 Русский", callback_data="lang:ru")],
        [InlineKeyboardButton(text="🇬🇧 English", callback_data="lang:en")],
    ])


def extract_url(text):
    match = URL_RE.search(text or "")
    return match.group(0).rstrip(".,!?)\"]}") if match else None


# -------------------- DATABASE --------------------

async def init_database():
    async with aiosqlite.connect(DB_FILE) as db:
        await db.execute("""CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY, username TEXT, full_name TEXT,
            language TEXT DEFAULT 'uz', blocked INTEGER DEFAULT 0,
            joined_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)""")
        await db.execute("""CREATE TABLE IF NOT EXISTS downloads (
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER,
            title TEXT, url TEXT, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)""")
        await db.execute("""CREATE TABLE IF NOT EXISTS favorites (
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER,
            title TEXT, url TEXT, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(user_id, url))""")
        await db.commit()


async def register_user(user):
    async with aiosqlite.connect(DB_FILE) as db:
        await db.execute(
            "INSERT INTO users(user_id, username, full_name) VALUES(?,?,?) "
            "ON CONFLICT(user_id) DO UPDATE SET username=excluded.username, full_name=excluded.full_name",
            (user.id, user.username or "", user.full_name or ""),
        )
        await db.commit()


async def get_user_language(user_id):
    async with aiosqlite.connect(DB_FILE) as db:
        async with db.execute("SELECT language FROM users WHERE user_id=?", (user_id,)) as cur:
            row = await cur.fetchone()
    return row[0] if row and row[0] in LANGS else "uz"


async def user_blocked(user_id):
    async with aiosqlite.connect(DB_FILE) as db:
        async with db.execute("SELECT blocked FROM users WHERE user_id=?", (user_id,)) as cur:
            row = await cur.fetchone()
    return bool(row and row[0])


async def save_download(user_id, title, url):
    async with aiosqlite.connect(DB_FILE) as db:
        await db.execute("INSERT INTO downloads(user_id,title,url) VALUES(?,?,?)", (user_id, title, url))
        await db.commit()


async def save_favorite(user_id, title, url):
    async with aiosqlite.connect(DB_FILE) as db:
        await db.execute(
            "INSERT OR IGNORE INTO favorites(user_id,title,url) VALUES(?,?,?)",
            (user_id, title, url),
        )
        await db.commit()


async def get_user_rows(table, user_id, limit=20):
    if table not in ("favorites", "downloads"):
        raise ValueError("Invalid table")
    async with aiosqlite.connect(DB_FILE) as db:
        async with db.execute(
            f"SELECT title,url,created_at FROM {table} WHERE user_id=? ORDER BY id DESC LIMIT ?",
            (user_id, limit),
        ) as cur:
            return await cur.fetchall()


# -------------------- ACCESS / SUBSCRIPTION --------------------

async def subscribed(user_id):
    if not CHANNEL:
        return True
    try:
        member = await bot.get_chat_member(CHANNEL, user_id)
        return member.status in ("member", "administrator", "creator")
    except Exception:
        log.exception("Subscription check failed")
        return False


async def ensure_access(message):
    if await user_blocked(message.from_user.id):
        await message.answer("⛔ Botdan foydalanishingiz cheklangan.")
        return False
    if await subscribed(message.from_user.id):
        return True
    rows = []
    if CHANNEL.startswith("@"):
        rows.append([InlineKeyboardButton(
            text="📢 Kanalga obuna bo‘lish",
            url="https://t.me/" + CHANNEL.lstrip("@"),
        )])
    rows.append([InlineKeyboardButton(text="🔄 Tekshirish", callback_data="check:sub")])
    await message.answer("📢 Botdan foydalanish uchun kanalga obuna bo‘ling.",
                         reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))
    return False


@dp.callback_query(F.data == "check:sub")
async def check_subscription_callback(call: CallbackQuery):
    if await subscribed(call.from_user.id):
        await call.message.answer("✅ Obuna tasdiqlandi.", reply_markup=main_menu(call.from_user.id))
        await call.answer("Tasdiqlandi")
    else:
        await call.answer("Avval kanalga obuna bo‘ling.", show_alert=True)


# -------------------- START / MENYU --------------------

@dp.message(CommandStart())
async def start_handler(message: Message):
    await register_user(message.from_user)
    USER_LANG[message.from_user.id] = await get_user_language(message.from_user.id)
    if not await ensure_access(message):
        return
    await message.answer(tr(message.from_user.id, "welcome"), parse_mode="HTML",
                         reply_markup=main_menu(message.from_user.id))


@dp.message(Command("help"))
async def help_command(message: Message):
    await message.answer(
        "<b>OROMGinaBOT — yordam</b>\n\n"
        "🎵 Musiqa: YouTube havolasidan MP3.\n"
        "📹 Video: Instagram/YouTube havolasidan video.\n"
        "🔎 Qidiruv: nom, ijrochi, remix yoki cover qidirish.\n"
        "🎧 Aniqlash: audio/video orqali trekni tanish (AudD API kerak).\n"
        "⭐ Sevimlilar va 🎼 shaxsiy kutubxona.\n"
        "📷 QR-kod: bot havolasini QR ko‘rinishida olish.\n\n"
        "Admin buyruqlari: /stats, /broadcast MATN, /ban ID, /unban ID.",
        parse_mode="HTML",
    )


@dp.message(F.text)
async def text_router(message: Message):
    uid = message.from_user.id
    text = (message.text or "").strip()
    if not text or text.startswith("/"):
        return
    await register_user(message.from_user)
    if not await ensure_access(message):
        return

    if text in TEXT_TO_MODE:
        mode = TEXT_TO_MODE[text]
        USER_MODE[uid] = mode
        if mode == "audio":
            await message.answer("🎵 YouTube havolasini yuboring — MP3 tayyorlayman.")
        elif mode == "video":
            await message.answer("📹 Instagram yoki YouTube havolasini yuboring.", reply_markup=quality_keyboard())
        elif mode == "search":
            await message.answer("🔎 Qo‘shiq nomi, ijrochi, remix yoki cover nomini yozing.")
        else:
            await message.answer(tr(uid, "identify_hint"))
        return

    if text in ("🌐 Til", "🌐 Язык", "🌐 Language"):
        await message.answer("Tilni tanlang / Выберите язык / Choose language:", reply_markup=language_keyboard())
        return
    if text in ("⭐ Sevimlilar", "⭐ Избранное", "⭐ Favorites", "🎼 Musiqa kutubxonam", "🎼 Моя фонотека", "🎼 My library"):
        await show_collection(message, "favorites")
        return
    if text in ("🕘 Tarix", "🕘 История", "🕘 History"):
        await show_collection(message, "downloads")
        return
    if text in ("📷 QR-kod", "📷 QR-код"):
        await send_qr(message)
        return
    if text in ("👤 Profil", "👤 Профиль", "👤 Profile"):
        await message.answer(
            f"👤 <b>Profil</b>\nID: <code>{uid}</code>\nIsm: {html.escape(message.from_user.full_name)}\n"
            f"Username: @{html.escape(message.from_user.username or 'yo‘q')}",
            parse_mode="HTML",
        )
        return
    if text in ("ℹ️ Yordam", "ℹ️ Помощь", "ℹ️ Help"):
        await help_command(message)
        return

    mode = USER_MODE.get(uid)
    if mode == "search":
        await search_music(message, text)
        return

    url = extract_url(text)
    if not url:
        await message.answer(tr(uid, "bad_url"))
        return
    if mode not in ("audio", "video"):
        await message.answer(tr(uid, "choose"), reply_markup=main_menu(uid))
        return
    await process_download(message, url, mode)


# -------------------- DOWNLOAD QUEUE --------------------

async def process_download(message: Message, url: str, mode: str):
    uid = message.from_user.id
    if uid in BUSY_USERS:
        await message.answer(tr(uid, "busy"))
        return
    BUSY_USERS.add(uid)
    status = await message.answer(tr(uid, "downloading"))
    file_path = None
    try:
        async with DOWNLOAD_SEMAPHORE:
            file_path, title = await download_media(
                url, audio=(mode == "audio"), quality=USER_QUALITY.get(uid, "best")
            )
        if not file_path or not os.path.isfile(file_path):
            raise FileNotFoundError("Downloader did not create an output file")
        if os.path.getsize(file_path) > MAX_UPLOAD:
            await status.edit_text("⚠️ Fayl 49 MB dan katta. Pastroq sifatni tanlang.")
            return
        caption = f"🎵 <b>{html.escape(str(title))}</b>\n\n🤖 @{html.escape(BOT_USERNAME.lstrip('@'))}"
        media = FSInputFile(file_path)
        if mode == "audio":
            await message.answer_audio(media, caption=caption, parse_mode="HTML", reply_markup=media_keyboard())
        else:
            await message.answer_video(media, caption=caption, parse_mode="HTML",
                                       supports_streaming=True, reply_markup=media_keyboard())
        await save_download(uid, str(title), url)
        LAST_ITEMS[uid] = {"title": str(title), "url": url}
        await status.delete()
    except Exception:
        log.exception("Download error for user %s", uid)
        try:
            await status.edit_text(tr(uid, "download_error"))
        except Exception:
            pass
    finally:
        BUSY_USERS.discard(uid)
        if file_path and os.path.isfile(file_path):
            try:
                os.remove(file_path)
            except OSError:
                log.warning("Could not remove temporary file: %s", file_path)


@dp.callback_query(F.data.startswith("quality:"))
async def quality_callback(call: CallbackQuery):
    quality = call.data.split(":", 1)[1]
    USER_QUALITY[call.from_user.id] = quality
    USER_MODE[call.from_user.id] = "video"
    await call.answer("Tanlandi: " + quality)
    await call.message.answer("✅ Sifat tanlandi. Video havolasini yuboring.")


@dp.callback_query(F.data == "favorite:last")
async def favorite_callback(call: CallbackQuery):
    item = LAST_ITEMS.get(call.from_user.id)
    if not item:
        await call.answer("Avval media yuklang.", show_alert=True)
        return
    try:
        await save_favorite(call.from_user.id, item["title"], item["url"])
        await call.answer("⭐ Sevimlilarga saqlandi!")
    except Exception:
        log.exception("Favorite save failed")
        await call.answer("Saqlashda xatolik.", show_alert=True)


# -------------------- MUSIC SEARCH / SIMILAR VERSIONS --------------------

async def search_music(message: Message, query: str):
    safe_query = html.escape(query)
    try:
        result = await get_lyrics(query)
        if isinstance(result, dict):
            title = result.get("trackName") or result.get("title") or query
            artist = result.get("artistName") or result.get("artist") or ""
            lyrics = result.get("plainLyrics") or result.get("lyrics") or ""
        elif result:
            title, artist, lyrics = query, "", str(result)
        else:
            title, artist, lyrics = query, "", ""

        body = f"🎵 <b>{html.escape(str(title))}</b>\n"
        if artist:
            body += f"👤 {html.escape(str(artist))}\n"
        if lyrics:
            body += "\n📜 " + html.escape(str(lyrics)[:2500])
        else:
            body += "\nQo‘shiq matni topilmadi, ammo quyidagi qidiruvlar mavjud."
        await message.answer(body, parse_mode="HTML")

        variants = [
            ("🎤 Original ijro", f"{title} {artist}"),
            ("🎧 Live ijro", f"{title} {artist} live"),
            ("🎹 Instrumental", f"{title} instrumental"),
            ("🎛 Remix", f"{title} {artist} remix"),
            ("🎙 Cover ijro", f"{title} cover"),
            ("🎼 Akustik versiya", f"{title} acoustic"),
        ]
        rows = []
        for label, term in variants:
            link = "https://www.youtube.com/results?search_query=" + quote_plus(term)
            rows.append([InlineKeyboardButton(text=label, url=link)])
        await message.answer("🔎 <b>Boshqa ijrolar va versiyalar</b>", parse_mode="HTML",
                             reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))
    except Exception:
        log.exception("Music search failed for %s", safe_query)
        await message.answer("❌ Qidiruvda xatolik yuz berdi. Keyinroq urinib ko‘ring.")


# -------------------- AUDIO RECOGNITION --------------------

async def download_tg_file(file_id, suffix):
    tg_file = await bot.get_file(file_id)
    temp = tempfile.NamedTemporaryFile(suffix=suffix, delete=False)
    temp.close()
    await bot.download_file(tg_file.file_path, destination=temp.name)
    return temp.name


@dp.message(F.audio | F.voice | F.video | F.document)
async def incoming_media(message: Message):
    uid = message.from_user.id
    if not await ensure_access(message):
        return
    if USER_MODE.get(uid) != "identify":
        await message.answer("Faylni tanish uchun avval 🎧 Musiqani aniqlash bo‘limini tanlang.")
        return

    source_path = None
    audio_path = None
    try:
        if message.audio:
            source_path = await download_tg_file(message.audio.file_id, ".mp3")
        elif message.voice:
            source_path = await download_tg_file(message.voice.file_id, ".ogg")
        elif message.video:
            source_path = await download_tg_file(message.video.file_id, ".mp4")
        elif message.document:
            suffix = Path(message.document.file_name or "media.bin").suffix or ".bin"
            source_path = await download_tg_file(message.document.file_id, suffix)
        if not source_path:
            await message.answer("Audio yoki video fayl yuboring.")
            return

        audio_path = source_path
        if source_path.lower().endswith(".mp4"):
            if not shutil.which("ffmpeg"):
                await message.answer("⚠️ Videodan audio ajrati
