import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(override=False)

# Telegram sozlamalari
BOT_TOKEN = (
    os.getenv("BOT_TOKEN")
    or os.getenv("TELEGRAM_BOT_TOKEN")
    or os.getenv("TELEGRAM_TOKEN")
    or os.getenv("TOKEN")
    or ""
)

BOT_USERNAME = os.getenv("BOT_USERNAME", "OromginaBot")

# Admin sozlamalari
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))

ADMIN_IDS = {
    int(x.strip())
    for x in os.getenv("ADMIN_IDS", "").split(",")
    if x.strip().isdigit()
}

if ADMIN_ID:
    ADMIN_IDS.add(ADMIN_ID)

# Kanalga majburiy obuna
CHANNEL = os.getenv("CHANNEL", "")

# Yuklangan fayllar papkasi
DOWNLOAD_DIR = os.getenv("DOWNLOAD_DIR", "downloads")
Path(DOWNLOAD_DIR).mkdir(parents=True, exist_ok=True)

# Musiqani aniqlash API kaliti
AUDD_API_KEY = os.getenv("AUDD_API_KEY", "")

# Yuklash chegaralari
MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "49"))

if not BOT_TOKEN:
    raise ValueError(
        "BOT_TOKEN topilmadi! FadeHost Environment Variables ni tekshiring."
)
