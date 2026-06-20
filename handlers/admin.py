"""Admin panel handlers."""

import logging

from aiogram import Bot, F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

from config import ADMINS
from database import Database
from keyboards import get_admin_keyboard, get_main_menu_keyboard
from states import AdminStates

logger = logging.getLogger(__name__)
router = Router(name="admin")


def is_admin(user_id: int) -> bool:
    """Check if user is an admin."""
    return user_id in ADMINS


@router.message(Command("admin"))
async def cmd_admin(message: Message) -> None:
    """Show admin panel for authorized admins."""
    if not is_admin(message.from_user.id):
        await message.answer("⛔ Sizda admin huquqi yo'q.")
        return

    await message.answer(
        "🔐 <b>Admin panel</b>\n\nKerakli bo'limni tanlang:",
        reply_markup=get_admin_keyboard(),
        parse_mode="HTML",
    )


@router.message(F.text == "📊 Statistika")
async def admin_statistics(message: Message, db: Database) -> None:
    """Show bot statistics for admin."""
    if not is_admin(message.from_user.id):
        return

    stats = await db.get_statistics()
    top_users = await db.get_top_users(limit=5)

    lines = [
        "📊 <b>Statistika</b>\n",
        f"<b>Jami foydalanuvchilar:</b> {stats['total_users']}",
        f"<b>Ro'yxatdan o'tganlar:</b> {stats['registered_users']}",
        f"<b>Jami ballar:</b> {stats['total_points']}",
        "\n<b>🏆 Reyting (Top 5):</b>",
    ]

    for index, user in enumerate(top_users, start=1):
        name = user.full_name or user.username or f"User{user.telegram_id}"
        if index <= 3:
            medals = {1: "🥇", 2: "🥈", 3: "🥉"}
            lines.append(f"{medals[index]} {name} - {user.points} ball")
        else:
            lines.append(f"{index}. {name} - {user.points} ball")

    await message.answer("\n".join(lines), parse_mode="HTML")


@router.message(F.text == "🏆 Reyting")
async def admin_ranking(message: Message, db: Database) -> None:
    """Show full user ranking for admin."""
    if not is_admin(message.from_user.id):
        return

    users = await db.get_all_users_sorted()

    if not users:
        await message.answer("Foydalanuvchilar yo'q.")
        return

    lines = ["🏆 <b>Reyting</b>\n"]
    for index, user in enumerate(users, start=1):
        name = user.full_name or user.username or f"User{user.telegram_id}"
        if index <= 3:
            medals = {1: "🥇", 2: "🥈", 3: "🥉"}
            lines.append(f"{medals[index]} {name} - {user.points} ball")
        else:
            lines.append(f"{index}. {name} - {user.points} ball")

    # Split long messages (Telegram limit is 4096 chars)
    text = "\n".join(lines)
    if len(text) > 4000:
        chunks = []
        current = ["🏆 <b>Reyting</b>\n"]
        for index, user in enumerate(users, start=1):
            name = user.full_name or user.username or f"User{user.telegram_id}"
            line = f"{index}. {name} - {user.points} ball"
            if len("\n".join(current) + line) > 4000:
                chunks.append("\n".join(current))
                current = [line]
            else:
                current.append(line)
        if current:
            chunks.append("\n".join(current))
        for chunk in chunks:
            await message.answer(chunk, parse_mode="HTML")
    else:
        await message.answer(text, parse_mode="HTML")


@router.message(F.text == "👥 Foydalanuvchilar")
async def admin_users(message: Message, db: Database) -> None:
    """Show all users for admin."""
    if not is_admin(message.from_user.id):
        return

    users = await db.get_all_users_sorted()

    if not users:
        await message.answer("Foydalanuvchilar yo'q.")
        return

    lines = ["👥 <b>Foydalanuvchilar</b>\n"]
    for user in users:
        username = f"@{user.username}" if user.username else "—"
        phone = user.phone_number or "—"
        lines.append(
            f"<b>{user.full_name or '—'}</b>\n"
            f"ID: {user.telegram_id} | {username}\n"
            f"Tel: {phone} | Ball: {user.points}\n"
        )

    text = "\n".join(lines)
    if len(text) > 4000:
        # Send in chunks
        chunk = ["👥 <b>Foydalanuvchilar</b>\n"]
        for user in users:
            username = f"@{user.username}" if user.username else "—"
            phone = user.phone_number or "—"
            entry = (
                f"<b>{user.full_name or '—'}</b>\n"
                f"ID: {user.telegram_id} | {username}\n"
                f"Tel: {phone} | Ball: {user.points}\n"
            )
            if len("\n".join(chunk) + entry) > 4000:
                await message.answer("\n".join(chunk), parse_mode="HTML")
                chunk = [entry]
            else:
                chunk.append(entry)
        if chunk:
            await message.answer("\n".join(chunk), parse_mode="HTML")
    else:
        await message.answer(text, parse_mode="HTML")


@router.message(F.text == "📨 Xabar yuborish")
async def admin_broadcast_start(message: Message, state: FSMContext) -> None:
    """Start broadcast flow."""
    if not is_admin(message.from_user.id):
        return

    await state.set_state(AdminStates.waiting_for_broadcast_message)
    await message.answer(
        "📨 Barcha foydalanuvchilarga yuboriladigan xabarni yozing.\n"
        "Bekor qilish uchun /cancel yuboring."
    )


@router.message(AdminStates.waiting_for_broadcast_message, Command("cancel"))
async def admin_broadcast_cancel(message: Message, state: FSMContext) -> None:
    """Cancel broadcast."""
    await state.clear()
    await message.answer("Bekor qilindi.", reply_markup=get_admin_keyboard())


@router.message(AdminStates.waiting_for_broadcast_message)
async def admin_broadcast_send(
    message: Message,
    state: FSMContext,
    bot: Bot,
    db: Database,
) -> None:
    """Send broadcast message to all users."""
    if not is_admin(message.from_user.id):
        return

    user_ids = await db.get_all_telegram_ids()
    delivered = 0
    failed = 0

    await message.answer(f"📤 Xabar yuborilmoqda... ({len(user_ids)} foydalanuvchi)")

    for user_id in user_ids:
        try:
            await bot.copy_message(
                chat_id=user_id,
                from_chat_id=message.chat.id,
                message_id=message.message_id,
            )
            delivered += 1
        except Exception as exc:
            failed += 1
            logger.warning("Failed to send broadcast to %s: %s", user_id, exc)

    await state.clear()
    await message.answer(
        f"✅ Xabar yuborildi!\n\n"
        f"<b>Yetkazildi:</b> {delivered}\n"
        f"<b>Xato:</b> {failed}",
        reply_markup=get_admin_keyboard(),
        parse_mode="HTML",
    )
    logger.info("Broadcast completed: delivered=%s, failed=%s", delivered, failed)


@router.message(F.text == "🔙 Asosiy menyu")
async def admin_back_to_menu(message: Message, state: FSMContext) -> None:
    """Return to main menu from admin panel."""
    if not is_admin(message.from_user.id):
        return

    await state.clear()
    await message.answer(
        "Asosiy menyu:",
        reply_markup=get_main_menu_keyboard(),
    )
