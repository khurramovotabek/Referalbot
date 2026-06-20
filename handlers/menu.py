"""Main menu and registration handlers."""

import logging

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

from config import BOT_USERNAME
from database import Database
from keyboards import get_main_menu_keyboard, get_phone_keyboard
from states import RegistrationStates
from utils import (
    award_referrer_points,
    build_referral_link,
    format_rank_position,
    generate_referral_code,
)

logger = logging.getLogger(__name__)
router = Router(name="menu")


@router.message(RegistrationStates.waiting_for_name)
async def process_name(message: Message, state: FSMContext) -> None:
    """Save user's full name and ask for phone number."""
    full_name = message.text.strip() if message.text else ""

    if len(full_name) < 2:
        await message.answer("Iltimos, to'liq ism va familyangizni kiriting:")
        return

    await state.update_data(full_name=full_name)
    await state.set_state(RegistrationStates.waiting_for_phone)
    await message.answer(
        "Telefon raqamingizni yuboring:",
        reply_markup=get_phone_keyboard(),
    )


@router.message(RegistrationStates.waiting_for_phone, F.contact)
async def process_phone(
    message: Message,
    state: FSMContext,
    db: Database,
) -> None:
    """Save phone number and complete registration."""
    contact = message.contact

    # Ensure user sends their own contact
    if contact.user_id != message.from_user.id:
        await message.answer(
            "Iltimos, o'zingizning telefon raqamingizni yuboring:",
            reply_markup=get_phone_keyboard(),
        )
        return

    data = await state.get_data()
    full_name = data.get("full_name", message.from_user.full_name)
    phone_number = contact.phone_number
    user_id = message.from_user.id

    # Generate unique referral code
    referral_code = generate_referral_code()
    while await db.referral_code_exists(referral_code):
        referral_code = generate_referral_code()

    await db.update_user(
        user_id,
        full_name=full_name,
        phone_number=phone_number,
        referral_code=referral_code,
        is_registered=1,
    )

    await db.set_referral_code(user_id, referral_code)
    await award_referrer_points(db, user_id, "registration")

    referral_link = build_referral_link(BOT_USERNAME, referral_code)

    await state.clear()
    await message.answer(
        f"✅ Ro'yxatdan o'tish muvaffaqiyatli yakunlandi!\n\n"
        f"Sizning referal havolangiz:\n{referral_link}",
        reply_markup=get_main_menu_keyboard(),
    )
    logger.info("User %s completed registration with code %s", user_id, referral_code)


@router.message(RegistrationStates.waiting_for_phone)
async def process_phone_invalid(message: Message) -> None:
    """Handle invalid phone input during registration."""
    await message.answer(
        "Iltimos, quyidagi tugma orqali telefon raqamingizni yuboring:",
        reply_markup=get_phone_keyboard(),
    )


@router.message(F.text == "👤 Hisobim")
async def show_account(message: Message, db: Database) -> None:
    """Show user account information."""
    user = await db.get_user_by_telegram_id(message.from_user.id)

    if not user or not user.is_registered:
        await message.answer("Avval ro'yxatdan o'ting. /start buyrug'ini yuboring.")
        return

    invited_count = await db.count_invited_users(user.telegram_id)

    text = (
        f"👤 <b>Hisobim</b>\n\n"
        f"<b>Ism:</b> {user.full_name}\n"
        f"<b>Telefon:</b> {user.phone_number}\n"
        f"<b>Telegram ID:</b> {user.telegram_id}\n"
        f"<b>Ball:</b> {user.points}\n"
        f"<b>Taklif qilganlar soni:</b> {invited_count}"
    )
    await message.answer(text, parse_mode="HTML")


@router.message(F.text == "🔗 Referal havolam")
async def show_referral_link(message: Message, db: Database) -> None:
    """Show user's personal referral link."""
    user = await db.get_user_by_telegram_id(message.from_user.id)

    if not user or not user.is_registered:
        await message.answer("Avval ro'yxatdan o'ting. /start buyrug'ini yuboring.")
        return

    referral_link = build_referral_link(BOT_USERNAME, user.referral_code)
    await message.answer(
        f"🔗 <b>Referal havolangiz:</b>\n\n{referral_link}\n\n"
        "Do'stlaringizni taklif qiling va ball to'plang!",
        parse_mode="HTML",
    )


@router.message(F.text == "📊 Ballarim")
async def show_points(message: Message, db: Database) -> None:
    """Show user's points and ranking."""
    user = await db.get_user_by_telegram_id(message.from_user.id)

    if not user or not user.is_registered:
        await message.answer("Avval ro'yxatdan o'ting. /start buyrug'ini yuboring.")
        return

    invited_count = await db.count_invited_users(user.telegram_id)
    rank = await db.get_user_rank(user.telegram_id)

    text = (
        f"📊 <b>Ballarim</b>\n\n"
        f"<b>Jami ballar:</b> {user.points}\n"
        f"<b>Taklif qilganlar soni:</b> {invited_count}\n"
        f"<b>Reytingdagi o'rni:</b> {rank}"
    )
    await message.answer(text, parse_mode="HTML")


@router.message(F.text == "🏆 Top 10")
async def show_top_10(message: Message, db: Database) -> None:
    """Show top 10 users by points."""
    top_users = await db.get_top_users(limit=10)

    if not top_users:
        await message.answer("Hali foydalanuvchilar yo'q.")
        return

    lines = ["🏆 <b>Top 10</b>\n"]
    for index, user in enumerate(top_users, start=1):
        name = user.full_name or user.username or f"User{user.telegram_id}"
        prefix = format_rank_position(index)
        if index <= 3:
            medals = {1: "🥇", 2: "🥈", 3: "🥉"}
            lines.append(f"{medals[index]} {name} - {user.points} ball")
        else:
            lines.append(f"{index}. {name} - {user.points} ball")

    await message.answer("\n".join(lines), parse_mode="HTML")


@router.message(F.text == "ℹ️ Yordam")
async def show_help(message: Message) -> None:
    """Show help information."""
    text = (
        "ℹ️ <b>Yordam</b>\n\n"
        "Bu bot orqali do'stlaringizni taklif qilib ball to'plashingiz mumkin.\n\n"
        "<b>Qanday ishlaydi?</b>\n"
        "1. Kanallarga obuna bo'ling\n"
        "2. Ro'yxatdan o'ting\n"
        "3. Referal havolangizni ulashing\n"
        "4. Har bir taklif qilingan do'stingiz uchun 3 tagacha ball oling:\n"
        "   • Botni ishga tushirganda — 1 ball\n"
        "   • Kanallarga obuna bo'lganda — 1 ball\n"
        "   • Ro'yxatdan o'tganda — 1 ball\n\n"
        "Savollar bo'lsa, admin bilan bog'laning."
    )
    await message.answer(text, parse_mode="HTML")
