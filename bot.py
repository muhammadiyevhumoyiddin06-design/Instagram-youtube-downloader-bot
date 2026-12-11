import asyncio
import html
import logging
import os
import re
import shutil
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
)

from keyboards import (
    main_keyboard,
    quality_keyboard,
    favorite_keyboard,
    subscription_keyboard,
)


# ==========================================
# LOGGING
# ==========================================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)

logger = logging.getLogger("OromginaBot")

# ==========================================
# BOT SOZLAMALARI
# ==========================================

if not BOT_TOKEN:
    raise ValueError(
        "BOT_TOKEN topilmadi. Hosting sozlamalarini tekshiring."
    )

DOWNLOAD_DIR = str(DOWNLOAD_DIR)

Path(DOWNLOAD_DIR).mkdir(
    parents=True,
    exist_ok=True,
)

DB_FILE = os.getenv(
    "DB_PATH",
    "oromgina.db",
)

MAX_UPLOAD = 49 * 1024 * 1024

DOWNLOAD_LIMIT = asyncio.Semaphore(2)

bot = Bot(token=BOT_TOKEN)

dp = Dispatcher()

USER_MODE = {}
USER_QUALITY = {}
BUSY_USERS = set()
LAST_ITEMS = {}
def main_keyboard():
    return ReplyKeyboardMarkup(
        keyboard=[
            [
                KeyboardButton(text="🎬 Video yuklash"),
                KeyboardButton(text="🎵 MP3 yuklash"),
            ],
            [
                KeyboardButton(text="🔎 Qo‘shiq qidirish"),
                KeyboardButton(text="🎧 Qo‘shiqni aniqlash"),
            ],
            [
                KeyboardButton(text="⭐ Sevimlilar"),
                KeyboardButton(text="📥 Yuklashlar tarixi"),
            ],
            [
                KeyboardButton(text="📱 QR-kod"),
                KeyboardButton(text="ℹ️ Yordam"),
            ],
        ],
        resize_keyboard=True,
    )


def quality_keyboard():
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="360p",
                    callback_data="quality:360",
                ),
                InlineKeyboardButton(
                    text="480p",
                    callback_data="quality:480",
                ),
            ],
            [
                InlineKeyboardButton(
                    text="720p",
                    callback_data="quality:720",
                ),
                InlineKeyboardButton(
                    text="1080p",
                    callback_data="quality:1080",
                ),
            ],
            [
                InlineKeyboardButton(
                    text="Eng yaxshi sifat",
                    callback_data="quality:best",
                ),
            ],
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
    async def init_db():
    async with aiosqlite.connect(DB_FILE) as db:

        await db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                username TEXT DEFAULT '',
                full_name TEXT DEFAULT '',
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
            INSERT INTO users(
                user_id,
                username,
                full_name
            )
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
            """
            INSERT INTO downloads(
                user_id,
                title,
                url,
                kind
            )
            VALUES (?, ?, ?, ?)
            """,
            (user_id, title, url, kind),
        )
        await db.commit()


async def save_favorite(user_id, title, url):
    async with aiosqlite.connect(DB_FILE) as db:
        await db.execute(
            """
            INSERT OR IGNORE INTO favorites(
                user_id,
                title,
                url
            )
            VALUES (?, ?, ?)
            """,
            (user_id, title, url),
        )
        await db.commit()


async def get_rows(table, user_id, limit=15):
    if table not in ("downloads", "favorites"):
        return []

    async with aiosqlite.connect(DB_FILE) as db:
        cursor = await db.execute(
            f"""
            SELECT title, url
            FROM {table}
            WHERE user_id=?
            ORDER BY id DESC
            LIMIT ?
            """,
            (user_id, limit),
        )

        return await cursor.fetchall()


async def get_statistics():
    async with aiosqlite.connect(DB_FILE) as db:

        users = await (
            await db.execute(
                "SELECT COUNT(*) FROM users"
            )
        ).fetchone()

        downloads = await (
            await db.execute(
                "SELECT COUNT(*) FROM downloads"
            )
        ).fetchone()

        favorites = await (
            await db.execute(
                "SELECT COUNT(*) FROM favorites"
            )
        ).fetchone()

    return users[0], downloads[0], favorites[0]
    def extract_url(text):
    if not text:
        return None

    match = re.search(
        r"https?://[^\s]+",
        text,
        re.IGNORECASE,
    )

    if not match:
        return None

    return match.group(0).rstrip(
        ".,!?)\"]'"
    )


def valid_social_url(url):
    if not url:
        return False

    return bool(
        re.match(
            r"^https?://(www\.|m\.)?"
            r"(youtube\.com|youtu\.be|instagram\.com)/",
            url,
            re.IGNORECASE,
        )
    )


def is_admin(user_id):
    return user_id in ADMIN_IDS


def safe_remove(path):
    if not path:
        return

    try:
        Path(path).unlink(missing_ok=True)
    except Exception:
        logger.exception(
            "Faylni o‘chirishda xatolik"
        )


async def check_subscription(user_id):
    if not CHANNEL:
        return True

    try:
        member = await bot.get_chat_member(
            CHANNEL,
            user_id,
        )

        return member.status in (
            "member",
            "administrator",
            "creator",
        )

    except Exception:
        logger.exception(
            "Obunani tekshirishda xatolik"
        )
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
                    text="✅ Obunani tekshirish",
                    callback_data="check_sub",
                )
            ],
        ]
    )

    await message.answer(
        "Botdan foydalanish uchun kanalga obuna bo‘ling.",
        reply_markup=keyboard,
    )
    @dp.message(CommandStart())
async def start_handler(message: Message):
    await register_user(message.from_user)

    if not await check_subscription(
        message.from_user.id
    ):
        await ask_subscription(message)
        return

    await message.answer(
        "Assalomu alaykum! 😊\n\n"
        "OromginaBot'ga xush kelibsiz!\n\n"
        "🎬 Instagram va YouTube videolarini yuklang.\n"
        "🎵 YouTube musiqalarini MP3 shaklida oling.\n"
        "🔎 Qo‘shiqlarni nomi yoki ijrochisi orqali qidiring.\n"
        "🎧 Audio orqali qo‘shiqni aniqlang.\n"
        "📱 Havolalardan QR-kod yarating.\n\n"
        "Kerakli xizmatni menyudan tanlang.",
        reply_markup=main_keyboard(),
    )


@dp.message(Command("help"))
@dp.message(F.text == "ℹ️ Yordam")
async def help_handler(message: Message):
    await message.answer(
        "📌 <b>OromginaBot yordam bo‘limi</b>\n\n"
        "🎬 <b>Video yuklash</b> — Instagram yoki YouTube havolasini yuboring.\n"
        "🎵 <b>MP3 yuklash</b> — YouTube havolasini yuboring.\n"
        "🔎 <b>Qo‘shiq qidirish</b> — qo‘shiq nomi yoki ijrochisini yozing.\n"
        "🎧 <b>Qo‘shiqni aniqlash</b> — audio yoki video yuboring.\n"
        "📱 <b>QR-kod</b> — havolani yuboring.\n"
        "⭐ <b>Sevimlilar</b> — saqlangan havolalarni ko‘ring.\n"
        "📥 <b>Tarix</b> — yuklashlar tarixini ko‘ring.",
        parse_mode="HTML",
        reply_markup=main_keyboard(),
    )


@dp.message(Command("admin"))
async def admin_handler(message: Message):
    if not is_admin(message.from_user.id):
        return

    users, downloads, favorites = (
        await get_statistics()
    )

    await message.answer(
        "🛠 <b>Admin statistikasi</b>\n\n"
        f"👥 Foydalanuvchilar: {users}\n"
        f"📥 Yuklashlar: {downloads}\n"
        f"⭐ Sevimlilar: {favorites}",
        parse_mode="HTML",
        )
    @dp.callback_query(F.data == "check_sub")
async def check_sub_handler(
    callback: CallbackQuery,
):
    if await check_subscription(
        callback.from_user.id
    ):
        await callback.message.answer(
            "Obuna tasdiqlandi! 😊",
            reply_markup=main_keyboard(),
        )

        await callback.answer(
            "Muvaffaqiyatli!"
        )

    else:
        await callback.answer(
            "Avval kanalga obuna bo‘ling.",
            show_alert=True,
        )


@dp.callback_query(F.data.startswith("quality:"))
async def quality_handler(
    callback: CallbackQuery,
):
    quality = callback.data.split(":", 1)[1]

    if quality not in (
        "360",
        "480",
        "720",
        "1080",
        "best",
    ):
        await callback.answer(
            "Sifat noto‘g‘ri tanlangan."
        )
        return

    USER_QUALITY[callback.from_user.id] = quality

    await callback.answer(
        "Video sifati saqlandi."
    )

    await callback.message.answer(
        f"✅ Tanlangan sifat: {quality}"
    )


@dp.message(F.text == "🎬 Video yuklash")
async def video_mode(message: Message):
    USER_MODE[message.from_user.id] = "video"

    await message.answer(
        "🎬 Instagram yoki YouTube video havolasini yuboring.\n\n"
        "Avval video sifatini tanlang:",
        reply_markup=quality_keyboard(),
    )


@dp.message(F.text == "🎵 MP3 yuklash")
async def audio_mode(message: Message):
    USER_MODE[message.from_user.id] = "audio"

    await message.answer(
        "🎵 MP3 yuklash uchun YouTube havolasini yuboring."
    )


@dp.message(F.text == "🔎 Qo‘shiq qidirish")
async def music_search_mode(message: Message):
    USER_MODE[message.from_user.id] = "search"

    await message.answer(
        "🔎 Qo‘shiq nomini yoki ijrochisini yozib yuboring."
    )


@dp.message(F.text == "🎧 Qo‘shiqni aniqlash")
async def identify_mode(message: Message):
    USER_MODE[message.from_user.id] = "identify"

    await message.answer(
        "🎧 Qo‘shiqni aniqlash uchun audio, "
        "ovozli xabar yoki video yuboring."
        )
    async def process_download(
    message: Message,
    url: str,
    mode: str,
):
    uid = message.from_user.id

    if uid in BUSY_USERS:
        await message.answer(
            "⏳ Oldingi so‘rovingiz hali bajarilmoqda."
        )
        return

    BUSY_USERS.add(uid)

    status = await message.answer(
        "⏳ Yuklab olinmoqda. Iltimos, kuting..."
    )

    file_path = None
    temp_dir = None

    try:
        async with DOWNLOAD_LIMIT:

            if mode == "audio":
                result = await download_mp3(url)

                if not isinstance(result, dict):
                    raise RuntimeError(
                        "MP3 yuklash natijasi noto‘g‘ri."
                    )

                if result.get("error"):
                    raise RuntimeError(
                        str(result["error"])
                    )

                file_path = result.get("path")
                temp_dir = result.get("temp_dir")
                title = result.get("title") or "Musiqa"

            else:
                temp_dir = tempfile.mkdtemp(
                    prefix="oromgina_video_",
                    dir=DOWNLOAD_DIR,
                )

                file_path, title = await asyncio.to_thread(
                    download_video,
                    url,
                    temp_dir,
                    USER_QUALITY.get(uid, "best"),
                )

            if not file_path:
                raise FileNotFoundError(
                    "Yuklangan fayl manzili topilmadi."
                )

            file_path = str(file_path)

            if not os.path.isfile(file_path):
                raise FileNotFoundError(
                    "Yuklangan fayl topilmadi."
                )

            size = os.path.getsize(file_path)

            if size <= 0:
                raise RuntimeError(
                    "Yuklangan fayl bo‘sh."
                )

            if size > MAX_UPLOAD:
                raise RuntimeError(
                    "Fayl hajmi Telegram yuborish chegarasidan katta."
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
                    caption=(
                        f"🎬 {html.escape(str(title))}\n\n"
                        f"🤖 @{html.escape(BOT_USERNAME)}"
                    ),
                    reply_markup=favorite_keyboard(),
                    supports_streaming=True,
                )

                kind = "video"

            LAST_ITEMS[uid] = {
                "title": str(title),
                "url": url,
            }

            await save_download(
                uid,
                str(title),
                url,
                kind,
            )

    except DownloadError as error:
        await message.answer(
            "❌ Yuklash amalga oshmadi:\n"
            f"{html.escape(str(error))}"
        )

    except Exception as error:
        logger.exception(
            "Yuklash jarayonida xatolik"
        )

        await message.answer(
            "❌ Yuklashda xatolik yuz berdi.\n\n"
            f"<code>{html.escape(str(error)[:500])}</code>",
            parse_mode="HTML",
        )

    finally:
        if file_path:
            safe_remove(file_path)

        if temp_dir:
            shutil.rmtree(
                temp_dir,
                ignore_errors=True,
            )

        try:
            await status.delete()
        except Exception:
            pass

        BUSY_USERS.discard(uid)
        async def show_favorites(message: Message):
    rows = await get_rows(
        "favorites",
        message.from_user.id,
    )

    if not rows:
        await message.answer(
            "⭐ Sevimlilar ro‘yxati bo‘sh."
        )
        return

    body = "⭐ <b>Sevimlilar</b>\n\n"

    for index, (title, url) in enumerate(rows, 1):
        body += (
            f"{index}. {html.escape(str(title))}\n"
            f'<a href="{html.escape(str(url), quote=True)}">'
            "Havolani ochish</a>\n\n"
        )

    await message.answer(
        body,
        parse_mode="HTML",
        disable_web_page_preview=True,
    )


async def show_history(message: Message):
    rows = await get_rows(
        "downloads",
        message.from_user.id,
    )

    if not rows:
        await message.answer(
            "📥 Yuklashlar tarixi bo‘sh."
        )
        return

    body = "📥 <b>Yuklashlar tarixi</b>\n\n"

    for index, (title, url) in enumerate(rows, 1):
        body += (
            f"{index}. {html.escape(str(title))}\n"
            f'<a href="{html.escape(str(url), quote=True)}">'
            "Havolani ochish</a>\n\n"
        )

    await message.answer(
        body,
        parse_mode="HTML",
        disable_web_page_preview=True,
    )


@dp.message(F.text == "⭐ Sevimlilar")
async def favorites_handler(message: Message):
    await show_favorites(message)


@dp.message(F.text == "📥 Yuklashlar tarixi")
async def history_handler(message: Message):
    await show_history(message)


@dp.callback_query(F.data == "favorite:last")
async def favorite_last_handler(
    callback: CallbackQuery,
):
    uid = callback.from_user.id
    item = LAST_ITEMS.get(uid)

    if not item:
        await callback.answer(
            "Saqlash uchun ma’lumot topilmadi.",
            show_alert=True,
        )
        return

    await save_favorite(
        uid,
        item["title"],
        item["url"],
    )

    await callback.answer(
        "⭐ Sevimlilarga saqlandi!",
        show_alert=True,
    )
    async def create_qr(
    message: Message,
    url: str,
):
    file_path = None

    try:
        temp = tempfile.NamedTemporaryFile(
            suffix=".png",
            prefix="oromgina_qr_",
            delete=False,
        )

        file_path = temp.name
        temp.close()

        qr = qrcode.make(url)
        qr.save(file_path)

        await message.answer_photo(
            FSInputFile(file_path),
            caption="📱 Havolangiz uchun QR-kod tayyor!",
        )

    except Exception:
        logger.exception(
            "QR yaratishda xatolik"
        )

        await message.answer(
            "QR-kod yaratishda xatolik yuz berdi."
        )

    finally:
        safe_remove(file_path)


@dp.message(F.text == "📱 QR-kod")
async def qr_mode(message: Message):
    USER_MODE[message.from_user.id] = "qr"

    await message.answer(
        "📱 QR-kod yaratish uchun havolani yuboring."
)
    async def search_music(
    message: Message,
    query: str,
):
    query = query.strip()

    if len(query) < 2:
        await message.answer(
            "Qo‘shiq nomini yoki ijrochi ismini yozing."
        )
        return

    status = await message.answer(
        "🔎 Qo‘shiq qidirilmoqda..."
    )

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
            artist = result.get("artist") or "Noma’lum ijrochi"
            lyrics = result.get("lyrics") or ""
        else:
            title = query
            artist = "Noma’lum ijrochi"
            lyrics = str(result)

        body = (
            f"🎵 <b>{html.escape(str(title))}</b>\n"
            f"👤 {html.escape(str(artist))}\n\n"
        )

        if lyrics:
            body += (
                "📜 "
                + html.escape(str(lyrics)[:3000])
            )
        else:
            body += "Qo‘shiq matni topilmadi."

        await message.answer(
            body,
            parse_mode="HTML",
        )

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
        logger.exception(
            "Musiqa qidirish xatosi"
        )

        await message.answer(
            "Qidirishda xatolik yuz berdi. Keyinroq urinib ko‘ring."
        )

    finally:
        try:
            await status.delete()
        except Exception:
            pass
            async def download_tg_file(
    file_id: str,
    suffix: str,
):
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
        logger.exception(
            "Telegram faylini yuklab olishda xatolik"
        )

        safe_remove(file_path)
        return None
        @dp.message(
    F.audio | F.voice | F.video | F.document
)
async def incoming_media(message: Message):
    uid = message.from_user.id

    if not await check_subscription(uid):
        await ask_subscription(message)
        return

    if USER_MODE.get(uid) != "identify":
        await message.answer(
            "🎧 Avval menyudan "
            "«Qo‘shiqni aniqlash» tugmasini bosing."
        )
        return

    source_path = None
    audio_path = None

    status = await message.answer(
        "🎧 Audio tahlil qilinmoqda..."
    )

    try:
        if message.audio:
            source_path = await download_tg_file(
                message.audio.file_id,
                ".mp3",
            )

        elif message.voice:
            source_path = await download_tg_file(
                message.voice.file_id,
                ".ogg",
            )

        elif message.video:
            source_path = await download_tg_file(
                message.video.file_id,
                ".mp4",
            )

        elif message.document:
            suffix = Path(
                message.document.file_name or "media.bin"
            ).suffix or ".bin"

            source_path = await download_tg_file(
                message.document.file_id,
                suffix,
            )

        if not source_path:
            await message.answer(
                "Faylni yuklab bo‘lmadi."
            )
            return

        if os.path.getsize(source_path) > MAX_UPLOAD:
            await message.answer(
                "Fayl hajmi juda katta."
            )
            return

        audio_path = source_path

        if source_path.lower().endswith(
            (".mp4", ".mov", ".mkv", ".webm")
        ):
            if not shutil.which("ffmpeg"):
                await message.answer(
                    "Serverda FFmpeg mavjud emas. "
                    "Audio fayl yuborib ko‘ring."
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

            if (
                process.returncode != 0
                or not os.path.isfile(audio_path)
            ):
                await message.answer(
                    "Videodan audio ajratib bo‘lmadi."
                )
                return

        result = await identify_song(audio_path)

        if not result or (
            isinstance(result, dict)
            and result.get("error")
        ):
            error_text = (
                result.get("error")
                if isinstance(result, dict)
                else None
            )

            await message.answer(
                "Qo‘shiq aniqlanmadi.\n"
                + (
                    html.escape(str(error_text))
                    if error_text
                    else "Boshqa audio yuborib ko‘ring."
                )
            )
            return

        title = result.get("title") or "Noma’lum"
        artist = result.get("artist") or "Noma’lum"
        album = result.get("album") or ""
        song_url = result.get("spotify") or ""

        body = (
            "🎵 <b>Qo‘shiq aniqlandi!</b>\n\n"
            f"🎶 Nomi: {html.escape(str(title))}\n"
            f"👤 Ijrochi: {html.escape(str(artist))}\n"
        )

        if album:
            body += (
                f"💿 Albom: {html.escape(str(album))}\n"
            )

        if song_url:
            body += (
                f'\n<a href="{html.escape(str(song_url), quote=True)}">'
                "Qo‘shiqni ochish</a>"
            )

        await message.answer(
            body,
            parse_mode="HTML",
        )

    except Exception:
        logger.exception(
            "Qo‘shiqni aniqlashda xatolik"
        )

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
            @dp.message(F.text)
async def text_router(message: Message):
    uid = message.from_user.id
    text = (message.text or "").strip()

    await register_user(message.from_user)

    if not await check_subscription(uid):
        await ask_subscription(message)
        return

    if text.startswith("/"):
        return

    url = extract_url(text)
    mode = USER_MODE.get(uid)

    if url:
        if mode == "qr":
            await create_qr(message, url)
            USER_MODE.pop(uid, None)
            return

        if not valid_social_url(url):
            await message.answer(
                "❌ Instagram yoki YouTube havolasini yuboring."
            )
            return

        if mode not in ("audio", "video"):
            mode = "video"

        await process_download(
            message,
            url,
            mode,
        )
        return

    if mode == "search":
        await search_music(
            message,
            text,
        )
        return

    await message.answer(
        "Menyudan kerakli xizmatni tanlang yoki "
        "Instagram/YouTube havolasini yuboring.",
        reply_markup=main_keyboard(),
    )
    async def main():
    await init_db()

    logger.info(
        "OromginaBot ishga tushmoqda..."
    )

    try:
        await bot.delete_webhook(
            drop_pending_updates=True
        )

        await dp.start_polling(bot)

    finally:
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
    
