import asyncio
import logging
import tempfile

from aiogram import Bot, F, Router
from aiogram.types import CallbackQuery, FSInputFile, Message
from shazamio import Shazam
from yt_dlp import YoutubeDL

from database import add_favorite, add_history, get_lang
from downloader import download
from keyboards import fav_keyboard, tracks_keyboard
from texts import T

router = Router()


def _search(query):
    with YoutubeDL({"quiet": True, "extract_flat": True}) as ydl:
        result = ydl.extract_info(f"ytsearch5:{query}", download=False)
    return [{"id": e["id"], "title": e.get("title") or e["id"]} for e in result["entries"]]


async def search_music(message: Message, query: str):
    t = T[get_lang(message.from_user.id)]
    wait = await message.answer(t["wait"])
    try:
        tracks = await asyncio.to_thread(_search, query)
    except Exception:
        logging.exception("search")
        await wait.edit_text(t["error"])
        return
    if not tracks:
        await wait.edit_text(t["empty"])
        return
    await wait.edit_text(t["choose"], reply_markup=tracks_keyboard(tracks))


@router.callback_query(F.data.startswith("m:"))
async def send_track(call: CallbackQuery):
    t = T[get_lang(call.from_user.id)]
    await call.answer(t["wait"])
    track_id = call.data[2:]
    try:
        with tempfile.TemporaryDirectory() as folder:
            path, title = await download(
                f"https://www.youtube.com/watch?v={track_id}", folder, audio=True)
            await call.message.answer_audio(
                FSInputFile(path), title=title, reply_markup=fav_keyboard(track_id))
        add_history(call.from_user.id, f"🎵 {title}")
    except Exception:
        logging.exception("track")
        await call.message.answer(t["error"])


@router.callback_query(F.data.startswith("f:"))
async def save_favorite(call: CallbackQuery):
    audio = call.message.audio
    add_favorite(call.from_user.id, call.data[2:], (audio and audio.title) or "Audio")
    await call.answer(T[get_lang(call.from_user.id)]["saved"])


@router.message(F.voice | F.audio | F.video | F.video_note)
async def recognize(message: Message, bot: Bot):
    t = T[get_lang(message.from_user.id)]
    media = message.voice or message.audio or message.video or message.video_note
    if (media.file_size or 0) > 20 * 1024 * 1024:
        await message.answer(t["big"])
        return
    wait = await message.answer(t["wait"])
    try:
        with tempfile.TemporaryDirectory() as folder:
            path = f"{folder}/input"
            await bot.download(media, destination=path)
            result = await Shazam().recognize(path)
        track = result.get("track")
        if not track:
            await wait.edit_text(t["empty"])
            return
        name = f"{track.get('subtitle', '')} - {track.get('title', '')}"
        await wait.edit_text(f"🎧 {name}")
        await search_music_for(message, name)
    except Exception:
        logging.exception("shazam")
        await wait.edit_text(t["error"])


async def search_music_for(message: Message, name: str):
    await search_music(message, name)
    
