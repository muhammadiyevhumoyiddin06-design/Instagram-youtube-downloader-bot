import os
import re
import uuid
import shutil
import asyncio
from pathlib import Path
from urllib.parse import urlparse

import yt_dlp
from aiogram import Bot, Dispatcher, F, Router
from aiogram.filters import CommandStart
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)
from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import FSInputFile


BOT_TOKEN = os.getenv("BOT_TOKEN")
if not BOT_TOKEN:
    raise RuntimeError("BOT_TOKEN environment variable mavjud emas.")

COOKIES_FILE = os.getenv("YT_DLP_COOKIES")

bot = Bot(BOT_TOKEN)
dp = Dispatcher()
router = Router()
pending_urls: dict[str, str] = {}

URL_RE = re.compile(r"https?://[^\s]+")
MAX_TELEGRAM_SIZE = 50 * 1024 * 1024


def is_supported_url(url: str) -> bool:
    host = urlparse(url).netloc.lower()
    return any(
        name in host
        for name in ("youtube.com", "youtu.be", "instagram.com")
    )


def download_menu(token: str) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(
            text="1080p",
            callback_data=f"dl:{token}:1080",
        ),
        InlineKeyboardButton(
            text="720p",
            callback_data=f"dl:{token}:720",
        ),
    )
    builder.row(
        InlineKeyboardButton(
            text="MP3",
            callback_data=f"dl:{token}:audio",
        )
    )
    return builder.as_markup()


def download_media(url: str, quality: str, work_dir: Path) -> tuple[Path, str]:
    ydl_options = {
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "outtmpl": str(work_dir / "%(title)s [%(id)s].%(ext)s"),
        "restrictfilenames": False,
    }

    if COOKIES_FILE and Path(COOKIES_FILE).is_file():
        ydl_options["cookiefile"] = COOKIES_FILE

    if quality == "audio":
        ydl_options.update({
            "format": "bestaudio/best",
            "postprocessors": [{
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": "192",
            }],
        })
    else:
        height = int(quality)
        ydl_options.update({
            "format": (
                f"bv*[height<={height}][ext=mp4]+ba[ext=m4a]/"
                f"b[height<=1080][ext=mp4]/b"
            ),
            "merge_output_format": "mp4",
        })

    with yt_dlp.YoutubeDL(ydl_options) as ydl:
        info = ydl.extract_info(url, download=True)
        title = info.get("title", "Video")

    files = [
        path for path in work_dir.iterdir()
        if path.is_file()
    ]

    if not files:
        raise RuntimeError("Yuklab olingan fayl topilmadi.")

    media_file = max(files, key=lambda path: path.stat().st_size)
    return media_file, title


@router.message(CommandStart())
async def start(message: Message):
    await message.answer(
        "Instagram yoki YouTube havolasini yuboring.\n\n"
        "Keyin 1080p, 720p yoki MP3 formatini tanlaysiz."
    )


@router.message(F.text)
async def receive_url(message: Message):
    match = URL_RE.search(message.text or "")
    if not match:
        await message.answer("Iltimos, to‘liq YouTube yoki Instagram havolasini yuboring.")
        return

    url = match.group(0)
    if not is_supported_url(url):
        await message.answer("Faqat YouTube va Instagram havolalari qabul qilinadi.")
        return

    token = uuid.uuid4().hex[:8]
    pending_urls[token] = url

    await message.answer(
        "Sifat yoki formatni tanlang:",
        reply_markup=download_menu(token),
    )


@router.callback_query(F.data.startswith("dl:"))
async def process_download(callback: CallbackQuery):
    parts = (callback.data or "").split(":")
    if len(parts) != 3:
        await callback.answer("Noto‘g‘ri amal.")
        return

    _, token, quality = parts
    url = pending_urls.pop(token, None)

    if not url:
        await callback.answer("Havola muddati tugagan. Havolani qayta yuboring.")
        return

    await callback.answer("Yuklanmoqda...")
    status = await callback.message.answer("Videoni tayyorlamoqdaman, kuting...")

    work_dir = Path("downloads") / uuid.uuid4().hex
    work_dir.mkdir(parents=True, exist_ok=True)

    try:
        media_file, title = await asyncio.to_thread(
            download_media,
            url,
            quality,
            work_dir,
        )

        size = media_file.stat().st_size
        if size > MAX_TELEGRAM_SIZE:
            await status.edit_text(
                "Fayl 50 MB dan katta. Qulayroq 720p yoki MP3 tanlang."
            )
            return

        await status.edit_text("Telegramga yuklamoqdaman...")

        if quality == "audio":
            await callback.message.answer_audio(
                audio=FSInputFile(media_file),
                title=title,
            )
        else:
            await callback.message.answer_video(
                video=FSInputFile(media_file),
                caption=title,
            )

        await status.delete()

    except TelegramBadRequest as exc:
        await status.edit_text(f"Telegram yuklashi xatosi: {exc}")
    except Exception as exc:
        await status.edit_text(f"Yuklab bo‘lmadi: {exc}")
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)


dp.include_router(router)


async def main():
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
