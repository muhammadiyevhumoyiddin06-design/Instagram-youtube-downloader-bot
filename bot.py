
import os
import re
import logging
import tempfile
import threading
from pathlib import Path
from urllib.parse import urlparse

import telebot
import yt_dlp

# =========================
# BOT SOZLAMALARI
# =========================

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
BOT_USERNAME = os.getenv("BOT_USERNAME", "").strip().lstrip("@")

ADMIN_IDS = {
    int(x) for x in os.getenv("ADMIN_IDS", "").split(",")
    if x.strip().isdigit()
}

MAX_FILE_SIZE = 49 * 1024 * 1024
MAX_CONCURRENT_DOWNLOADS = 2

if not BOT_TOKEN:
    raise RuntimeError("BOT_TOKEN sozlanmagan!")

bot = telebot.TeleBot(BOT_TOKEN, threaded=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)
logger = logging.getLogger("DownloaderBot")

download_slots = threading.Semaphore(MAX_CONCURRENT_DOWNLOADS)
stats_lock = threading.Lock()

stats = {
    "users": set(),
    "downloads": 0,
    "errors": 0
}

# =========================
# YORDAMCHI FUNKSIYALAR
# =========================

def bot_link():
    if BOT_USERNAME:
        return f"https://t.me/{BOT_USERNAME}"
    return "Botimiz: Telegram orqali"

def valid_url(url):
    try:
        parsed = urlparse(url.strip())
        host = (parsed.hostname or "").lower()

        allowed = (
            host == "youtube.com"
            or host.endswith(".youtube.com")
            or host == "youtu.be"
            or host == "instagram.com"
            or host.endswith(".instagram.com")
        )

        return parsed.scheme == "https" and allowed
    except Exception:
        return False

def clean_title(title):
    title = re.sub(r"[\r\n]+", " ", title or "Video")
    return title[:150]

def add_user(user_id):
    with stats_lock:
        stats["users"].add(user_id)

def add_download():
    with stats_lock:
        stats["downloads"] += 1

def add_error():
    with stats_lock:
        stats["errors"] += 1

def download_video(url, folder):
    options = {
        "format": "best[ext=mp4]/best",
        "outtmpl": str(Path(folder) / "%(id)s.%(ext)s"),
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "socket_timeout": 30,
        "retries": 3,
        "fragment_retries": 3,
        "max_filesize": MAX_FILE_SIZE,
        "restrictfilenames": True,
        "ignoreerrors": False,
    }

    with yt_dlp.YoutubeDL(options) as ydl:
        info = ydl.extract_info(url, download=True)
        if not info:
            raise RuntimeError("Video ma'lumotini olish imkoni bo'lmadi.")

        file_path = Path(ydl.prepare_filename(info))

        if not file_path.exists():
            candidates = list(Path(folder).glob("*"))
            candidates = [p for p in candidates if p.is_file()]
            if not candidates:
                raise RuntimeError("Yuklangan fayl topilmadi.")
            file_path = candidates[0]

        return file_path, clean_title(info.get("title"))

# =========================
# START VA HELP
# =========================

@bot.message_handler(commands=["start"])
def start(message):
    add_user(message.from_user.id)

    text = (
        "👋 Assalomu alaykum!\n\n"
        "🎬 Instagram va YouTube videolarini "
        "yuklab beruvchi botga xush kelibsiz!\n\n"
        "📥 Video havolasini yuboring.\n\n"
        "Qo'llab-quvvatlanadi:\n"
        "• Instagram Reels\n"
        "• Instagram post va videolari\n"
        "• YouTube videolari\n"
        "• YouTube Shorts\n\n"
        "ℹ️ /help — yordam"
    )

    bot.send_message(message.chat.id, text)

@bot.message_handler(commands=["help"])
def help_command(message):
    bot.send_message(
        message.chat.id,
        "📌 FOYDALANISH:\n\n"
        "1. Instagram yoki YouTube havolasini nusxalang.\n"
        "2. Shu botga yuboring.\n"
        "3. Bot videoni yuklab beradi.\n\n"
        "⚠️ Faqat ochiq va foydalanish huquqiga ega "
        "bo'lgan videolarni yuklang.\n\n"
        "🔗 " + bot_link()
    )

# =========================
# ADMIN STATISTIKA
# =========================

@bot.message_handler(commands=["stats"])
def admin_stats(message):
    if message.from_user.id not in ADMIN_IDS:
        return

    with stats_lock:
        users = len(stats["users"])
        downloads = stats["downloads"]
        errors = stats["errors"]

    bot.send_message(
        message.chat.id,
        "📊 BOT STATISTIKASI\n\n"
        f"👥 Foydalanuvchilar: {users}\n"
        f"📥 Yuklangan videolar: {downloads}\n"
        f"❌ Xatolar: {errors}"
    )

# =========================
# VIDEO YUKLASH
# =========================

@bot.message_handler(content_types=["text"])
def handle_url(message):
    add_user(message.from_user.id)

    url = message.text.strip()

    if url.startswith("/"):
        return

    if not valid_url(url):
        bot.reply_to(
            message,
            "❌ Havola noto'g'ri!\n\n"
            "Instagram yoki YouTube havolasini yuboring."
        )
        return

    status = bot.send_message(
        message.chat.id,
        "⏳ Video yuklanmoqda...\n"
        "Iltimos, biroz kuting."
    )

    if not download_slots.acquire(blocking=False):
        bot.edit_message_text(
            "⏳ Hozir server band. Birozdan keyin qayta urinib ko'ring.",
            message.chat.id,
            status.message_id
        )
        return

    try:
        with tempfile.TemporaryDirectory(prefix="video_bot_") as folder:
            file_path, title = download_video(url, folder)

            size = file_path.stat().st_size

            if size > MAX_FILE_SIZE:
                raise RuntimeError(
                    "Video hajmi Telegram bot uchun belgilangan "
                    "chegaradan katta."
                )

            bot.edit_message_text(
                "📤 Video Telegramga yuborilmoqda...",
                message.chat.id,
                status.message_id
            )

            caption = (
                f"🎬 {title}\n\n"
                f"📥 Yuklab olindi!\n"
                f"🔗 {bot_link()}"
            )

            with open(file_path, "rb") as video:
                if file_path.suffix.lower() == ".mp4":
                    bot.send_video(
                        message.chat.id,
                        video,
                        caption=caption[:1024],
                        supports_streaming=True,
                        reply_to_message_id=message.message_id,
                        timeout=180
                    )
                else:
                    bot.send_document(
                        message.chat.id,
                        video,
                        caption=caption[:1024],
                        reply_to_message_id=message.message_id,
                        timeout=180
                    )

            add_download()

            bot.delete_message(
                message.chat.id,
                status.message_id
            )

    except Exception as error:
        add_error()
        logger.exception("Video yuklashda xatolik")

        error_text = str(error).lower()

        if "max-filesize" in error_text or "file is larger" in error_text:
            reason = "Video hajmi juda katta."
        elif "private" in error_text or "login" in error_text:
            reason = "Bu video yopiq yoki tizimga kirishni talab qiladi."
        elif "unsupported url" in error_text:
            reason = "Bu havola qo'llab-quvvatlanmaydi."
        else:
            reason = "Videoni yuklab bo'lmadi. Havolani tekshirib qayta urinib ko'ring."

        try:
            bot.edit_message_text(
                f"❌ Xatolik!\n\n{reason}",
                message.chat.id,
                status.message_id
            )
        except Exception:
            bot.send_message(message.chat.id, f"❌ {reason}")

    finally:
        download_slots.release()

# =========================
# BOTNI ISHGA TUSHIRISH
# =========================

if __name__ == "__main__":
    logger.info("Bot ishga tushdi!")

    bot.infinity_polling(
        skip_pending=True,
        timeout=30,
        long_polling_timeout=30
)
