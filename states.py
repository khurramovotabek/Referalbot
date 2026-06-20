"""FSM states for user registration flow."""

from aiogram.fsm.state import State, StatesGroup


class RegistrationStates(StatesGroup):
    """States for the multi-step registration process."""

    waiting_for_name = State()
    waiting_for_phone = State()


class AdminStates(StatesGroup):
    """States for admin broadcast flow."""

    waiting_for_broadcast_message = State()
