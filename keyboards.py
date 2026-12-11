
from aiogram.types import (
    ReplyKeyboardMarkup,
    KeyboardButton,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
)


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
        input_field_placeholder="Kerakli bo‘limni tanlang..."
    )


def quality_keyboard():
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="360p",
                    callback_data="quality:360"
                ),
                InlineKeyboardButton(
                    text="480p",
                    callback_data="quality:480"
                ),
            ],
            [
                InlineKeyboardButton(
                    text="720p",
                    callback_data="quality:720"
                ),
                InlineKeyboardButton(
                    text="1080p",
                    callback_data="quality:1080"
                ),
            ],
            [
                InlineKeyboardButton(
                    text="Eng yaxshi sifat",
                    callback_data="quality:best"
                ),
            ],
        ]
    )


def favorite_keyboard():
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="⭐ Sevimlilarga qo‘shish",
                    callback_data="favorite:last"
                )
            ]
        ]
    )


def subscription_keyboard(channel):
    channel = channel.strip()
 def admin_keyboard():
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="📊 Statistika",
                    callback_data="admin:stats"
                )
            ],
            [
                InlineKeyboardButton(
                    text="🏠 Asosiy menyu",
                    callback_data="admin:home"
                )
            ],
        ]
     )
    if channel.startswith("@"):
        channel_url = f"https://t.me/{channel[1:]}"
    else:
        channel_url = channel

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="📢 Kanalga obuna bo‘lish",
                    url=channel_url
                )
            ],
            [
                InlineKeyboardButton(
                    text="✅ Obunani tekshirish",
                    callback_data="check_sub"
                )
            ],
        ]
    )
    
