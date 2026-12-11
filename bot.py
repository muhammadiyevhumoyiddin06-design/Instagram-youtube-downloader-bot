import asyncio
import io
import logging
import tempfile

import qrcode
from aiogram import Bot, Dispatcher, F, Router
from aiogram.filters import CommandStart
from aiogram.types import BufferedInputFile, CallbackQuery, FSInputFile, Message

import admin
import music
from config import BOT_TOKEN
from database import (add_history, add_user, get_favorites, get_history, get_lang,
                      init_db, init_extra, set_lang)
from downloader import download, is_supported
from keyboards import lang_keyboard, main_menu, tracks_keyboard
from texts import ACTIONS, T

router = Router()
modes = {}  # user_id -> tanlangan bo'lim


@router.message(CommandStart())
async def start(message: Message):
    uid = message.from_user.id
    add_user(uid, message.from_user.full_name)
    modes.pop(uid, None)
    lang = get_lang(uid)
    await message.answer(T[lang]["start"], reply_markup=main_menu(lang))


@router.message(F.text.in_(ACTIONS))
async def menu(message: Message):
    uid = message.from_user.id
    t = T[get_lang(uid)]
    action = ACTIONS[message.text]
    modes.pop(uid, None)
    if action == "fav":
        favs = get_favorites(uid)
        await message.answer(t["choose"] if favs else t["empty"],
                             reply_markup=tracks_keyboard(favs) if favs else None)
    elif action == "history":
        await message.answer("\n".join(get_history(uid))[:4000] or t["empty"])
    elif action == "lang":
        await message.answer("🌐", reply_markup=lang_keyboard)
    else:
        modes[uid] = action
        await message.answer(t[action])


@router.callback_query(F.data.in_({"l:uz", "l:ru", "l:en"}))
async def change_lang(call: CallbackQuery):
    lang = call.data[2:]
    set_lang(call.from_user.id, lang)
    await call.answer()
    await call.message.answer(T[lang]["start"], reply_markup=main_menu(lang))


@router.message(F.text & ~F.text.startswith("/"))
async def text(message: Message):
    uid = message.from_user.id
    add_user(uid, message.from_user.full_name)
    t = T[get_lang(uid)]
    mode = modes.get(uid)
    value = message.text.strip()

    if mode == "qr":
        buf = io.BytesIO()
        try:
            qrcode.make(value).save(buf, format="PNG")
        except Exception:
            await message.answer(t["error"])
            return
        await message.answer_photo(BufferedInputFile(buf.getvalue(), "qr.png"))
        return

    if not value.startswith(("http://", "https://")):
        await music.search_music(message, value)
        return
    if not is_supported(value):
        await message.answer(t["bad"])
        return

    audio = mode == "music"
    wait = await message.answer(t["wait"])
    try:
        with tempfile.TemporaryDirectory() as folder:
            path, title = await download(value, folder, audio=audio)
            if audio:
                await message.answer_audio(FSInputFile(path), title=title)
            else:
                await message.answer_video(FSInputFile(path), caption=title[:1000])
        add_history(uid, value)
        await wait.delete()
    except Exception:
        logging.exception("download")
        await wait.edit_text(t["error"])


async def main():
    logging.basicConfig(level=logging.INFO)
    init_db()
    init_extra()
    bot = Bot(BOT_TOKEN)
    dp = Dispatcher()
    dp.include_routers(admin.router, music.router, router)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
    
