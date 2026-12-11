
import logging
import re
from pathlib import Path
from urllib.parse import urlparse

import yt_dlp


logger = logging.getLogger("OromginaBot.Downloader")


# Yuklash cheklovlari
MAX_FILE_SIZE = 49 * 1024 * 1024
MAX_DURATION = 30 * 60
SOCKET_TIMEOUT = 30
RETRIES = 3


# Ruxsat berilgan saytlar
SUPPORTED_DOMAINS = {
    "youtube.com",
    "www.youtube.com",
    "m.youtube.com",
    "youtu.be",
    "www.youtu.be",
    "instagram.com",
    "www.instagram.com",
}


class DownloadError(Exception):
    """Video yuklash jarayonidagi xatolar."""
    pass


def validate_url(url: str) -> str:
    """Havolani tekshiradi va xavfsiz URL qaytaradi."""

    if not isinstance(url, str):
        raise DownloadError("Havola noto‘g‘ri.")

    url = url.strip()

    if not url or len(url) > 2048:
        raise DownloadError("Havola uzunligi noto‘g‘ri.")

    if not re.match(r"^https?://", url, re.IGNORECASE):
        url = "https://" + url

    parsed = urlparse(url)

    if parsed.scheme not in ("http", "https"):
        raise DownloadError("Havola turi qo‘llab-quvvatlanmaydi.")

    hostname = (parsed.hostname or "").lower()

    if hostname not in SUPPORTED_DOMAINS:
        raise DownloadError(
            "Faqat YouTube va Instagram havolalari qabul qilinadi."
        )

    if parsed.username or parsed.password:
        raise DownloadError("Havola noto‘g‘ri.")

    return url


def get_format(quality: str) -> str:
    """Tanlangan video sifatiga mos formatni qaytaradi."""

    formats = {
        "best": "best[ext=mp4]/best",
        "360": "best[height<=360][ext=mp4]/best[height<=360]/best",
        "480": "best[height<=480][ext=mp4]/best[height<=480]/best",
        "720": "best[height<=720][ext=mp4]/best[height<=720]/best",
        "1080": "best[height<=1080][ext=mp4]/best[height<=1080]/best",
    }

    return formats.get(str(quality), formats["best"])
    
def _check_download(info: dict) -> None:
    """Video davomiyligi va hajmini tekshiradi."""

    duration = info.get("duration")

    if duration and duration > MAX_DURATION:
        raise DownloadError(
            "Video 30 daqiqadan uzun. Qisqaroq video yuboring."
        )

    filesize = (
        info.get("filesize")
        or info.get("filesize_approx")
    )

    if filesize and filesize > MAX_FILE_SIZE:
        raise DownloadError(
            "Video hajmi Telegram limitidan katta."
        )


def _find_downloaded_file(folder: Path, info: dict) -> Path:
    """Yuklangan faylning haqiqiy manzilini aniqlaydi."""

    possible_paths = []

    filepath = info.get("filepath")
    if filepath:
        possible_paths.append(Path(filepath))

    for item in info.get("requested_downloads", []):
        filepath = item.get("filepath")
        if filepath:
            possible_paths.append(Path(filepath))

    for path in possible_paths:
        if path.is_file() and path.suffix.lower() not in (
            ".part", ".ytdl", ".temp"
        ):
            return path

    files = [
        path for path in folder.iterdir()
        if path.is_file()
        and path.suffix.lower() not in (
            ".part", ".ytdl", ".temp"
        )
    ]

    if not files:
        raise DownloadError("Yuklangan video fayli topilmadi.")

    return max(files, key=lambda path: path.stat().st_size)


def _download_options(folder: Path, quality: str) -> dict:
    """yt-dlp uchun yuklash sozlamalari."""

    return {
        "format": get_format(quality),
        "outtmpl": str(folder / "%(title).100s_%(id)s.%(ext)s"),
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "ignoreerrors": False,
        "retries": RETRIES,
        "fragment_retries": RETRIES,
        "socket_timeout": SOCKET_TIMEOUT,
        "max_filesize": MAX_FILE_SIZE,
        "merge_output_format": "mp4",
        "restrictfilenames": True,
        "overwrites": True,
        }
        
def download_video(
    url: str,
    folder,
    quality: str = "best"
):
    """
    YouTube yoki Instagram videosini yuklaydi.

    Qaytaradi:
        (file_path, title)
    """

    url = validate_url(url)

    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)

    options = _download_options(folder, quality)

    try:
        with yt_dlp.YoutubeDL(options) as ydl:
            info = ydl.extract_info(
                url,
                download=True
            )

            if not info:
                raise DownloadError(
                    "Video haqida ma’lumot olinmadi."
                )

            if "entries" in info:
                info = next(
                    (item for item in info["entries"] if item),
                    None
                )

            if not info:
                raise DownloadError(
                    "Video topilmadi."
                )

            _check_download(info)

            file_path = _find_downloaded_file(
                folder,
                info
            )

            actual_size = file_path.stat().st_size

            if actual_size > MAX_FILE_SIZE:
                file_path.unlink(missing_ok=True)
                raise DownloadError(
                    "Video hajmi 49 MB dan oshib ketdi."
                )

            title = info.get("title") or "Video"

            return file_path, title

    except DownloadError:
        raise

    except Exception as error:
        logger.exception("Video yuklashda xatolik: %s", error)

        message = str(error).lower()

        if "private" in message or "login" in message:
            raise DownloadError(
                "Bu video yopiq yoki tizimga kirishni talab qiladi."
            ) from error

        if "unsupported url" in message:
            raise DownloadError(
                "Bu havola qo‘llab-quvvatlanmaydi."
            ) from error

        if "timed out" in message:
            raise DownloadError(
                "Yuklash vaqti tugadi. Qayta urinib ko‘ring."
            ) from error

        raise DownloadError(
            "Videoni yuklab bo‘lmadi. Boshqa havolani sinab ko‘ring."
        ) from error
