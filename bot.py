
import os
import telebot
import yt_dlp

TOKEN = os.getenv("BOT_TOKEN")

bot = telebot.TeleBot(TOKEN)

@bot.message_handler(commands=['start'])
def start(message):
    bot.reply_to(
        message,
        "Assalomu alaykum! Instagram yoki YouTube video havolasini yuboring."
    )

@bot.message_handler(func=lambda message: message.text and message.text.startswith("http"))
def download(message):
    url = message.text.strip()
    bot.reply_to(message, "Video yuklanmoqda...")

    try:
        options = {
            'format': 'best[ext=mp4]/best',
            'outtmpl': 'video.%(ext)s'
        }

        with yt_dlp.YoutubeDL(options) as ydl:
            info = ydl.extract_info(url, download=True)
            filename = ydl.prepare_filename(info)

        with open(filename, 'rb') as video:
            bot.send_video(message.chat.id, video)

        os.remove(filename)

    except Exception as e:
        bot.reply_to(message, "Videoni yuklashda xatolik yuz berdi.")

bot.infinity_polling()
