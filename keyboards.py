
from telebot import types


# ASOSIY MENYU
def main_menu():
    keyboard = types.ReplyKeyboardMarkup(
        resize_keyboard=True,
        row_width=2
    )

    keyboard.add(
        types.KeyboardButton("📥 Video yuklash"),
        types.KeyboardButton("🎵 Musiqa qidirish")
    )

    keyboard.add(
        types.KeyboardButton("🎧 Musiqa aniqlash"),
        types.KeyboardButton("📝 Qo‘shiq matni")
    )

    keyboard.add(
        types.KeyboardButton("⭐ Sevimlilar"),
        types.KeyboardButton("📚 Tarix")
    )

    keyboard.add(
        types.KeyboardButton("⚙️ Sozlamalar"),
        types.KeyboardButton("ℹ️ Yordam")
    )

    return keyboard


# VIDEO SIFATINI TANLASH
def quality_keyboard():
    keyboard = types.InlineKeyboardMarkup(row_width=2)

    buttons = [
        types.InlineKeyboardButton(
            "360p",
            callback_data="quality:360"
        ),
        types.InlineKeyboardButton(
            "480p",
            callback_data="quality:480"
        ),
        types.InlineKeyboardButton(
            "720p HD",
            callback_data="quality:720"
        ),
        types.InlineKeyboardButton(
            "1080p Full HD",
            callback_data="quality:1080"
        ),
        types.InlineKeyboardButton(
            "⭐ Eng yaxshi sifat",
            callback_data="quality:best"
        )
    ]

    keyboard.add(*buttons)
    return keyboard


# MUSIQA QIDIRISH NATIJALARI
def music_results_keyboard(results):
    keyboard = types.InlineKeyboardMarkup(row_width=1)

    for index, item in enumerate(results[:8]):
        title = item.get("title", "Noma’lum musiqa")

        keyboard.add(
            types.InlineKeyboardButton(
                f"🎵 {title[:45]}",
                callback_data=f"music:{index}"
            )
        )

    return keyboard


# ORQAGA QAYTISH
def back_keyboard():
    keyboard = types.ReplyKeyboardMarkup(
        resize_keyboard=True
    )

    keyboard.add(
        types.KeyboardButton("⬅️ Orqaga"),
        types.KeyboardButton("🏠 Bosh menyu")
    )

    return keyboard


# ADMIN MENYUSI
def admin_keyboard():
    keyboard = types.ReplyKeyboardMarkup(
        resize_keyboard=True,
        row_width=2
    )

    keyboard.add(
        types.KeyboardButton("📊 Statistika"),
        types.KeyboardButton("👥 Foydalanuvchilar")
    )

    keyboard.add(
        types.KeyboardButton("📢 Xabar yuborish"),
        types.KeyboardButton("🚫 Bloklash")
    )

    keyboard.add(
        types.KeyboardButton("🏠 Bosh menyu")
    )

    return keyboard


# TIL TANLASH
def language_keyboard():
    keyboard = types.InlineKeyboardMarkup(row_width=2)

    keyboard.add(
        types.InlineKeyboardButton(
            "🇺🇿 O‘zbekcha",
            callback_data="lang:uz"
        ),
        types.InlineKeyboardButton(
            "🇷🇺 Русский",
            callback_data="lang:ru"
        ),
        types.InlineKeyboardButton(
            "🇬🇧 English",
            callback_data="lang:en"
        )
    )

    return keyboard
  
