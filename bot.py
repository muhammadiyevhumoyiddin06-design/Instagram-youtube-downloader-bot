
import asyncio
import html
import logging
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import quote_plus

import aiosqlite
import qrcode

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command, CommandStart
from aiogram.types import (
    Message,
    CallbackQuery,
    FSInputFile,
    ReplyKeyboardMarkup,
    KeyboardButton,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
)

from config import (
    BOT_TOKEN,
    BOT_USERNAME,
    CHANNEL,
    DOWNLOAD_DIR,
    ADMIN_IDS,
)

from downloader import download_video, DownloadError
from music import (
    get_lyrics,
    identify_song,
    download_mp3,
    cleanup_file,
)


# =====================================================
# SOZLAMALAR
# =====================================================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)

logger = logging.getLogger("OromginaBot")

if not BOT_TOKEN:
    raise ValueError("BOT_TOKEN topilmadi. Hosting Environment Variables ni tekshiring.")

DOWNLOAD_DIR = str(DOWNLOAD_DIR)
Path(DOWNLOAD_DIR).mkdir(parents=True, exist_ok=True)

DB_FILE = os.getenv("DB_PATH", "oromgina.db")
MAX_UPLOAD = 49 * 1024 * 1024
DOWNLOAD_LIMIT = asyncio.Semaphore(2)

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

USER_MODE = {}
USER_QUALITY = {}
USER_LANG = {}
BUSY_USERS = set()
LAST_ITEMS = {}

LANGS = {
    "uz": {
        "welcome": "Assalomu alaykum! OromginaBot'ga xush kelibsiz. 😊",
        "help": "Instagram yoki YouTube havolasini yuboring.",
        "send_url": "Iltimos, to‘g‘ri Instagram yoki YouTube havolasini yuboring.",
        "processing": "⏳ Yuklab olinmoqda...",
        "error": "❌ Yuklab olishda xatolik yuz berdi.",
        "busy": "⏳ Oldingi so‘rovingiz hali bajarilmoqda.",
        "quality": "Video sifatini tanlang:",
        "music": "Qo‘shiq nomi yoki ijrochisini yuboring.",
        "identify": "Qo‘shiqni aniqlash uchun audio yoki video yuboring.",
        "not_found": "Natija topilmadi.",
        "saved": "⭐ Sevimlilarga saqlandi.",
        "history_empty": "Yuklab olishlar tarixi bo‘sh.",
        "favorites_empty": "Sevimlilar ro‘yxati bo‘sh.",
    },
    "ru": {
        "welcome": "Здравствуйте! Добро пожаловать в OromginaBot. 😊",
        "help": "Отправьте ссылку Instagram или YouTube.",
        "send_url": "Отправьте правильную ссылку Instagram или YouTube.",
        "processing": "⏳ Загружаю...",
        "error": "❌ Ошибка загрузки.",
        "busy": "⏳ Ваш предыдущий запрос ещё выполняется.",
        "quality": "Выберите качество видео:",
        "music": "Отправьте название песни или исполнителя.",
        "identify": "Отправьте аудио или видео для распознавания.",
        "not_found": "Ничего не найдено.",
        "saved": "⭐ Добавлено в избранное.",
        "history_empty": "История загрузок пуста.",
        "favorites_empty": "Избранное пусто.",
    },
    "en": {
        "welcome": "Hello! Welcome to OromginaBot. 😊",
        "help": "Send an Instagram or YouTube link.",
        "send_url": "Please send a valid Instagram or YouTube link.",
        "processing": "⏳ Downloading...",
        "error": "❌ Download failed.",
        "busy": "⏳ Your previous request is still running.",
        "quality": "Choose video quality:",
        "music": "Send a song title or artist.",
        "identify": "Send audio or video to identify the song.",
        "not_found": "No result found.",
        "saved": "⭐ Added to favorites.",
        "history_empty": "Download history is empty.",
        "favorites_empty": "Favorites are empty.",
    },
}


def tr(user_id, key):
    lang = USER_LANG.get(user_id, "uz")
    return LANGS.get(lang, LANGS["uz"]).get(key, key)


# =====================================================
# KLAVIATURALAR
# =====================================================

def main_keyboard():
    return ReplyKeyboardMarkup(
        keyboard=[
            [
                KeyboardButton(text="🎵 Musiqa"),
                KeyboardButton(text="🎬 Video"),
            ],
            [
                KeyboardButton(text="🔎 Qo‘shiq qidirish"),
                KeyboardButton(text="🎧 Qo‘shiqni aniqlash"),
            ],
            [
                KeyboardButton(text="⭐ Sevimlilar"),
                KeyboardButton(text="📥 Tarix"),
            ],
            [
                KeyboardButton(text="📱 QR kod"),
                KeyboardButton(text="🌐 Til"),
            ],
            [
                KeyboardButton(text="ℹ️ Yordam"),
            ],
        ],
        resize_keyboard=True,
    )


def quality_keyboard():
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="360p", callback_data="quality:360"),
                InlineKeyboardButton(text="480p", callback_data="quality:480"),
            ],
            [
                InlineKeyboardButton(text="720p", callback_data="quality:720"),
                InlineKeyboardButton(text="1080p", callback_data="quality:1080"),
            ],
            [
                InlineKeyboardButton(
                    text="Eng yaxshi", callback_data="quality:best"
                ),
            ],
        ]
    )


def language_keyboard():
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🇺🇿 O‘zbekcha", callback_data="lang:uz")],
            [InlineKeyboardButton(text="🇷🇺 Русский", callback_data="lang:ru")],
            [InlineKeyboardButton(text="🇬🇧 English", callback_data="lang:en")],
        ]
    )


def favorite_keyboard():
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="⭐ Sevimlilarga saqlash",
                    callback_data="favorite:last",
                )
            ]
        ]
    )


# =====================================================
# MA'LUMOTLAR BAZASI
# =====================================================

async def init_db():
    async with aiosqlite.connect(DB_FILE) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                username TEXT,
                full_name TEXT,
                language TEXT DEFAULT 'uz',
                joined_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        await db.execute("""
            CREATE TABLE IF NOT EXISTS downloads (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                title TEXT,
                url TEXT,
                kind TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        await db.execute("""
            CREATE TABLE IF NOT EXISTS favorites (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                title TEXT,
                url TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(user_id, url)
            )
        """)

        await db.commit()


async def register_user(user):
    async with aiosqlite.connect(DB_FILE) as db:
        await db.execute("""
            INSERT INTO users(user_id, username, full_name)
            VALUES (?, ?, ?)
            ON CONFLICT(user_id) DO UPDATE SET
                username=excluded.username,
                full_name=excluded.full_name
        """, (
            user.id,
            user.username or "",
            user.full_name or "",
        ))
        await db.commit()


async def save_download(user_id, title, url, kind):
    async with aiosqlite.connect(DB_FILE) as db:
        await db.execute(
            "INSERT INTO downloads(user_id,title,url,kind) VALUES(?,?,?,?)",
            (user_id, title, url, kind),
        )
        await db.commit()


async def save_favorite(user_id, title, url):
    async with aiosqlite.connect(DB_FILE) as db:
        await db.execute(
            "INSERT OR IGNORE INTO favorites(user_id,title,url) VALUES(?,?,?)",
            (user_id, title, url),
        )
        await db.commit()


async def get_rows(table, user_id, limit=15):
    if table not in ("downloads", "favorites"):
        return []

    async with aiosqlite.connect(DB_FILE) as db:
        cursor = await db.execute(
            f"SELECT title,url FROM {table} WHERE user_id=? "
            "ORDER BY id DESC LIMIT ?",
            (user_id, limit),
        )
        return await cursor.fetchall()


async def get_statistics():
    async with aiosqlite.connect(DB_FILE) as db:
        users = await (await db.execute(
            "SELECT COUNT(*) FROM users"
        )).fetchone()

        downloads = await (await db.execute(
            "SELECT COUNT(*) FROM downloads"
        )).fetchone()

        favorites = await (await db.execute(
            "SELECT COUNT(*) FROM favorites"
        )).fetchone()

    return users[0], downloads[0], favorites[0]


# =====================================================
# YORDAMCHI FUNKSIYALAR
# =====================================================

def extract_url(text):
    if not text:
        return None

    match = re.search(r"https?://[^\s]+", text, re.IGNORECASE)
    if not match:
        return None

    return match.group(0).rstrip(".,!?)\"]'")


def is_admin(user_id):
    return user_id in ADMIN_IDS


async def check_subscription(user_id):
    if not CHANNEL:
        return True

    try:
        member = await bot.get_chat_member(CHANNEL, user_id)
        return member.status in ("member", "administrator", "creator")
    except Exception:
        logger.exception("Obuna tekshirish xatosi")
        return False


async def ask_subscription(message):
    channel_name = CHANNEL.replace("@", "")
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="📢 Kanalga obuna bo‘lish",
                    url=f"https://t.me/{channel_name}",
                )
            ],
            [
                InlineKeyboardButton(
                    text="✅ Tekshirish",
                    callback_data="check_sub",
                )
            ],
        ]
    )
    await message.answer(
        "Botdan foydalanish uchun kanalga obuna bo‘ling.",
        reply_markup=keyboard,
    )


def safe_remove(path):
    if not path:
        return
    try:
        Path(path).unlink(missing_ok=True)
    except Exception:
        logger.exception("Faylni o‘chirishda xatolik")


# =====================================================
# START VA YORDAM
# =====================================================

@dp.message(CommandStart())
async def start_handler(message: Message):
    await register_user(message.from_user)

    if not await check_subscription(message.from_user.id):
        await ask_subscription(message)
        return

    await message.answer(
        tr(message.from_user.id, "welcome"),
        reply_markup=main_keyboard(),
    )


@dp.message(Command("help"))
@dp.message(F.text == "ℹ️ Yordam")
async def help_handler(message: Message):
    await message.answer(
        "📌 <b>OromginaBot imkoniyatlari</b>\n\n"
        "🎬 Instagram va YouTube videolarini yuklash\n"
        "🎵 YouTube havolasidan MP3 olish\n"
        "🔎 Qo‘shiq matnini qidirish\n"
        "🎧 Audio orqali qo‘shiqni aniqlash\n"
        "⭐ Sevimlilar va 📥 yuklashlar tarixi\n"
        "📱 Havola uchun QR-kod yaratish\n\n"
        "Havolani yuboring yoki menyudan xizmatni tanlang.",
        parse_mode="HTML",
        reply_markup=main_keyboard(),
    )


@dp.message(Command("admin"))
async def admin_handler(message: Message):
    if not is_admin(message.from_user.id):
        return

    users, downloads, favorites = await get_statistics()

    await message.answer(
        "🛠 <b>Admin statistikasi</b>\n\n"
        f"👥 Foydalanuvchilar: {users}\n"
        f"📥 Yuklab olishlar: {downloads}\n"
        f"⭐ Sevimlilar: {favorites}",
        parse_mode="HTML",
    )


# =====================================================
# TIL TANLASH
# =====================================================

@dp.message(F.text == "🌐 Til")
async def choose_language(message: Message):
    await message.answer("Tilni tanlang:", reply_markup=language_keyboard())


@dp.callback_query(F.data.startswith("lang:"))
async def language_handler(callback: CallbackQuery):
    lang = callback.data.split(":", 1)[1]

    if lang not in LANGS:
        await callback.answer("Til topilmadi")
        return

    USER_LANG[callback.from_user.id] = lang

    async with aiosqlite.connect(DB_FILE) as db:
        await db.execute(
            "UPDATE users SET language=? WHERE user_id=?",
            (lang, callback.from_user.id),
        )
        await db.commit()

    await callback.message.edit_text("Til o‘zgartirildi.")
    await callback.answer()


# =====================================================
# OBUNANI TEKSHIRISH
# =====================================================

@dp.callback_query(F.data == "check_sub")
async def check_sub_handler(callback: CallbackQuery):
    if await check_subscription(callback.from_user.id):
        await callback.message.answer(
            tr(callback.from_user.id, "welcome"),
            reply_markup=main_keyboard(),
        )
        await callback.answer("Obuna tasdiqlandi!")
    else:
        await callback.answer(
            "Avval kanalga obuna bo‘ling.",
            show_alert=True,
        )


# =====================================================
# VIDEO SIFATINI TANLASH
# =====================================================

@dp.callback_query(F.data.startswith("quality:"))
async def quality_handler(callback: CallbackQuery):
    quality = callback.data.split(":", 1)[1]

    if quality not in ("360", "480", "720", "1080", "best"):
        await callback.answer("Sifat noto‘g‘ri")
        return

    USER_QUALITY[callback.from_user.id] = quality

    await callback.message.edit_text(
        f"✅ Tanlangan sifat: {quality}"
    )
    await callback.answer("Sifat saqlandi")


# =====================================================
# VIDEO / MUSIQA REJIMLARI
# =====================================================

@dp.message(F.text == "🎬 Video")
async def video_mode(message: Message):
    USER_MODE[message.from_user.id] = "video"
    await message.answer(
        "🎬 Video havolasini yuboring.\n\nSifatni tanlang:",
        reply_markup=quality_keyboard(),
    )


@dp.message(F.text == "🎵 Musiqa")
async def audio_mode(message: Message):
    USER_MODE[message.from_user.id] = "audio"
    await message.answer(
        "🎵 MP3 olish uchun YouTube havolasini yuboring."
    )


@dp.message(F.text == "🔎 Qo‘shiq qidirish")
async def music_search_mode(message: Message):
    USER_MODE[message.from_user.id] = "search"
    await message.answer(tr(message.from_user.id, "music"))


@dp.message(F.text == "🎧 Qo‘shiqni aniqlash")
async def identify_mode(message: Message):
    USER_MODE[message.from_user.id] = "identify"
    await message.answer(tr(message.from_user.id, "identify"))


# =====================================================
# VIDEO VA MP3 YUKLASH
# =====================================================

async def process_download(message: Message, url: str, mode: str):
    uid = message.from_user.id

    if uid in BUSY_USERS:
        await message.answer(tr(uid, "busy"))
        return

    BUSY_USERS.add(uid)
    status = await message.answer(tr(uid, "processing"))
    file_path = None

    try:
        async with DOWNLOAD_LIMIT:
            if mode == "audio":
                result = await download_mp3(url)

                if not isinstance(result, dict) or result.get("error"):
                    raise RuntimeError(
                        result.get("error", "MP3 yuklab bo‘lmadi")
                        if isinstance(result, dict)
                        else "MP3 natijasi noto‘g‘ri"
                    )

                file_path = result.get("path")
                title = result.get("title") or "Audio"

            else:
                temp_dir = tempfile.mkdtemp(prefix="oromgina_")

                try:
                    file_path, title = await asyncio.to_thread(
                        download_video,
                        url,
                        temp_dir,
                        USER_QUALITY.get(uid, "best"),
                    )
                except Exception:
                    shutil.rmtree(temp_dir, ignore_errors=True)
                    raise

            file_path = str(file_path)

            if not os.path.isfile(file_path):
                raise FileNotFoundError("Yuklangan fayl topilmadi.")

            size = os.path.getsize(file_path)
            if size > MAX_UPLOAD:
                raise RuntimeError(
                    "Fayl Telegram orqali yuborish uchun juda katta."
                )

            if mode == "audio":
                await message.answer_audio(
                    FSInputFile(file_path),
                    title=str(title)[:64],
                    caption="🎵 OromginaBot",
                    reply_markup=favorite_keyboard(),
                )
                kind = "audio"
            else:
                await message.answer_video(
                    FSInputFile(file_path),
                    caption=f"🎬 {html.escape(str(title))}\n\n"
                            f"🤖 @{BOT_USERNAME}",
                    reply_markup=favorite_keyboard(),
                    supports_streaming=True,
                )
                kind = "video"

            LAST_ITEMS[uid] = {
                "title": str(title),
                "url": url,
            }

            await save_download(uid, str(title), url, kind)

            try:
                await status.delete()
            except Exception:
                pass

    except Exception as error:
        logger.exception("Yuklash xatosi")
        await message.answer(
            f"{tr(uid, 'error')}\n\n"
            f"<code>{html.escape(str(error)[:700])}</code>",
            parse_mode="HTML",
        )
    finally:
        if file_path:
            safe_remove(file_path)

            parent = Path(file_path).parent
            if parent.name.startswith("oromgina_"):
                shutil.rmtree(parent, ignore_errors=True)

        BUSY_USERS.discard(uid)


# =====================================================
# HAVOLALARNI QABUL QILISH
# =====================================================

@dp.message(F.text)
async def text_router(message: Message):
    uid = message.from_user.id
    text = (message.text or "").strip()

    await register_user(message.from_user)

    if not await check_subscription(uid):
        await ask_subscription(message)
        return

    if text == "⭐ Sevimlilar":
        await show_favorites(message)
        return

    if text == "📥 Tarix":
        await show_history(message)
        return

    if text == "📱 QR kod":
        await message.answer(
            "QR-kod yaratish uchun havolani yuboring."
        )
        USER_MODE[uid] = "qr"
        return

    if text.startswith("/"):
        return

    url = extract_url(text)

    if url:
        if USER_MODE.get(uid) == "qr":
            await create_qr(message, url)
            USER_MODE.pop(uid, None)
            return

        if not re.match(
            r"^https?://(www\.)?(youtube\.com|youtu\.be|instagram\.com)/",
            url,
            re.IGNORECASE,
        ):
            await message.answer(tr(uid, "send_url"))
            return

        mode = USER_MODE.get(uid, "video")
        if mode not in ("audio", "video"):
            mode = "video"

        await process_download(message, url, mode)
        return

    mode = USER_MODE.get(uid)

    if mode == "search":
        await search_music(message, text)
        return

    if mode == "identify":
        await message.answer(tr(uid, "identify"))
       

        return

    await message.answer(
        "Menyudan kerakli xizmatni tanlang yoki Instagram/YouTube havolasini yuboring.",
        reply_markup=main_keyboard(),
    )


# =====================================================
# SEVIMLILAR VA YUKLASHLAR TARIXI
# =====================================================

async def show_favorites(message: Message):
    rows = await get_rows("favorites", message.from_user.id)

    if not rows:
        await message.answer(tr(message.from_user.id, "favorites_empty"))
        return

    body = "⭐ <b>Sevimlilar</b>\n\n"

    for index, (title, url) in enumerate(rows, 1):
        body += (
            f"{index}. {html.escape(str(title))}\n"
            f'<a href="{html.escape(str(url), quote=True)}">Havolani ochish</a>\n\n'
        )

    await message.answer(body, parse_mode="HTML", disable_web_page_preview=True)


async def show_history(message: Message):
    rows = await get_rows("downloads", message.from_user.id)

    if not rows:
        await message.answer(tr(message.from_user.id, "history_empty"))
        return

    body = "📥 <b>Yuklab olishlar tarixi</b>\n\n"

    for index, (title, url) in enumerate(rows, 1):
        body += (
            f"{index}. {html.escape(str(title))}\n"
            f'<a href="{html.escape(str(url), quote=True)}">Havolani ochish</a>\n\n'
        )

    await message.answer(body, parse_mode="HTML", disable_web_page_preview=True)


# =====================================================
# SEVIMLILARGA SAQLASH
# =====================================================

@dp.callback_query(F.data == "favorite:last")
async def favorite_last_handler(callback: CallbackQuery):
    uid = callback.from_user.id
    item = LAST_ITEMS.get(uid)

    if not item:
        await callback.answer("Saqlash uchun ma'lumot topilmadi.", show_alert=True)
        return

    await save_favorite(uid, item["title"], item["url"])
    await callback.answer("Sevimlilarga saqlandi!", show_alert=True)


# =====================================================
# QR-KOD
# =====================================================

async def create_qr(message: Message, url: str):
    file_path = None

    try:
        file = tempfile.NamedTemporaryFile(
            suffix=".png",
            prefix="oromgina_qr_",
            delete=False,
        )
        file_path = file.name
        file.close()

        qr = qrcode.make(url)
        qr.save(file_path)

        await message.answer_photo(
            FSInputFile(file_path),
            caption="📱 Havolangiz uchun QR-kod",
        )

    except Exception:
        logger.exception("QR yaratishda xatolik")
        await message.answer("QR-kod yaratishda xatolik yuz berdi.")

    finally:
        safe_remove(file_path)


# =====================================================
# QO'SHIQ QIDIRISH VA MATNI
# =====================================================

async def search_music(message: Message, query: str):
    query = query.strip()

    if not query:
        await message.answer("Qo‘shiq nomini yoki ijrochi ismini yuboring.")
        return

    status = await message.answer("🔎 Qo‘shiq qidirilmoqda...")

    try:
        result = await get_lyrics(query)

        if not result:
            await message.answer(
                "Qo‘shiq matni topilmadi.\n"
                "Boshqa nom yoki ijrochi bilan urinib ko‘ring."
            )
            return

        if isinstance(result, dict):
            title = result.get("title") or query
            artist = result.get("artist") or "Noma'lum ijrochi"
            lyrics = result.get("lyrics") or ""
        else:
            title = query
            artist = "Noma'lum ijrochi"
            lyrics = str(result)

        body = (
            f"🎵 <b>{html.escape(str(title))}</b>\n"
            f"👤 {html.escape(str(artist))}\n\n"
        )

        if lyrics:
            body += "📜 " + html.escape(str(lyrics)[:3000])
        else:
            body += "Qo‘shiq matni topilmadi."

        await message.answer(body, parse_mode="HTML")

        search_url = (
            "https://www.youtube.com/results?search_query="
            + quote_plus(f"{title} {artist}")
        )

        keyboard = InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(
                        text="▶️ YouTube'dan qidirish",
                        url=search_url,
                    )
                ]
            ]
        )

        await message.answer(
            "Qo‘shiqni tinglash uchun:",
            reply_markup=keyboard,
        )

    except Exception:
        logger.exception("Musiqa qidirish xatosi")
        await message.answer("Qidirishda xatolik yuz berdi.")

    finally:
        try:
            await status.delete()
        except Exception:
            pass


# =====================================================
# TELEGRAMDAN AUDIO/VIDEO FAYLNI OLISH
# =====================================================

async def download_tg_file(file_id: str, suffix: str):
    file_path = None

    try:
        telegram_file = await bot.get_file(file_id)

        temp = tempfile.NamedTemporaryFile(
            suffix=suffix,
            prefix="oromgina_identify_",
            delete=False,
        )
        file_path = temp.name
        temp.close()

        await bot.download_file(
            telegram_file.file_path,
            destination=file_path,
        )

        return file_path

    except Exception:
        logger.exception("Telegram faylini yuklab olishda xatolik")
        safe_remove(file_path)
        return None


# =====================================================
# AUDIO ORQALI QO'SHIQNI ANIQLASH
# =====================================================

@dp.message(F.audio | F.voice | F.video | F.document)
async def incoming_media(message: Message):
    uid = message.from_user.id

    if not await check_subscription(uid):
        await ask_subscription(message)
        return

    if USER_MODE.get(uid) != "identify":
        await message.answer(
            "Qo‘shiqni aniqlash uchun avval menyudan "
            "🎧 «Qo‘shiqni aniqlash» tugmasini bosing."
        )
        return

    source_path = None
    audio_path = None
    status = await message.answer("🎧 Audio tahlil qilinmoqda...")

    try:
        if message.audio:
            source_path = await download_tg_file(
                message.audio.file_id, ".mp3"
            )

        elif message.voice:
            source_path = await download_tg_file(
                message.voice.file_id, ".ogg"
            )

        elif message.video:
            source_path = await download_tg_file(
                message.video.file_id, ".mp4"
            )

        elif message.document:
            suffix = Path(
                message.document.file_name or "media.bin"
            ).suffix or ".bin"

            source_path = await download_tg_file(
                message.document.file_id, suffix
            )

        if not source_path:
            await message.answer("Faylni yuklab bo‘lmadi.")
            return

        if os.path.getsize(source_path) > MAX_UPLOAD:
            await message.answer("Fayl hajmi juda katta.")
            return

        audio_path = source_path

        if source_path.lower().endswith((".mp4", ".mov", ".mkv", ".webm")):
            if not shutil.which("ffmpeg"):
                await message.answer(
                    "Serverda FFmpeg mavjud emas. "
                    "Hozircha audio fayl yuborib ko‘ring."
                )
                return

            audio_path = str(
                Path(source_path).with_suffix(".mp3")
            )

            process = await asyncio.create_subprocess_exec(
                "ffmpeg",
                "-y",
                "-i", source_path,
                "-vn",
                "-acodec", "libmp3lame",
                "-b:a", "128k",
                audio_path,
                stdout=asyncio.subprocess.DEVNULL,
                stderr=asyncio.subprocess.DEVNULL,
            )

            await process.wait()

            if process.returncode != 0 or not os.path.isfile(audio_path):
                await message.answer("Videodan audio ajratib bo‘lmadi.")
                return

        result = await identify_song(audio_path)

        if not result or (isinstance(result, dict) and result.get("error")):
            await message.answer(
                "Qo‘shiq aniqlanmadi. Boshqa audio yuborib ko‘ring."
            )
            return

        if isinstance(result, dict):
            title = result.get("title") or "Noma'lum"
            artist = result.get("artist") or "Noma'lum"
            album = result.get("album") or ""
            song_url = result.get("song_link") or ""
        else:
            title = str(result)
            artist = "Noma'lum"
            album = ""
            song_url = ""

        body = (
            "🎵 <b>Qo‘shiq aniqlandi!</b>\n\n"
            f"🎶 Nomi: {html.escape(str(title))}\n"
            f"👤 Ijrochi: {html.escape(str(artist))}\n"
        )

        if album:
            body += f"💿 Albom: {html.escape(str(album))}\n"

        if song_url:
            body += (
                f'\n<a href="{html.escape(str(song_url), quote=True)}">'
                "Qo‘shiqni ochish</a>"
            )

        await message.answer(body, parse_mode="HTML")

    except Exception:
        logger.exception("Qo‘shiqni aniqlashda xatolik")
        await message.answer(
            "Aniqlashda xatolik yuz berdi. Keyinroq urinib ko‘ring."
        )

    finally:
        if source_path:
            safe_remove(source_path)

        if audio_path and audio_path != source_path:
            safe_remove(audio_path)

        try:
            await status.delete()
        except Exception:
            pass


# =====================================================
# BOTNI ISHGA TUSHIRISH
# =====================================================

async def main():
    await init_db()

    logger.info("OromginaBot ishga tushmoqda...")

    try:
        await bot.delete_webhook(drop_pending_updates=True)
        await dp.start_polling(bot)

    finally:
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
    
