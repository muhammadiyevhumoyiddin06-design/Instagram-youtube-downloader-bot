from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, KeyboardButton, ReplyKeyboardMarkup

from texts import BUTTONS


def main_menu(lang):
    b = [KeyboardButton(text=x) for x in BUTTONS[lang]]
    return ReplyKeyboardMarkup(
        keyboard=[b[0:2], b[2:4], b[4:6], b[6:8], b[8:]], resize_keyboard=True
    )


def tracks_keyboard(tracks):
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=t["title"][:60], callback_data=f"m:{t['id']}")]
        for t in tracks
    ])


def fav_keyboard(track_id):
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⭐", callback_data=f"f:{track_id}")]
    ])


lang_keyboard = InlineKeyboardMarkup(inline_keyboard=[[
    InlineKeyboardButton(text="🇺🇿 O'zbek", callback_data="l:uz"),
    InlineKeyboardButton(text="🇷🇺 Русский", callback_data="l:ru"),
    InlineKeyboardButton(text="🇬🇧 English", callback_data="l:en"),
]])
