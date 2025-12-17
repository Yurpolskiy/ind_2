from typing import Optional, Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from models import UserCatalog


class UserCatalogService:
    def __init__(self, session: Session):
        self.session = session

    def get_link(self, user_id: int, item_id: int) -> Optional[UserCatalog]:
        return self.session.execute(
            select(UserCatalog).where(
                UserCatalog.user_id == user_id,
                UserCatalog.item_id == item_id,
            )
        ).scalar_one_or_none()

    def reset_item(self, user_id: int, item_id: int) -> bool:
        link = self.get_link(user_id, item_id)
        if not link:
            return False
        self.session.delete(link)
        self.session.commit()
        return True

    def reset_user_cart(self, user_id: int) -> None:
        links = (
            (
                self.session.execute(
                    select(UserCatalog).where(UserCatalog.user_id == user_id)
                )
            )
            .scalars()
            .all()
        )

        for link in links:
            self.session.delete(link)
        self.session.commit()

    def add_or_increment(
        self, user_id: int, item_id: int, quantity: int
    ) -> UserCatalog:
        link = self.get_link(user_id, item_id)
        if link:
            link.quantity += quantity
        else:
            link = UserCatalog(
                user_id=user_id,
                item_id=item_id,
                quantity=quantity,
            )
            self.session.add(link)

        self.session.commit()
        self.session.refresh(link)
        return link

    def set_quantity(self, user_id: int, item_id: int, quantity: int) -> bool:
        link = self.get_link(user_id, item_id)
        if not link:
            return False

        if quantity <= 0:
            self.session.delete(link)
        else:
            link.quantity = quantity

        self.session.commit()
        return True

    def get_user_items(self, user_id: int) -> Sequence[UserCatalog]:
        return (
            self.session.execute(
                select(UserCatalog).where(UserCatalog.user_id == user_id)
            )
            .scalars()
            .all()
        )

    def get_item_users(self, item_id: int) -> Sequence[UserCatalog]:
        return (
            self.session.execute(
                select(UserCatalog).where(UserCatalog.item_id == item_id)
            )
            .scalars()
            .all()
        )
