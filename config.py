
import os
from pathlib import Path


# Loyiha papkasi
BASE_DIR = Path(__file__).resolve().parent


# .env faylini standart kutubxona yordamida o‘qish
ENV_FILE = BASE_DIR / ".env"

if ENV_FILE.exists():
    for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
        line = line.strip()

        if not line or line.startswith("#") or "=" not in line:
            continue

        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")

        if key and key not in os.environ:
            os.environ[key] = value


# Bot tokeni
BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()

# Bot username
BOT_USERNAME = os.getenv("BOT_USERNAME", "").strip().lstrip("@")

# Majburiy obuna kanali
CHANNEL = os.getenv("CHANNEL", "").strip() or None

# Admin ID raqamlari
_admin_raw = os.getenv("ADMIN_IDS", "").strip()

ADMIN_IDS = set()

for item in _admin_raw.split(","):
    item = item.strip()
    if item.isdigit():
        ADMIN_IDS.add(int(item))


# Yuklangan fayllar papkasi
DOWNLOAD_DIR = os.getenv(
    "DOWNLOAD_DIR",
    str(BASE_DIR / "downloads")
).strip()

os.makedirs(DOWNLOAD_DIR, exist_ok=True)


# Token tekshiruvi
if not BOT_TOKEN:
    raise ValueError(
        "BOT_TOKEN topilmadi. .env fayliga BOT_TOKEN kiriting."
)
    
