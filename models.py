"""Data models for the referral bot."""

from dataclasses import dataclass
from datetime import datetime
from typing import Optional


@dataclass
class User:
    """Represents a bot user stored in the database."""

    id: int
    telegram_id: int
    username: Optional[str]
    full_name: Optional[str]
    phone_number: Optional[str]
    referral_code: Optional[str]
    invited_by: Optional[int]
    points: int
    is_registered: bool
    is_subscribed: bool
    start_reward: bool
    subscription_reward: bool
    registration_reward: bool
    created_at: datetime

    @classmethod
    def from_row(cls, row) -> "User":
        """Create a User instance from a database row."""
        return cls(
            id=row["id"],
            telegram_id=row["telegram_id"],
            username=row["username"],
            full_name=row["full_name"],
            phone_number=row["phone_number"],
            referral_code=row["referral_code"],
            invited_by=row["invited_by"],
            points=row["points"],
            is_registered=bool(row["is_registered"]),
            is_subscribed=bool(row["is_subscribed"]),
            start_reward=bool(row["start_reward"]),
            subscription_reward=bool(row["subscription_reward"]),
            registration_reward=bool(row["registration_reward"]),
            created_at=datetime.fromisoformat(row["created_at"]),
        )
