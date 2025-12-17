from typing import List, Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from models import User, Roles


class UserService:
    def __init__(self, session: Session):
        self.session = session


    def get_or_create_user(self, telegram_id: int, full_name: str):
        user = self.session.execute(
            select(User).where(User.telegram_id == telegram_id)
        ).scalar_one_or_none()

        if user:
            return user

        user = User(telegram_id = telegram_id, full_name=full_name)
        self.session.add(user)
        self.session.commit()
        self.session.refresh(user)
        return user


    def get_user(self, telegram_id: int):
        user = self.session.execute(
            select(User).where(User.telegram_id == telegram_id)
        ).scalar_one_or_none()

        if not user:
            raise ValueError("User not found")
        return user


    def set_user_role(self, telegram_id, role: Roles):
        user = self.get_user(telegram_id)
        user.role = role
        self.session.commit()
        self.session.refresh(user)
        return user

    def get_all_admins(self) -> Sequence[User]:
        return self.session.execute(
            select(User).where(User.role == Roles.ADMIN)
        ).scalars().all()