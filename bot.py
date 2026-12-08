
import os
import glob
import logging
import tempfile
import telebot
import yt_dlp

TOKEN = os.getenv("BOT_TOKEN")
if not TOKEN:
    raise ValueError("BOT_TOKEN topilmadi!")

logging.basicConfig(level=logging.INFO)
bot = telebot.TeleBot(TOKEN)

user_modes = {}

keyboard = telebot.types.ReplyKeyboardMarkup(
    resize_keyboard=True,
    row_width=2
)
keyboard.add(
    "🎬 Video yuklash",
    "🎵 Qo'shiq yuklash",
    "📸 Instagram",
    "▶️ YouTube",
    "ℹ️ Yordam",
    "✨ Bot haqida"
)

@bot.message_handler(commands=['start'])
def start(message):
    bot.send_message(
        message.chat.id,
        "🔥 ZO'R MEDIA BOTGA XUSH KELIBSIZ!\n\n"
        "📥 Video va audio yuklash uchun menyudan tanlang.\n\n"
        "⚡ Tezkor va qulay yuklash!",
        reply_markup=keyboard
    )

@bot.message_handler(func=lambda m: m.text in [
    "🎬 Video yuklash",
    "🎵 Qo'shiq yuklash",
    "📸 Instagram",
    "▶️ YouTube"
])
def choose_mode(message):
    text = message.text

    if text == "🎵 Qo'shiq yuklash":
        user_modes[message.chat.id] = "audio"
        bot.send_message(
            message.chat.id,
            "🎵 Qo'shiq havolasini yuboring."
        )
    else:
        user_modes[message.chat.id] = "video"
        bot.send_message(
            message.chat.id,
            "🔗 Video havolasini yuboring."
        )

@bot.message_handler(func=lambda m: m.text == "ℹ️ Yordam")
def help_message(message):
    bot.send_message(
        message.chat.id,
        "📌 FOYDALANISH:\n\n"
        "1. Video yoki qo'shiqni tanlang.\n"
        "2. Havolani yuboring.\n"
        "3. Yuklanishini kuting.\n"
        "4. Tayyor faylni oling!\n\n"
        "⚠️ Faqat ochiq va foydalanishga ruxsat etilgan havolalar."
    )

@bot.message_handler(func=lambda m: m.text == "✨ Bot haqida")
def about(message):
    bot.send_message(
        message.chat.id,
        "🔥 ZO'R MEDIA BOT\n\n"
        "🎬 Video yuklash\n"
        "🎵 Audio yuklash\n"
        "📸 Instagram\n"
        "▶️ YouTube\n\n"
        "Siz uchun qulay media yordamchi!"
    )

@bot.message_handler(func=lambda m: m.text and m.text.startswith("http"))
def download(message):
    chat_id = message.chat.id
    url = message.text.strip()
    mode = user_modes.get(chat_id, "video")

    status = bot.send_message(
        chat_id, "⏳ Yuklanmoqda... Iltimos kuting."
    )

    try:
        with tempfile.TemporaryDirectory() as folder:
            options = {
                "outtmpl": os.path.join(folder, "%(id)s.%(ext)s"),
                "noplaylist": True,
                "quiet": True,
                "retries": 3,
                "socket_timeout": 30,
            }

            if mode == "audio":
                options.update({
                    "format": "bestaudio/best",
                    "postprocessors": [{
                        "key": "FFmpegExtractAudio",
                        "preferredcodec": "mp3",
                        "preferredquality": "192",
                    }],
                })
            else:
                options["format"] = "best[ext=mp4]/best"

            with yt_dlp.YoutubeDL(options) as ydl:
                info = ydl.extract_info(url, download=True)
                original = ydl.prepare_filename(info)

            if mode == "audio":
                filename = os.path.splitext(original)[0] + ".mp3"
            else:
                filename = original

            if not os.path.exists(filename):
                files = glob.glob(os.path.join(folder, "*"))
                if not files:
                    raise Exception("Fayl topilmadi")
                filename = files[0]

            if os.path.getsize(filename) > 49 * 1024 * 1024:
                raise Exception("Fayl hajmi 49 MB dan katta")

            with open(filename, "rb") as media:
                if mode == "audio":
                    bot.send_audio(
                        chat_id, media,
                        title=info.get("title", "Audio")
                    )
                else:
                    bot.send_video(
                        chat_id, media,
                        supports_streaming=True,
                        timeout=120
                    )

        bot.delete_message(chat_id, status.message_id)

    except Exception as e:
        logging.exception("Yuklash xatosi")
        bot.edit_message_text(
            "❌ Yuklash amalga oshmadi.\n\n"
            "Sabab: " + str(e)[:500],
            chat_id,
            status.message_id
        )

bot.infinity_polling(skip_pending=True)
