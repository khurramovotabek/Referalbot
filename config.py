"""Application configuration loaded from environment variables."""

import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

BOT_TOKEN: str = os.getenv("BOT_TOKEN", "")
ADMINS: list[int] = [
    int(admin_id.strip())
    for admin_id in os.getenv("ADMINS", "").split(",")
    if admin_id.strip().isdigit()
]
CHANNELS: list[str] = [
    channel.strip()
    for channel in os.getenv("CHANNELS", "").split(",")
    if channel.strip()
]
DATABASE_PATH: str = str(BASE_DIR / "bot.db")
BOT_USERNAME: str = os.getenv("BOT_USERNAME", "isa_konkurs_bot")

# Flask dashboard settings
DASHBOARD_HOST: str = os.getenv("DASHBOARD_HOST", "127.0.0.1")
DASHBOARD_PORT: int = int(os.getenv("DASHBOARD_PORT", "5000"))
DASHBOARD_SECRET_KEY: str = os.getenv(
    "DASHBOARD_SECRET_KEY", "change-me-in-production"
)

if not BOT_TOKEN:
    raise ValueError("BOT_TOKEN is not set in .env file")
