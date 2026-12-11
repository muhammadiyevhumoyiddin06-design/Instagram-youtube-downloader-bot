import asyncio

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import Message

from config import ADMIN_IDS
from database import count_users, get_user_ids

router = Router()
router.message.filter(F.from_user.id.in_(ADMIN_IDS))


@router.message(Command("stat"))
async def stats(message: Message):
    await message.answer(f"👥 Foydalanuvchilar: {count_users()}")


@router.message(Command("send"))
async def broadcast(message: Message):
    if not message.reply_to_message:
        await message.answer("Xabarga javob (reply) qilib /send yozing.")
        return
    sent = 0
    for user_id in get_user_ids():
        try:
            await message.reply_to_message.copy_to(user_id)
            sent += 1
        except Exception:
            pass  # botni bloklagan foydalanuvchi
        await asyncio.sleep(0.05)
    await message.answer(f"✅ {sent} ta foydalanuvchiga yuborildi.")
