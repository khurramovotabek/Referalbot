"""Utility functions for the referral bot."""

import logging
import random
import string

from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest

from config import CHANNELS
from database import Database

logger = logging.getLogger(__name__)


def generate_referral_code(length: int = 6) -> str:
    """Generate a unique alphanumeric referral code."""
    characters = string.ascii_uppercase + string.digits
    return "".join(random.choices(characters, k=length))


def build_referral_link(bot_username: str, referral_code: str) -> str:
    """Build a Telegram deep link with the referral code."""
    return f"https://t.me/{bot_username}?start={referral_code}"


async def check_channel_subscription(bot: Bot, user_id: int) -> bool:
    """
    Check if the user is subscribed to all required channels.
    Returns True only when subscribed to every channel.
    """
    for channel in CHANNELS:
        try:
            member = await bot.get_chat_member(chat_id=channel, user_id=user_id)
            if member.status in ("left", "kicked"):
                return False
        except TelegramBadRequest as exc:
            logger.error("Failed to check subscription for %s: %s", channel, exc)
            return False
        except Exception as exc:
            logger.exception("Unexpected error checking channel %s: %s", channel, exc)
            return False
    return True


async def award_referrer_points(
    db: Database,
    invited_user_id: int,
    reward_type: str,
) -> None:
    """
    Award points to the referrer for a specific invited user action.
    reward_type: 'start', 'subscription', or 'registration'
    """
    invited_user = await db.get_user_by_telegram_id(invited_user_id)
    if not invited_user or not invited_user.invited_by:
        return

    # Prevent self-referral
    if invited_user.invited_by == invited_user_id:
        return

    reward_field_map = {
        "start": "start_reward",
        "subscription": "subscription_reward",
        "registration": "registration_reward",
    }

    field = reward_field_map.get(reward_type)
    if not field:
        return

    # Skip if reward was already given for this action
    if getattr(invited_user, field):
        return

    referrer = await db.get_user_by_telegram_id(invited_user.invited_by)
    if not referrer:
        return

    await db.add_points(referrer.telegram_id, 1)
    await db.mark_reward_given(invited_user_id, reward_type)
    logger.info(
        "Awarded +1 point to referrer %s for %s action of user %s",
        referrer.telegram_id,
        reward_type,
        invited_user_id,
    )


def format_rank_position(position: int) -> str:
    """Format rank position with medal emojis for top 3."""
    medals = {1: "🥇", 2: "🥈", 3: "🥉"}
    if position in medals:
        return f"{medals[position]} {position}."
    return f"{position}."


def escape_html(text: str) -> str:
    """Escape HTML special characters for Telegram messages."""
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )
