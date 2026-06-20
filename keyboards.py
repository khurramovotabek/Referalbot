"""Keyboard layouts for the referral bot."""

from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
)

from config import CHANNELS


def get_subscription_keyboard() -> InlineKeyboardMarkup:
    """Inline keyboard with channel links and subscription check button."""
    buttons = []

    for index, channel in enumerate(CHANNELS, start=1):
        # Build channel URL from username (e.g. @channel1 -> https://t.me/channel1)
        channel_username = channel.lstrip("@")
        buttons.append(
            [
                InlineKeyboardButton(
                    text=f"Kanal {index}",
                    url=f"https://t.me/{channel_username}",
                )
            ]
        )

    buttons.append(
        [InlineKeyboardButton(text="✅ Obuna bo'ldim", callback_data="check_subscription")]
    )

    return InlineKeyboardMarkup(inline_keyboard=buttons)


def get_phone_keyboard() -> ReplyKeyboardMarkup:
    """Reply keyboard with contact request button."""
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="📱 Telefon raqamni yuborish", request_contact=True)]
        ],
        resize_keyboard=True,
        one_time_keyboard=True,
    )


def get_main_menu_keyboard() -> ReplyKeyboardMarkup:
    """Main menu reply keyboard."""
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="👤 Hisobim"), KeyboardButton(text="🔗 Referal havolam")],
            [KeyboardButton(text="🏆 Top 10"), KeyboardButton(text="📊 Ballarim")],
            [KeyboardButton(text="ℹ️ Yordam")],
        ],
        resize_keyboard=True,
    )


def get_admin_keyboard() -> ReplyKeyboardMarkup:
    """Admin panel reply keyboard."""
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="📊 Statistika"), KeyboardButton(text="🏆 Reyting")],
            [KeyboardButton(text="👥 Foydalanuvchilar"), KeyboardButton(text="📨 Xabar yuborish")],
            [KeyboardButton(text="🔙 Asosiy menyu")],
        ],
        resize_keyboard=True,
    )
