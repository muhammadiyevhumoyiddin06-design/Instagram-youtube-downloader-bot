
import asyncio
import logging
import os
import re
import shutil
import tempfile
from pathlib import Path
from urllib.parse import quote_plus

import yt_dlp

logger = logging.getLogger("OromginaBot.Music")

MAX_AUDIO_SIZE = 49 * 1024 * 1024
MAX_AUDIO_DURATION = 15 * 60
SOCKET_TIMEOUT = 30
RETRIES = 3

YOUTUBE_SEARCH_URL = "https://www.youtube.com/results?search_query="


def clean_text(value):
    """Matnni xavfsiz va tartibli ko‘rinishga keltiradi."""
    if value is None:
        return ""

    return re.sub(r"\s+", " ", str(value)).strip()


def safe_filename(value):
    """Fayl nomini xavfsizlashtiradi."""
    value = clean_text(value)
    value = re.sub(r'[\\/:*?"<>|]+', "_", value)
    value = value.strip(" ._")

    return (value or "audio")[:100]


def validate_search_query(query):
    """Musiqa qidiruv so‘rovini tekshiradi."""
    query = clean_text(query)

    if len(query) < 2:
        raise ValueError("Qo‘shiq nomini to‘liqroq yozing.")

    if len(query) > 200:
        raise ValueError("Qidiruv matni juda uzun.")

    return query


def make_search_url(query):
    """YouTube qidiruv havolasini yaratadi."""
    query = validate_search_query(query)
    return YOUTUBE_SEARCH_URL + quote_plus(query)
    
def search_music(query: str, limit: int = 5) -> list:
    """YouTube orqali qo‘shiq qidiradi."""

    query = validate_search_query(query)

    options = {
        "quiet": True,
        "no_warnings": True,
        "skip_download": True,
        "extract_flat": True,
        "noplaylist": True,
        "socket_timeout": SOCKET_TIMEOUT,
        "playlistend": max(1, min(limit, 10)),
    }

    try:
        with yt_dlp.YoutubeDL(options) as ydl:
            result = ydl.extract_info(
                "ytsearch" + str(limit) + ":" + query,
                download=False
            )

        entries = result.get("entries") or []
        songs = []

        for item in entries:
            if not item:
                continue

            video_id = item.get("id")
            title = clean_text(item.get("title"))

            if not video_id or not title:
                continue

            songs.append({
                "title": title,
                "artist": clean_text(item.get("channel"))
                          or clean_text(item.get("uploader"))
                          or "Noma’lum",
                "url": "https://www.youtube.com/watch?v=" + video_id,
                "duration": item.get("duration"),
                "thumbnail": item.get("thumbnail"),
            })

        return songs

    except Exception as error:
        logger.exception("Musiqa qidirishda xatolik: %s", error)
        return []


async def get_music_info(query: str) -> list:
    """Asinxron rejimda musiqa qidiradi."""
    return await asyncio.to_thread(search_music, query)


def get_lyrics(query: str):
    """Qo‘shiq matni uchun qidiruv havolasini qaytaradi."""

    query = validate_search_query(query)

    search_query = quote_plus(query + " lyrics")

    return {
        "title": query,
        "lyrics": None,
        "source": "Lyrics qidiruvi",
        "url": "https://www.google.com/search?q=" + search_query,
    }


async def search_lyrics(query: str):
    """Qo‘shiq matni qidiruvini asinxron bajaradi."""
    return await asyncio.to_thread(get_lyrics, query)

def _download_mp3_sync(url: str) -> dict:
    """YouTube havolasidan MP3 yuklaydi."""

    temp_dir = tempfile.mkdtemp(prefix="oromgina_music_")
    folder = Path(temp_dir)

    options = {
        "format": "bestaudio/best",
        "outtmpl": str(folder / "%(title).80s_%(id)s.%(ext)s"),
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "socket_timeout": SOCKET_TIMEOUT,
        "retries": RETRIES,
        "max_filesize": MAX_AUDIO_SIZE,
        "postprocessors": [{
            "key": "FFmpegExtractAudio",
            "preferredcodec": "mp3",
            "preferredquality": "192",
        }],
    }

    try:
        with yt_dlp.YoutubeDL(options) as ydl:
            info = ydl.extract_info(url, download=True)

            if not info:
                raise ValueError("Audio ma’lumoti topilmadi.")

            duration = info.get("duration")

            if duration and duration > MAX_AUDIO_DURATION:
                raise ValueError("Audio 15 daqiqadan uzun.")

            title = clean_text(info.get("title")) or "Noma’lum"

            files = [
                item for item in folder.iterdir()
                if item.is_file() and item.suffix.lower() == ".mp3"
            ]

            if not files:
                raise ValueError(
                    "MP3 fayli tayyorlanmadi. FFmpeg o‘rnatilganini tekshiring."
                )

            audio_path = max(
                files,
                key=lambda item: item.stat().st_size
            )

            if audio_path.stat().st_size > MAX_AUDIO_SIZE:
                raise ValueError("MP3 fayli 49 MB dan katta.")

            return {
                "path": str(audio_path),
                "temp_dir": temp_dir,
                "title": title,
                "artist": clean_text(info.get("artist"))
                          or clean_text(info.get("uploader"))
                          or "Noma’lum",
                "duration": duration,
            }

    except Exception:
        shutil.rmtree(temp_dir, ignore_errors=True)
        raise


async def download_mp3(url: str) -> dict:
    """MP3 yuklashni botning asosiy oqimidan tashqarida bajaradi."""

    return await asyncio.to_thread(_download_mp3_sync, url)


def cleanup_music_file(result: dict):
    """MP3 uchun vaqtinchalik papkani tozalaydi."""

    if not isinstance(result, dict):
        return

    temp_dir = result.get("temp_dir")

    if temp_dir:
        shutil.rmtree(temp_dir, ignore_errors=True)
    
def identify_song(audio_path: str) -> dict:
    """
    Audio orqali qo‘shiqni aniqlash.

    Haqiqiy aniqlash uchun ACRCloud yoki AudD API
    kaliti va xizmat integratsiyasi talab qilinadi.
    """

    path = Path(audio_path)

    if not path.is_file():
        return {
            "success": False,
            "error": "Audio fayli topilmadi.",
        }

    if path.stat().st_size == 0:
        return {
            "success": False,
            "error": "Audio fayli bo‘sh.",
        }

    api_key = os.getenv("AUDD_API_TOKEN", "").strip()

    if not api_key:
        return {
            "success": False,
            "error": (
                "Qo‘shiqni avtomatik aniqlash xizmati "
                "hali sozlanmagan. AUDD_API_TOKEN kerak."
            ),
        }

    return {
        "success": False,
        "error": (
            "AudD API integratsiyasi keyingi bosqichda "
            "sozlanadi."
        ),
    }
    
