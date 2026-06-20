"""SQLite database layer for the referral bot."""

import logging
from datetime import datetime, timezone
from typing import Optional

import aiosqlite

from config import DATABASE_PATH
from models import User

logger = logging.getLogger(__name__)


class Database:
    """Async SQLite database manager."""

    def __init__(self, db_path: str = DATABASE_PATH) -> None:
        self.db_path = db_path
        self._connection: Optional[aiosqlite.Connection] = None

    async def connect(self) -> None:
        """Open database connection and create tables if needed."""
        self._connection = await aiosqlite.connect(self.db_path)
        self._connection.row_factory = aiosqlite.Row
        await self._create_tables()
        logger.info("Database connected: %s", self.db_path)

    async def close(self) -> None:
        """Close database connection."""
        if self._connection:
            await self._connection.close()
            self._connection = None
            logger.info("Database connection closed")

    async def _create_tables(self) -> None:
        """Create users table if it does not exist."""
        await self._connection.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                telegram_id INTEGER UNIQUE NOT NULL,
                username TEXT,
                full_name TEXT,
                phone_number TEXT,
                referral_code TEXT UNIQUE,
                invited_by INTEGER,
                points INTEGER DEFAULT 0,
                is_registered INTEGER DEFAULT 0,
                is_subscribed INTEGER DEFAULT 0,
                start_reward INTEGER DEFAULT 0,
                subscription_reward INTEGER DEFAULT 0,
                registration_reward INTEGER DEFAULT 0,
                created_at TEXT NOT NULL
            )
            """
        )
        await self._connection.commit()

    async def get_user_by_telegram_id(self, telegram_id: int) -> Optional[User]:
        """Fetch user by Telegram ID."""
        cursor = await self._connection.execute(
            "SELECT * FROM users WHERE telegram_id = ?",
            (telegram_id,),
        )
        row = await cursor.fetchone()
        return User.from_row(row) if row else None

    async def get_user_by_referral_code(self, referral_code: str) -> Optional[User]:
        """Fetch user by referral code."""
        cursor = await self._connection.execute(
            "SELECT * FROM users WHERE referral_code = ?",
            (referral_code.upper(),),
        )
        row = await cursor.fetchone()
        return User.from_row(row) if row else None

    async def create_user(
        self,
        telegram_id: int,
        username: Optional[str],
        full_name: str,
        invited_by: Optional[int] = None,
    ) -> User:
        """Create a new user record. Raises if user already exists."""
        now = datetime.now(timezone.utc).isoformat()
        await self._connection.execute(
            """
            INSERT INTO users (telegram_id, username, full_name, invited_by, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (telegram_id, username, full_name, invited_by, now),
        )
        await self._connection.commit()
        return await self.get_user_by_telegram_id(telegram_id)

    async def update_user(self, telegram_id: int, **fields) -> None:
        """Update user fields dynamically."""
        if not fields:
            return

        set_clause = ", ".join(f"{key} = ?" for key in fields)
        values = list(fields.values()) + [telegram_id]
        await self._connection.execute(
            f"UPDATE users SET {set_clause} WHERE telegram_id = ?",
            values,
        )
        await self._connection.commit()

    async def set_invited_by(self, telegram_id: int, invited_by: int) -> None:
        """Set who invited this user (only if not already set)."""
        user = await self.get_user_by_telegram_id(telegram_id)
        if user and user.invited_by is None:
            await self.update_user(telegram_id, invited_by=invited_by)

    async def add_points(self, telegram_id: int, amount: int = 1) -> None:
        """Add points to a user."""
        await self._connection.execute(
            "UPDATE users SET points = points + ? WHERE telegram_id = ?",
            (amount, telegram_id),
        )
        await self._connection.commit()

    async def mark_reward_given(self, telegram_id: int, reward_type: str) -> None:
        """Mark a referral reward as given for an invited user."""
        field_map = {
            "start": "start_reward",
            "subscription": "subscription_reward",
            "registration": "registration_reward",
        }
        field = field_map.get(reward_type)
        if field:
            await self.update_user(telegram_id, **{field: 1})

    async def set_referral_code(self, telegram_id: int, referral_code: str) -> None:
        """Save unique referral code for a user."""
        await self.update_user(telegram_id, referral_code=referral_code)

    async def referral_code_exists(self, referral_code: str) -> bool:
        """Check if referral code is already taken."""
        cursor = await self._connection.execute(
            "SELECT 1 FROM users WHERE referral_code = ?",
            (referral_code.upper(),),
        )
        return await cursor.fetchone() is not None

    async def count_invited_users(self, telegram_id: int) -> int:
        """Count how many users were invited by this user."""
        cursor = await self._connection.execute(
            "SELECT COUNT(*) FROM users WHERE invited_by = ?",
            (telegram_id,),
        )
        row = await cursor.fetchone()
        return row[0] if row else 0

    async def get_user_rank(self, telegram_id: int) -> int:
        """Get user's rank by points (1 = highest)."""
        cursor = await self._connection.execute(
            """
            SELECT COUNT(*) + 1 AS rank
            FROM users
            WHERE points > (SELECT points FROM users WHERE telegram_id = ?)
            """,
            (telegram_id,),
        )
        row = await cursor.fetchone()
        return row[0] if row else 0

    async def get_top_users(self, limit: int = 10) -> list[User]:
        """Get top users sorted by points descending."""
        cursor = await self._connection.execute(
            """
            SELECT * FROM users
            ORDER BY points DESC, created_at ASC
            LIMIT ?
            """,
            (limit,),
        )
        rows = await cursor.fetchall()
        return [User.from_row(row) for row in rows]

    async def get_all_users_sorted(self) -> list[User]:
        """Get all users sorted by points descending."""
        cursor = await self._connection.execute(
            "SELECT * FROM users ORDER BY points DESC, created_at ASC"
        )
        rows = await cursor.fetchall()
        return [User.from_row(row) for row in rows]

    async def get_all_telegram_ids(self) -> list[int]:
        """Get all user Telegram IDs for broadcasting."""
        cursor = await self._connection.execute(
            "SELECT telegram_id FROM users"
        )
        rows = await cursor.fetchall()
        return [row[0] for row in rows]

    async def get_statistics(self) -> dict:
        """Get overall bot statistics."""
        cursor = await self._connection.execute(
            """
            SELECT
                COUNT(*) AS total_users,
                SUM(CASE WHEN is_registered = 1 THEN 1 ELSE 0 END) AS registered_users,
                COALESCE(SUM(points), 0) AS total_points
            FROM users
            """
        )
        row = await cursor.fetchone()
        return {
            "total_users": row["total_users"],
            "registered_users": row["registered_users"],
            "total_points": row["total_points"],
        }
