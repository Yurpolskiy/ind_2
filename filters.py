from aiogram.filters import BaseFilter
from aiogram.types import Message, CallbackQuery
from db import SessionLocal
from services.user_service import UserService
from models import Roles


class AdminFilter(BaseFilter):

    async def __call__(self, obj: Message | CallbackQuery) -> bool:
        if isinstance(obj, CallbackQuery):
            telegram_id = obj.from_user.id
        else:
            telegram_id = obj.from_user.id

        with SessionLocal() as session:
            user_service = UserService(session)
            try:
                user = user_service.get_user(telegram_id)
                return user.role == Roles.ADMIN
            except ValueError:
                return False
