from typing import Sequence
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton
from models import Catalog


def main_kb() -> ReplyKeyboardMarkup:
    kb = ReplyKeyboardMarkup(
        keyboard=[
            [
                KeyboardButton(text="📦 Catalog"),
                KeyboardButton(text="🛒 Basket")
            ],
            [
                KeyboardButton(text="ℹ️ Profile"),
                KeyboardButton(text="ℹ️ Info")
            ],
            [
                KeyboardButton(text="❓ Help")
            ]
        ],
        resize_keyboard=True
    )
    return kb


def item_inline_kb(item_id: int) -> InlineKeyboardMarkup:
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="📋 Деталі",
                    callback_data=f"item:{item_id}"
                )
            ],
            [
                InlineKeyboardButton(
                    text="🛒 Додати в кошик",
                    callback_data=f"add:{item_id}"
                )
            ],
            [
                InlineKeyboardButton(
                    text="✅ Замовити",
                    callback_data=f"order_item:{item_id}"
                )
            ]
        ]
    )
    return kb


def basket_kb() -> ReplyKeyboardMarkup:
    kb = ReplyKeyboardMarkup(
        keyboard=[
            [
                KeyboardButton(text="🔙 In menu"),
                KeyboardButton(text="💩 Reset basket")
            ],
            [
                KeyboardButton(text="☑️ Complete order")
            ]
        ],
        resize_keyboard=True
    )
    return kb


def admin_reply_kb() -> ReplyKeyboardMarkup:
    kb = ReplyKeyboardMarkup(
        keyboard=[
            [
                KeyboardButton(text="📦 Show catalog"),
                KeyboardButton(text="➕ Add item")
            ],
            [
                KeyboardButton(text="📋 Orders"),
                KeyboardButton(text="🔙 In menu")
            ]
        ],
        resize_keyboard=True
    )
    return kb


def admin_items_inline_kb(items: Sequence[Catalog]) -> InlineKeyboardMarkup:
    buttons = []
    for item in items:
        text = f"{item.id} - {item.name} - {item.quantity} шт"
        buttons.append([
            InlineKeyboardButton(
                text=text,
                callback_data=f"admin_item:{item.id}"
            )
        ])
    
    kb = InlineKeyboardMarkup(inline_keyboard=buttons)
    return kb


def item_actions_kb(item_id: int) -> InlineKeyboardMarkup:
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="➕ Додати кількість",
                    callback_data=f"addqtty:{item_id}"
                ),
                InlineKeyboardButton(
                    text="✖️ Видалити товар",
                    callback_data=f"delete:{item_id}"
                )
            ]
        ]
    )
    return kb


def order_confirmation_kb(order_id: int) -> InlineKeyboardMarkup:
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="✅ Підтвердити",
                    callback_data=f"confirm_order:{order_id}"
                ),
                InlineKeyboardButton(
                    text="❌ Відхилити",
                    callback_data=f"reject_order:{order_id}"
                )
            ]
        ]
    )
    return kb
