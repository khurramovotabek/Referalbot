"""Start command and subscription handlers."""

import logging

from aiogram import Bot, F, Router
from aiogram.filters import CommandStart, CommandObject
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from database import Database
from keyboards import get_main_menu_keyboard, get_subscription_keyboard
from states import RegistrationStates
from utils import award_referrer_points, check_channel_subscription

logger = logging.getLogger(__name__)
router = Router(name="start")


async def show_subscription_message(message: Message, full_name: str) -> None:
    """Display welcome message with channel subscription buttons."""
    text = (
        f"Xush kelibsiz, {full_name} 👋\n\n"
        "Davom etish uchun quyidagi kanallarga obuna bo'ling."
    )
    await message.answer(text, reply_markup=get_subscription_keyboard())


@router.message(CommandStart())
async def cmd_start(
    message: Message,
    command: CommandObject,
    bot: Bot,
    db: Database,
    state: FSMContext,
) -> None:
    """Handle /start command with optional referral code."""
    await state.clear()

    user_id = message.from_user.id
    username = message.from_user.username
    full_name = message.from_user.full_name or "Foydalanuvchi"
    referral_code = command.args

    user = await db.get_user_by_telegram_id(user_id)
    is_new_user = user is None

    if is_new_user:
        invited_by = None

        if referral_code:
            referrer = await db.get_user_by_referral_code(referral_code)
            if referrer and referrer.telegram_id != user_id:
                invited_by = referrer.telegram_id
            elif referrer and referrer.telegram_id == user_id:
                logger.warning("Self-referral attempt by user %s", user_id)

        user = await db.create_user(
            telegram_id=user_id,
            username=username,
            full_name=full_name,
            invited_by=invited_by,
        )

        # Award start reward to referrer for new user
        if invited_by:
            await award_referrer_points(db, user_id, "start")

    else:
        # Update username and full_name if changed
        await db.update_user(
            user_id,
            username=username,
            full_name=full_name,
        )

        # Process referral code for existing user without inviter
        if referral_code and user.invited_by is None:
            referrer = await db.get_user_by_referral_code(referral_code)
            if referrer and referrer.telegram_id != user_id:
                await db.set_invited_by(user_id, referrer.telegram_id)
                await award_referrer_points(db, user_id, "start")

    # Refresh user data
    user = await db.get_user_by_telegram_id(user_id)

    if user.is_registered:
        await message.answer(
            f"Xush kelibsiz, {full_name} 👋\n\nAsosiy menyudan foydalaning.",
            reply_markup=get_main_menu_keyboard(),
        )
        return

    await show_subscription_message(message, full_name)


@router.callback_query(F.data == "check_subscription")
async def check_subscription_callback(
    callback: CallbackQuery,
    bot: Bot,
    db: Database,
    state: FSMContext,
) -> None:
    """Check if user subscribed to all channels."""
    user_id = callback.from_user.id
    is_subscribed = await check_channel_subscription(bot, user_id)

    if not is_subscribed:
        await callback.answer("❌ Iltimos barcha kanallarga obuna bo'ling.", show_alert=True)
        return

    await callback.answer("✅ Obuna tasdiqlandi!")

    user = await db.get_user_by_telegram_id(user_id)
    if not user:
        await callback.message.answer("Xatolik yuz berdi. /start buyrug'ini yuboring.")
        return

    if not user.is_subscribed:
        await db.update_user(user_id, is_subscribed=1)
        await award_referrer_points(db, user_id, "subscription")

    if user.is_registered:
        await callback.message.answer(
            "Siz allaqachon ro'yxatdan o'tgansiz.",
            reply_markup=get_main_menu_keyboard(),
        )
        return

    # Start registration FSM
    await state.set_state(RegistrationStates.waiting_for_name)
    await callback.message.answer("Ism va familyangizni kiriting:")
