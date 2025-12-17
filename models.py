from enum import Enum

from sqlalchemy import Column, Integer, String, Enum as SAEnum, ForeignKey, UniqueConstraint
from sqlalchemy.orm import relationship

from db import Base


class Roles(str, Enum):
    USER = "user"
    ADMIN = "admin"

class PaymentStatus(str, Enum):
    PENDING = "pending"
    CANCELED = "canceled"
    PAID = "paid"

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, autoincrement=True, nullable=False)
    telegram_id = Column(Integer, nullable=False)
    full_name = Column(String(255), nullable=False)
    role = Column(SAEnum(Roles, name="roles_enum"), nullable=False, default=Roles.USER)

    items = relationship("UserCatalog", back_populates="user", cascade="all, delete-orphan")
    orders = relationship("Order", back_populates="user", cascade="all, delete-orphan")


class Catalog(Base):
    __tablename__ = "catalog"

    id = Column(Integer, primary_key=True, autoincrement=True, nullable=False)
    name = Column(String, nullable=False)
    quantity = Column(Integer, nullable=False, default=1)
    price = Column(Integer, nullable=False, default=0)

    users = relationship("UserCatalog", back_populates="item", cascade="all, delete-orphan")



class UserCatalog(Base):
    __tablename__ = "user_catalog"

    id = Column(Integer, primary_key=True, autoincrement=True, nullable=False)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    item_id = Column(Integer, ForeignKey("catalog.id", ondelete="CASCADE"), nullable=False)
    quantity = Column(Integer, nullable=False, default=1)

    __table_args__ = (UniqueConstraint("user_id", "item_id", name="uq_user_item"),)

    user = relationship("User", back_populates="items")
    item = relationship("Catalog", back_populates="users")


class Order(Base):
    __tablename__ = "orders"

    id = Column(Integer, primary_key=True, autoincrement=True, nullable=False)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    total_amount = Column(Integer, nullable=False)
    status = Column(SAEnum(PaymentStatus, name="payment_status_enum"), nullable=False, default=PaymentStatus.PENDING)

    user = relationship("User", back_populates="orders")