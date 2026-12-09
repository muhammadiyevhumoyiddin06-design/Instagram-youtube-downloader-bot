
import logging

from config import ADMIN_IDS
from keyboards import admin_keyboard
from database import get_stats

logger = logging.getLogger("OromginaBot.Admin")


def is_admin(user_id: int) -> bool:
    """Foydalanuvchi administrator ekanini tekshiradi."""
    try:
        return int(user_id) in ADMIN_IDS
    except (TypeError, ValueError):
        return False


def admin_required(user_id: int) -> bool:
    """Admin huquqini tekshirish uchun yordamchi funksiya."""
    return is_admin(user_id)


def get_admin_menu():
    """Administrator menyusini qaytaradi."""
    return admin_keyboard()


async def get_admin_statistics():
    """Bot statistikasini qaytaradi."""
    try:
        users, history, favorites = await get_stats()

        return {
            "users": users,
            "history": history,
            "favorites": favorites
        }

    except Exception:
        logger.exception("Statistikani olishda xatolik")
        return None


async def format_admin_statistics():
    """Statistikani matn ko‘rinishida tayyorlaydi."""
    stats = await get_admin_statistics()

    if stats is None:
        return "⚠️ Statistikani olishda xatolik yuz berdi."

    return (
        "📊 OROMGINABOT STATISTIKASI\n\n"
        f"👥 Foydalanuvchilar: {stats['users']}\n"
        f"📥 Amallar soni: {stats['history']}\n"
        f"⭐ Sevimli qo‘shiqlar: {stats['favorites']}"
    )
  
