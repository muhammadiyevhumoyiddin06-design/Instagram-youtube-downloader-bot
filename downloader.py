
import logging
import re
import tempfile
from pathlib import Path
from urllib.parse import urlparse

import yt_dlp

logger = logging.getLogger("OromginaBot.Downloader")

# Yuklash cheklovlari
MAX_FILE_SIZE = 49 * 1024 * 1024
MAX_DURATION = 30 * 60
SOCKET_TIMEOUT = 30
RETRIES = 3

SUPPORTED_DOMAINS = {
    "youtube.com",
    "youtu.be",
    "instagram.com",
}


class DownloadError(Exception):
    """Yuklash jarayonidagi xatolar."""
    pass


def valid_url(url: str) -> bool:
    """Faqat ruxsat etilgan Instagram va YouTube havolalarini tekshiradi."""
    if not isinstance(url, str):
        return False

    try:
        parsed = urlparse(url.strip())
        host = (parsed.hostname or "").lower()

        allowed = any(
            host == domain or host.endswith("." + domain)
            for domain in SUPPORTED_DOMAINS
        )

        return (
            parsed.scheme == "https"
            and allowed
            and bool(parsed.path)
        )

    except Exception:
        return False


def clean_title(title: str) -> str:
    """Fayl nomi va caption uchun sarlavhani tozalaydi."""
    title = re.sub(r"[\r\n\t]+", " ", title or "Video")
    title = re.sub(r"\s+", " ", title)
    return title.strip()[:150]


def get_quality_format(quality="best"):
    """Kerakli video sifatiga mos yt-dlp formatini qaytaradi."""
    if quality in (None, "best"):
        return "best[ext=mp4]/best"

    try:
        height = int(quality)
    except (TypeError, ValueError):
        raise DownloadError("Video sifati noto‘g‘ri tanlangan.")

    if height not in (360, 480, 720, 1080):
        raise DownloadError("Faqat 360, 480, 720 yoki 1080p tanlang.")

    return (
        f"best[height<={height}][ext=mp4]/"
        f"best[height<={height}]/best"
    )


def download_video(url: str, folder: str, quality="best"):
    """
    Videoni yuklaydi.

    Natija:
        (file_path: Path, title: str)

    Eski bot.py dagi download_video(url, folder)
    chaqiruviga mos.
    """
    if not valid_url(url):
        raise DownloadError(
            "Instagram yoki YouTube havolasini yuboring."
        )

    folder_path = Path(folder)
    folder_path.mkdir(parents=True, exist_ok=True)

    options = {
        "format": get_quality_format(quality),
        "outtmpl": str(folder_path / "%(id)s.%(ext)s"),
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "socket_timeout": SOCKET_TIMEOUT,
        "retries": RETRIES,
        "fragment_retries": RETRIES,
        "file_access_retries": 2,
        "max_filesize": MAX_FILE_SIZE,
        "restrictfilenames": True,
        "ignoreerrors": False,
        "overwrites": True,
        "continuedl": True,
        "cachedir": False,
        "extractor_retries": RETRIES,
        "match_filter": yt_dlp.utils.match_filter_func(
            f"duration > {MAX_DURATION}"
        ),
    }

    try:
        with yt_dlp.YoutubeDL(options) as ydl:
            info = ydl.extract_info(url.strip(), download=True)

            if not info:
                raise DownloadError(
                    "Video ma’lumotlarini olish imkoni bo‘lmadi."
                )

            if info.get("is_live"):
                raise DownloadError(
                    "Jonli efir videolarini yuklab bo‘lmaydi."
                )

            title = clean_title(info.get("title"))

            # Yuklangan faylni aniqlash
            filename = ydl.prepare_filename(info)
            file_path = Path(filename)

            if not file_path.exists():
                candidates = [
                    p for p in folder_path.iterdir()
                    if p.is_file()
                    and p.suffix.lower() in (
                        ".mp4", ".mkv", ".webm", ".mov"
                    )
                ]

                if not candidates:
                    raise DownloadError(
                        "Yuklangan video fayli topilmadi."
                    )

                file_path = max(
                    candidates,
                    key=lambda p: p.stat().st_mtime
                )

            if not file_path.exists():
                raise DownloadError("Video fayli mavjud emas.")

            file_size = file_path.stat().st_size

            if file_size == 0:
                raise DownloadError("Yuklangan fayl bo‘sh.")

            if file_size > MAX_FILE_SIZE:
                raise DownloadError(
                    "Video hajmi Telegram uchun belgilangan "
                    "49 MB chegaradan katta."
                )

            return file_path, title

    except DownloadError:
        raise

    except yt_dlp.utils.DownloadError as error:
        logger.warning("yt-dlp xatosi: %s", error)
        message = str(error).lower()

        if "private" in message or "login" in message:
            reason = "Video yopiq yoki login talab qiladi."
        elif "unsupported url" in message:
            reason = "Bu havola qo‘llab-quvvatlanmaydi."
        elif "max-filesize" in message or "file is larger" in message:
            reason = "Video hajmi juda katta."
        elif "duration" in message:
            reason = "Video davomiyligi 30 daqiqadan oshmasligi kerak."
        else:
            reason = "Video yuklanmadi. Havolani tekshiring."

        raise DownloadError(reason) from error

    except Exception as error:
        logger.exception("Kutilmagan yuklash xatosi")
        raise DownloadError(
            "Yuklashda kutilmagan xatolik yuz berdi."
        ) from error


def cleanup_folder(folder: str):
    """Vaqtinchalik yuklash papkasini tozalaydi."""
    import shutil

    path = Path(folder)

    if path.exists() and path.is_dir():
        shutil.rmtree(path, ignore_errors=True)


def get_video_info(url: str):
    """Videoni yuklamasdan uning asosiy ma’lumotlarini oladi."""
    if not valid_url(url):
        raise DownloadError("Havola noto‘g‘ri.")

    options = {
        "quiet": True,
        "no_warnings": True,
        "skip_download": True,
        "noplaylist": True,
        "socket_timeout": SOCKET_TIMEOUT,
    }

    try:
        with yt_dlp.YoutubeDL(options) as ydl:
            info = ydl.extract_info(url.strip(), download=False)

        if not info:
            raise DownloadError("Video ma’lumoti topilmadi.")

        return {
            "title": clean_title(info.get("title")),
            "duration": info.get("duration"),
            "thumbnail": info.get("thumbnail"),
            "uploader": info.get("uploader"),
            "url": url,
        }

    except DownloadError:
        raise
    except Exception as error:
        logger.exception("Video ma’lumotini olishda xato")
        raise DownloadError(
            "Video ma’lumotini olish imkoni bo‘lmadi."
        ) from error
                  
