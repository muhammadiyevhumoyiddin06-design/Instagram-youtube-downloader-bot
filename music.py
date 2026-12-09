
import os
import asyncio
import logging
import aiohttp
import yt_dlp

from pathlib import Path

logger = logging.getLogger("OromginaBot")

AUDD_API_KEY = os.getenv("AUDD_API_KEY", "")


# MUSIQA QIDIRISH
def _search_sync(query, limit=7):
    options = {
        "quiet": True,
        "no_warnings": True,
        "skip_download": True,
        "extract_flat": True,
        "default_search": "ytsearch",
    }

    with yt_dlp.YoutubeDL(options) as ydl:
        data = ydl.extract_info(
            f"ytsearch{limit}:{query}",
            download=False
        )

    results = []

    for item in data.get("entries", []):
        if not item:
            continue

        results.append({
            "title": item.get("title", "Noma'lum"),
            "url": item.get("url") or item.get("webpage_url"),
            "duration": item.get("duration"),
            "uploader": item.get("uploader", "Noma'lum"),
            "thumbnail": item.get("thumbnail"),
        })

    return results


async def search_music(query, limit=7):
    if not query or not query.strip():
        return []

    try:
        return await asyncio.to_thread(
            _search_sync, query.strip(), limit
        )
    except Exception:
        logger.exception("Musiqa qidirish xatosi")
        return []


# MP3 YUKLASH
def _download_sync(url, output_dir):
    os.makedirs(output_dir, exist_ok=True)

    options = {
        "format": "bestaudio/best",
        "outtmpl": os.path.join(
            output_dir, "%(title).100s.%(ext)s"
        ),
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "postprocessors": [{
            "key": "FFmpegExtractAudio",
            "preferredcodec": "mp3",
            "preferredquality": "192",
        }],
    }

    with yt_dlp.YoutubeDL(options) as ydl:
        info = ydl.extract_info(url, download=True)
        filename = ydl.prepare_filename(info)
        mp3_path = str(Path(filename).with_suffix(".mp3"))

    if not os.path.isfile(mp3_path):
        raise FileNotFoundError("MP3 fayli topilmadi")

    return {
        "path": mp3_path,
        "title": info.get("title", "Musiqa"),
        "duration": info.get("duration"),
        "uploader": info.get("uploader", "Noma'lum"),
    }


async def download_mp3(url, output_dir="downloads"):
    try:
        return await asyncio.to_thread(
            _download_sync, url, output_dir
        )
    except Exception:
        logger.exception("MP3 yuklash xatosi")
        return None


# QO'SHIQ MATNINI TOPISH
async def get_lyrics(query):
    url = "https://lrclib.net/api/search"
    timeout = aiohttp.ClientTimeout(total=15)

    try:
        async with aiohttp.ClientSession(
            timeout=timeout
        ) as session:
            async with session.get(
                url,
                params={"q": query},
                headers={"User-Agent": "OromginaBot/1.0"}
            ) as response:

                if response.status != 200:
                    return None

                results = await response.json()

        for item in results:
            lyrics = (
                item.get("plainLyrics")
                or item.get("syncedLyrics")
            )

            if lyrics:
                return {
                    "title": item.get("trackName", query),
                    "artist": item.get("artistName", "Noma'lum"),
                    "album": item.get("albumName", ""),
                    "lyrics": lyrics,
                }

        return None

    except Exception:
        logger.exception("Lyrics qidirish xatosi")
        return None


# AUDIO ORQALI QO'SHIQNI ANIQLASH
async def identify_song(file_path):
    if not AUDD_API_KEY:
        return {"error": "AUDD_API_KEY sozlanmagan"}

    if not os.path.isfile(file_path):
        return None

    timeout = aiohttp.ClientTimeout(total=45)

    try:
        form = aiohttp.FormData()
        form.add_field("api_token", AUDD_API_KEY)

        with open(file_path, "rb") as audio:
            form.add_field(
                "file",
                audio,
                filename="audio.mp3",
                content_type="application/octet-stream"
            )

            async with aiohttp.ClientSession(
                timeout=timeout
            ) as session:
                async with session.post(
                    "https://api.audd.io/",
                    data=form
                ) as response:
                    result = await response.json()

        if result.get("status") != "success":
            return None

        data = result.get("result")

        if not data:
            return None

        return {
            "title": data.get("title"),
            "artist": data.get("artist"),
            "album": data.get("album"),
            "release_date": data.get("release_date"),
            "spotify": data.get("song_link"),
        }

    except Exception:
        logger.exception("Audio aniqlash xatosi")
        return None


# VAQTNI FORMATLASH
def format_duration(seconds):
    if not seconds:
        return "Noma'lum"

    minutes, seconds = divmod(int(seconds), 60)
    hours, minutes = divmod(minutes, 60)

    if hours:
        return f"{hours}:{minutes:02d}:{seconds:02d}"

    return f"{minutes}:{seconds:02d}"
                  
