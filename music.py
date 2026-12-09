
"""
OromginaBot - Music Engine
Musiqa qidirish, MP3 yuklash, remix, cover,
lyrics va AudD orqali qo'shiqni aniqlash.
Python 3.11+
"""

import os
import re
import asyncio
import logging
import tempfile
import shutil
from pathlib import Path

import aiohttp
import yt_dlp


logger = logging.getLogger("OromginaBot.music")

DOWNLOAD_DIR = Path(os.getenv("DOWNLOAD_DIR", "downloads"))
DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)

AUDD_API_KEY = os.getenv("AUDD_API_KEY", "")
MAX_AUDIO_SIZE = 45 * 1024 * 1024
MAX_DURATION = 900

_download_lock = asyncio.Semaphore(2)
_search_lock = asyncio.Semaphore(3)


# ----------------------------------
# YORDAMCHI FUNKSIYALAR
# ----------------------------------

def clean_text(value, limit=180):
    value = str(value or "")
    value = re.sub(r"[\x00-\x1f\x7f]", "", value)
    value = re.sub(r"\s+", " ", value)
    return value.strip()[:limit]


def format_duration(seconds):
    try:
        seconds = int(seconds)
        if seconds < 0:
            return "Noma'lum"
        hours, rem = divmod(seconds, 3600)
        minutes, seconds = divmod(rem, 60)
        if hours:
            return f"{hours}:{minutes:02d}:{seconds:02d}"
        return f"{minutes}:{seconds:02d}"
    except (TypeError, ValueError):
        return "Noma'lum"


def valid_youtube_url(url):
    if not isinstance(url, str):
        return False

    return bool(re.match(
        r"^https?://(www\.)?"
        r"(youtube\.com|youtu\.be)/",
        url.strip(),
        re.I
    ))


def _base_options():
    return {
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "socket_timeout": 20,
        "retries": 2,
        "fragment_retries": 2,
    }


# ----------------------------------
# MUSIQA QIDIRISH
# ----------------------------------

def _search_sync(query, limit):
    options = {
        **_base_options(),
        "skip_download": True,
        "extract_flat": True,
    }

    with yt_dlp.YoutubeDL(options) as ydl:
        data = ydl.extract_info(
            f"ytsearch{limit}:{query}",
            download=False
        )

    results = []

    for item in data.get("entries", []) or []:
        if not item:
            continue

        video_id = item.get("id")
        if not video_id:
            continue

        results.append({
            "id": video_id,
            "title": clean_text(item.get("title")),
            "url": f"https://www.youtube.com/watch?v={video_id}",
            "duration": item.get("duration"),
            "duration_text": format_duration(
                item.get("duration")
            ),
            "artist": clean_text(
                item.get("uploader")
                or item.get("channel")
                or "Noma'lum"
            ),
            "thumbnail": item.get("thumbnail"),
        })

    return results


async def search_music(query, limit=8):
    query = clean_text(query, 200)

    if len(query) < 2:
        return []

    limit = max(1, min(int(limit), 10))

    async with _search_lock:
        try:
            return await asyncio.to_thread(
                _search_sync,
                query,
                limit
            )
        except Exception:
            logger.exception("Musiqa qidirishda xato")
            return []


# ----------------------------------
# REMIX, COVER VA O'XSHASH MUSIQA
# ----------------------------------

async def search_similar(query, category="similar", limit=6):
    categories = {
        "remix": "remix",
        "cover": "cover version",
        "similar": "similar songs",
        "live": "live performance",
        "acoustic": "acoustic version",
        "slowed": "slowed reverb",
        "sped": "sped up",
    }

    suffix = categories.get(category, "similar songs")
    return await search_music(
        f"{clean_text(query, 150)} {suffix}",
        limit
    )


# ----------------------------------
# MP3 YUKLASH
# ----------------------------------

def _download_sync(url, folder, quality):
    quality = str(quality)

    if quality not in ("128", "192", "256", "320"):
        quality = "192"

    options = {
        **_base_options(),
        "format": "bestaudio/best",
        "outtmpl": str(Path(folder) / "%(id)s.%(ext)s"),
        "max_filesize": MAX_AUDIO_SIZE,
        "match_filter": yt_dlp.utils.match_filter_func(
            f"duration > {MAX_DURATION}"
        ),
        "postprocessors": [{
            "key": "FFmpegExtractAudio",
            "preferredcodec": "mp3",
            "preferredquality": quality,
        }],
    }

    with yt_dlp.YoutubeDL(options) as ydl:
        info = ydl.extract_info(url, download=True)
        filename = ydl.prepare_filename(info)
        mp3_path = str(Path(filename).with_suffix(".mp3"))

    if not os.path.isfile(mp3_path):
        raise FileNotFoundError("MP3 fayli topilmadi")

    size = os.path.getsize(mp3_path)

    if size > MAX_AUDIO_SIZE:
        raise ValueError("Fayl hajmi belgilangan chegaradan katta")

    return {
        "path": mp3_path,
        "title": clean_text(info.get("title", "Musiqa")),
        "artist": clean_text(
            info.get("artist")
            or info.get("uploader")
            or "Noma'lum"
        ),
        "duration": info.get("duration"),
        "duration_text": format_duration(info.get("duration")),
        "size": size,
        "thumbnail": info.get("thumbnail"),
    }


async def download_mp3(url, quality="192"):
    if not valid_youtube_url(url):
        return {"error": "YouTube havolasi noto'g'ri."}

    async with _download_lock:
        folder = tempfile.mkdtemp(
            prefix="oromgina_",
            dir=str(DOWNLOAD_DIR)
        )

        try:
            result = await asyncio.to_thread(
                _download_sync,
                url,
                folder,
                quality
            )
            result["temp_dir"] = folder
            return result

        except Exception as error:
            logger.exception("MP3 yuklash xatosi")
            shutil.rmtree(folder, ignore_errors=True)

            return {
                "error": clean_text(str(error), 300)
            }


# ----------------------------------
# VIDEO YUKLASH
# ----------------------------------

def _video_sync(url, folder, quality):
    formats = {
        "360": "best[height<=360]/best",
        "480": "best[height<=480]/best",
        "720": "best[height<=720]/best",
        "1080": "best[height<=1080]/best",
        "best": "best",
    }

    selected = formats.get(str(quality), formats["best"])

    options = {
        **_base_options(),
        "format": selected,
        "outtmpl": str(Path(folder) / "%(id)s.%(ext)s"),
        "max_filesize": MAX_AUDIO_SIZE,
        "merge_output_format": "mp4",
    }

    with yt_dlp.YoutubeDL(options) as ydl:
        info = ydl.extract_info(url, download=True)
        filename = ydl.prepare_filename(info)

    path = Path(filename)

    if not path.exists():
        candidates = list(Path(folder).glob("*"))
        candidates = [
            p for p in candidates
            if p.is_file() and p.suffix.lower() in (
                ".mp4", ".mkv", ".webm"
            )
        ]
        if not candidates:
            raise FileNotFoundError("Video fayli topilmadi")
        path = candidates[0]

    size = path.stat().st_size

    if size > MAX_AUDIO_SIZE:
        raise ValueError("Video Telegram uchun juda katta")

    return {
        "path": str(path),
        "title": clean_text(info.get("title", "Video")),
        "duration": info.get("duration"),
        "duration_text": format_duration(info.get("duration")),
        "size": size,
    }


async def download_video(url, quality="720"):
    if not valid_youtube_url(url):
        return {"error": "YouTube havolasi noto'g'ri."}

    async with _download_lock:
        folder = tempfile.mkdtemp(
            prefix="oromgina_video_",
            dir=str(DOWNLOAD_DIR)
        )

        try:
            result = await asyncio.to_thread(
                _video_sync,
                url,
                folder,
                quality
            )
            result["temp_dir"] = folder
            return result

        except Exception as error:
            logger.exception("Video yuklash xatosi")
            shutil.rmtree(folder, ignore_errors=True)
            return {"error": clean_text(str(error), 300)}


# ----------------------------------
# QO'SHIQ MATNI - LRCLIB
# ----------------------------------

async def get_lyrics(query):
    query = clean_text(query, 200)

    if not query:
        return None

    url = "https://lrclib.net/api/search"

    try:
        timeout = aiohttp.ClientTimeout(total=15)

        async with aiohttp.ClientSession(
            timeout=timeout
        ) as session:
            async with session.get(
                url,
                params={"q": query}
            ) as response:

                if response.status != 200:
                    return None

                data = await response.json()

        if not isinstance(data, list) or not data:
            return None

        for item in data:
            lyrics = (
                item.get("plainLyrics")
                or item.get("syncedLyrics")
            )

            if lyrics:
                return {
                    "title": clean_text(item.get("trackName")),
                    "artist": clean_text(item.get("artistName")),
                    "album": clean_text(item.get("albumName")),
                    "lyrics": lyrics[:12000],
                    "synced": bool(item.get("syncedLyrics")),
                }

        return None

    except Exception:
        logger.exception("Lyrics olishda xato")
        return None


# ----------------------------------
# AUDD - QO'SHIQNI ANIQLASH
# ----------------------------------

async def identify_song(file_path):
    if not AUDD_API_KEY:
        return {
            "error": "AUDD_API_KEY sozlanmagan."
        }

    if not os.path.isfile(file_path):
        return {"error": "Audio fayl topilmadi."}

    try:
        timeout = aiohttp.ClientTimeout(total=45)

        form = aiohttp.FormData()
        form.add_field("api_token", AUDD_API_KEY)

        with open(file_path, "rb") as audio:
            form.add_field(
                "file",
                audio,
                filename=Path(file_path).name,
                content_type="application/octet-stream"
            )

            async with aiohttp.ClientSession(
                timeout=timeout
            ) as session:
                async with session.post(
                    "https://api.audd.io/",
                    data=form
                ) as response:
                    data = await response.json()

        result = data.get("result")

        if not result:
            return {"error": "Qo'shiq aniqlanmadi."}

        return {
            "title": clean_text(result.get("title")),
            "artist": clean_text(result.get("artist")),
            "album": clean_text(result.get("album")),
            "release_date": clean_text(
                result.get("release_date")
            ),
            "spotify": result.get("song_link"),
        }

    except Exception:
        logger.exception("AudD aniqlash xatosi")
        return {"error": "Audio aniqlashda xatolik yuz berdi."}


# ----------------------------------
# FAYLNI TOZALASH
# ----------------------------------

def cleanup_file(path):
    """Bitta vaqtinchalik faylni o'chiradi."""

    try:
        if path and os.path.isfile(path):
            os.remove(path)
            return True
    except OSError:
        logger.exception("Faylni o'chirishda xato")

    return False


def cleanup_temp(temp_dir):
    """Yuklash uchun yaratilgan papkani o'chiradi."""

    try:
        if temp_dir and os.path.isdir(temp_dir):
            shutil.rmtree(temp_dir, ignore_errors=True)
            return True
    except OSError:
        logger.exception("Vaqtinchalik papkani tozalashda xato")

    return False


# ----------------------------------
# ESKI FAYLLARNI TOZALASH
# ----------------------------------

def cleanup_old_files(max_age_hours=6):
    now = __import__("time").time()
    removed = 0

    try:
        for item in DOWNLOAD_DIR.iterdir():
            try:
                age = now - item.stat().st_mtime

                if age > max_age_hours * 3600:
                    if item.is_dir():
                        shutil.rmtree(item, ignore_errors=True)
                    else:
                        item.unlink(missing_ok=True)

                    removed += 1

            except OSError:
                logger.exception("Eski faylni tozalash xatosi")

    except OSError:
        logger.exception("Downloads papkasini o'qib bo'lmadi")

    return removed
        
