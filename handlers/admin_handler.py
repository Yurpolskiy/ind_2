import logging
from aiogram import Router, Bot
from aiogram.types import Message, CallbackQuery
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from db import SessionLocal
from filters import AdminFilter
from keyboards import (
    admin_reply_kb,
    admin_items_inline_kb,
    item_actions_kb,
    main_kb,
    order_confirmation_kb,
)
from models import Roles, PaymentStatus, Order
from services.catalog_service import CatalogService
from services.user_service import UserService
from sqlalchemy import select

router = Router()
logger = logging.getLogger(__name__)

ADMIN_WAITING_QTY = {}
ADMIN_WAITING_ITEM = {}


class AddItemStates(StatesGroup):
    waiting_data = State()


@router.message(Command("admin"))
async def admin_panel(message: Message):
    if not await AdminFilter()(message):
        await message.answer("FUCK OFF")
        logger.warning(f"User {message.from_user.id} tried to access admin panel")
        return

    await message.answer("<b>Панель адміністратора</b>", reply_markup=admin_reply_kb())
    logger.info(f"Admin {message.from_user.id} accessed admin panel")


@router.message(Command("add_item"))  # ось тут додаємо товар
async def add_item_command(message: Message, state: FSMContext):
    if not await AdminFilter()(message):
        await message.answer("FUCK OFF")
        return

    await message.answer(
        "<b>Додавання товару</b>\n\n"
        "Введіть дані товару у форматі:\n"
        "<code>назва;кількість;ціна</code>\n\n"
        "Приклад: <code>Ноутбук;5;25000</code>"
    )
    await state.set_state(AddItemStates.waiting_data)
    logger.info(f"Admin {message.from_user.id} started adding item")


@router.message(AddItemStates.waiting_data)
async def process_new_item(message: Message, state: FSMContext):
    if not await AdminFilter()(message):
        await state.clear()
        return

    text = message.text.strip()
    parts = [p.strip() for p in text.split(";")]

    if len(parts) != 3:
        await message.answer(
            "❌ Невірний формат. Потрібно: <code>назва;кількість;ціна</code>\n"
            "Приклад: <code>Ноутбук;5;25000</code>"
        )
        return

    name, quantity_str, price_str = parts

    # Валідуємо =)
    try:
        quantity = int(quantity_str)
        price = int(price_str)

        if quantity < 0:
            await message.answer("Кількість не може бути від'ємною")
            return

        if price < 0:
            await message.answer("Ціна не може бути від'ємною")
            return

    except ValueError:
        await message.answer("Кількість та ціна повинні бути числами")
        return

    with SessionLocal() as session:
        catalog_service = CatalogService(session)
        item = catalog_service.create_item(name=name, quantity=quantity, price=price)

        await message.answer(
            f"<b>Товар додано:</b>\n\n"
            f"Назва: {item.name}\n"
            f"Кількість: {item.quantity} шт\n"
            f"Ціна: {item.price} грн",
            reply_markup=admin_reply_kb(),
        )
        logger.info(
            f"Admin {message.from_user.id} added item: {item.name} (ID: {item.id})"
        )

    await state.clear()


@router.message(Command("remove_item"))
async def remove_item_command(message: Message):
    if not await AdminFilter()(message):
        await message.answer(
            "Доступ заборонено. Ця команда доступна тільки адміністраторам."
        )
        return

    with SessionLocal() as session:
        catalog_service = CatalogService(session)
        items = catalog_service.get_all_items()

        if not items:
            await message.answer("📦 Каталог порожній.", reply_markup=admin_reply_kb())
            return

        await message.answer(
            "📦 <b>Виберіть товар для видалення:</b>",
            reply_markup=admin_items_inline_kb(items),
        )
        logger.info(f"Admin {message.from_user.id} viewing catalog for removal")


@router.message(lambda m: m.text == "📦 Show catalog")  # каталог для адмінів
async def show_admin_catalog(message: Message):
    if not await AdminFilter()(message):
        await message.answer("Доступ заборонено.")
        return

    with SessionLocal() as session:
        catalog_service = CatalogService(session)
        items = catalog_service.get_all_items()

        if not items:
            await message.answer("📦 Каталог порожній.", reply_markup=admin_reply_kb())
            return

        await message.answer(
            "📦 <b>Каталог товарів:</b>", reply_markup=admin_items_inline_kb(items)
        )
        logger.info(f"Admin {message.from_user.id} viewed catalog")


@router.message(lambda m: m.text == "➕ Add item")  # додаємо товар до каталогу
async def add_item_button(message: Message, state: FSMContext):
    await add_item_command(message, state)


@router.message(Command("orders"))
@router.message(lambda m: m.text == "📋 Orders")  # Список замовлень адміну
async def show_orders(message: Message):
    if not await AdminFilter()(message):
        await message.answer("FUCK OFF")
        return

    with SessionLocal() as session:
        orders = (  # а тут захардкодимо я втомився
            session.execute(select(Order).order_by(Order.id.desc())).scalars().all()
        )

        if not orders:
            await message.answer("Замовлень немає.", reply_markup=admin_reply_kb())
            logger.info(f"Admin {message.from_user.id} viewed empty orders list")
            return

        orders_text = "<b>Список замовлень:</b>\n\n"
        for order in orders[:10]:  # Показуємо останні 10 замовлень
            status_emoji = {  # типу круті програмісти
                PaymentStatus.PENDING: "⏳",
                PaymentStatus.PAID: "✅",
                PaymentStatus.CANCELED: "❌",
            }.get(order.status, "❓")

            orders_text += (
                f"{status_emoji} <b>Замовлення №{order.id}</b>\n"
                f"👤 Користувач ID: {order.user_id}\n"
                f"💰 Сума: {order.total_amount} грн\n"
                f"📊 Статус: {order.status.value}\n\n"
            )

        await message.answer(orders_text, reply_markup=admin_reply_kb())
        logger.info(f"Admin {message.from_user.id} viewed {len(orders)} orders")


@router.callback_query(lambda c: c.data.startswith("admin_item:"))
async def show_admin_item(call: CallbackQuery):
    """Показати товар адміністратору з можливістю редагування"""
    if not await AdminFilter()(call):
        await call.answer("❌ Доступ заборонено", show_alert=True)
        return

    item_id = int(call.data.split(":")[1])

    with SessionLocal() as session:
        catalog_service = CatalogService(session)
        item = catalog_service.get_item(item_id)

        if not item:
            await call.answer("Товар не знайдено", show_alert=True)
            return

        text = (
            f"📦 <b>Товар</b>\n\n"
            f"🆔 <b>ID:</b> {item.id}\n"
            f"📛 <b>Назва:</b> {item.name}\n"
            f"💰 <b>Ціна:</b> {item.price} грн\n"
            f"📊 <b>Кількість:</b> {item.quantity} шт"
        )

        await call.message.edit_text(text, reply_markup=item_actions_kb(item.id))
        await call.answer()
        logger.info(f"Admin {call.from_user.id} viewed item {item_id}")


@router.callback_query(lambda c: c.data.startswith("addqtty:"))  # Додаємо кількість
async def start_add_quantity(call: CallbackQuery):
    """Почати додавання кількості товару"""
    if not await AdminFilter()(call):
        await call.answer("FUCK OFF", show_alert=True)
        return

    item_id = int(call.data.split(":")[1])
    ADMIN_WAITING_QTY[call.from_user.id] = item_id

    await call.answer()
    await call.message.answer("Введіть кількість для додавання (число):")
    logger.info(f"Admin {call.from_user.id} started adding quantity to item {item_id}")


@router.message(
    lambda m: m.from_user.id in ADMIN_WAITING_QTY
)  # тут як і в минулому проєкті
async def process_add_quantity(message: Message):
    if not await AdminFilter()(message):
        ADMIN_WAITING_QTY.pop(message.from_user.id, None)
        return

    admin_id = message.from_user.id
    item_id = ADMIN_WAITING_QTY[admin_id]

    try:
        quantity_to_add = int(message.text.strip())
        if quantity_to_add < 0:
            await message.answer("Кількість не може бути від'ємною")
            ADMIN_WAITING_QTY.pop(admin_id, None)
            return
    except ValueError:  # трошка валідації
        await message.answer("Введіть число!")
        ADMIN_WAITING_QTY.pop(admin_id, None)
        return

    with SessionLocal() as session:
        catalog_service = CatalogService(session)
        item = catalog_service.get_item(item_id)

        if not item:
            await message.answer("Товар не знайдено")
            ADMIN_WAITING_QTY.pop(admin_id, None)
            return

        new_quantity = item.quantity + quantity_to_add
        catalog_service.update_item(
            item_id=item.id, quantity=new_quantity, price=item.price, name=item.name
        )
        session.commit()

        await message.answer(
            f"Кількість оновлено:\n" f"📦 {item.name} - {new_quantity} шт",
            reply_markup=admin_reply_kb(),
        )
        logger.info(
            f"Admin {admin_id} added {quantity_to_add} to item {item_id}, new quantity: {new_quantity}"
        )

    ADMIN_WAITING_QTY.pop(admin_id, None)


@router.callback_query(lambda c: c.data.startswith("delete:"))
async def delete_item(call: CallbackQuery):
    if not await AdminFilter()(call):
        await call.answer("FUCK OFF", show_alert=True)
        return

    item_id = int(call.data.split(":")[1])

    with SessionLocal() as session:
        catalog_service = CatalogService(session)
        item = catalog_service.get_item(item_id)

        if not item:
            await call.answer("Товар не знайдено", show_alert=True)
            return

        item_name = item.name
        catalog_service.delete_item(item_id)
        session.commit()

        await call.message.edit_text(f"✅ Товар '{item_name}' видалено")
        await call.answer("✅ Товар видалено")
        logger.info(f"Admin {call.from_user.id} deleted item {item_id} ({item_name})")


@router.callback_query(
    lambda c: c.data.startswith("confirm_order:")
)  # підтверджуємо замовлення
async def confirm_order(call: CallbackQuery):
    if not await AdminFilter()(call):
        await call.answer("FUCK OFF", show_alert=True)
        return

    order_id = int(call.data.split(":")[1])

    with SessionLocal() as session:
        order = session.execute(
            select(Order).where(Order.id == order_id)
        ).scalar_one_or_none()

        if not order:
            await call.answer("Замовлення не знайдено", show_alert=True)
            return

        order.status = PaymentStatus.PAID
        session.commit()

        # Повідомлення користувачу
        try:
            await call.bot.send_message(
                order.user.telegram_id,
                f"✅ Ваше замовлення №{order.id} підтверджено адміністратором!",
            )
        except Exception as e:
            logger.error(
                f"Failed to notify user {order.user.telegram_id} about order confirmation: {e}"
            )

        await call.message.edit_text(
            f"✅ Замовлення №{order.id} підтверджено", reply_markup=None
        )
        await call.answer("✅ Замовлення підтверджено")
        logger.info(f"Admin {call.from_user.id} confirmed order {order_id}")


@router.callback_query(
    lambda c: c.data.startswith("reject_order:")
)  # відхилюємо замолвення
async def reject_order(call: CallbackQuery):
    if not await AdminFilter()(call):
        await call.answer("FUCK OFF", show_alert=True)
        return

    order_id = int(call.data.split(":")[1])

    with SessionLocal() as session:
        order = session.execute(
            select(Order).where(Order.id == order_id)
        ).scalar_one_or_none()

        if not order:
            await call.answer("Замовлення не знайдено", show_alert=True)
            return

        order.status = PaymentStatus.CANCELED
        session.commit()

        # Повідомлення користувачу
        try:
            await call.bot.send_message(
                order.user.telegram_id,
                f"❌ Ваше замовлення №{order.id} відхилено адміністратором.",
            )
        except Exception as e:
            logger.error(
                f"Failed to notify user {order.user.telegram_id} about order rejection: {e}"
            )

        await call.message.edit_text(
            f"❌ Замовлення №{order.id} відхилено", reply_markup=None
        )
        await call.answer("❌ Замовлення відхилено")
        logger.info(f"Admin {call.from_user.id} rejected order {order_id}")


@router.message(lambda m: m.text == "🔙 In menu")  # До головного меню
async def admin_back_to_menu(message: Message):
    await message.answer("Повернення в меню...", reply_markup=main_kb())
    logger.info(f"Admin {message.from_user.id} returned to main menu")
