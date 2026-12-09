
from aiogram.types import (
    ReplyKeyboardMarkup,
    KeyboardButton,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
)


# ASOSIY MENYU
def main_menu():
    return ReplyKeyboardMarkup(
        keyboard=[
            [
                KeyboardButton(text="📥 Video yuklash"),
                KeyboardButton(text="🎵 Musiqa qidirish"),
            ],
            [
                KeyboardButton(text="🎧 Musiqa aniqlash"),
                KeyboardButton(text="📝 Qo‘shiq matni"),
            ],
            [
                KeyboardButton(text="⭐ Sevimlilar"),
                KeyboardButton(text="📚 Tarix"),
            ],
            [
                KeyboardButton(text="⚙️ Sozlamalar"),
                KeyboardButton(text="ℹ️ Yordam"),
            ],
        ],
        resize_keyboard=True,
    )


# VIDEO SIFATINI TANLASH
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
                    text="720p HD",
                    callback_data="quality:720",
                ),
                InlineKeyboardButton(
                    text="1080p Full HD",
                    callback_data="quality:1080",
                ),
            ],
            [
                InlineKeyboardButton(
                    text="⭐ Eng yaxshi sifat",
                    callback_data="quality:best",
                ),
            ],
        ]
    )


# MUSIQA QIDIRISH NATIJALARI
def music_results_keyboard(results):
    buttons = []

    for index, item in enumerate(results[:8]):
        title = item.get("title", "Noma’lum musiqa")

        buttons.append([
            InlineKeyboardButton(
                text=f"🎵 {title[:45]}",
                callback_data=f"music:{index}",
            )
        ])

    return InlineKeyboardMarkup(inline_keyboard=buttons)


# ORQAGA QAYTISH
def back_keyboard():
    return ReplyKeyboardMarkup(
        keyboard=[
            [
                KeyboardButton(text="⬅️ Orqaga"),
                KeyboardButton(text="🏠 Bosh menyu"),
            ]
        ],
        resize_keyboard=True,
    )


# ADMIN MENYUSI
def admin_keyboard():
    return ReplyKeyboardMarkup(
        keyboard=[
            [
                KeyboardButton(text="📊 Statistika"),
                KeyboardButton(text="👥 Foydalanuvchilar"),
            ],
            [
                KeyboardButton(text="📢 Xabar yuborish"),
                KeyboardButton(text="🚫 Bloklash"),
            ],
            [
                KeyboardButton(text="🏠 Bosh menyu"),
            ],
        ],
        resize_keyboard=True,
    )


# TIL TANLASH
def language_keyboard():
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="🇺🇿 O‘zbekcha",
                    callback_data="lang:uz",
                ),
                InlineKeyboardButton(
                    text="🇷🇺 Русский",
                    callback_data="lang:ru",
                ),
            ],
            [
                InlineKeyboardButton(
                    text="🇬🇧 English",
                    callback_data="lang:en",
                ),
            ],
        ]
                )
    
