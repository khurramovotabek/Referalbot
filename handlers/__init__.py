"""Handler package — register all routers here."""

from aiogram import Router

from handlers import admin, menu, start


def get_all_routers() -> list[Router]:
    """Return all handler routers."""
    return [
        start.router,
        menu.router,
        admin.router,
    ]
