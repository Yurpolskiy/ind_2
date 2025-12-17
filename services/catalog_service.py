from typing import Optional, List, Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from models import Catalog


class CatalogService:
    def __init__(self, session: Session):
        self.session = session

    def create_item(self, name: str, quantity: int = 1, price: int = 0):
        item = Catalog(name=name, quantity=quantity, price=price)
        self.session.add(item)
        self.session.commit()
        self.session.refresh(item)
        return item

    def get_item(self, item_id: int) -> Optional[Catalog]:
        return self.session.execute(
            select(Catalog).where(Catalog.id == item_id)
        ).scalar_one_or_none()

    def get_all_items(self) -> Sequence[Catalog]:
        return self.session.execute(
            select(Catalog)
        ).scalars().all()

    def update_item(self, item_id: int, name: str | None, quantity: int | None = 1, price: int | None = 0) -> bool:
        item = self.get_item(item_id)
        if not item:
            return False

        if name is not None:
            item.name = name
        if quantity is not None:
            item.quantity = quantity
        if price is not None:
            item.price = price

        self.session.commit()
        self.session.refresh(item)
        return True

    def delete_item(self, item_id: int) -> bool:
        item = self.get_item(item_id)
        if not item:
            return False

        self.session.delete(item)
        self.session.commit()
        return True

    def set_price(self, item_id: int, price: int) -> bool:
        item = self.get_item(item_id)
        if not item:
            return False
        item.price = price
        self.session.commit()
        self.session.refresh(item)
        return True