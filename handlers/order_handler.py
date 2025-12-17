import logging
import os
from aiogram import Router, Bot
from aiogram.types import Message, CallbackQuery
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from db import SessionLocal
from keyboards import basket_kb, main_kb, order_confirmation_kb
from models import Order, PaymentStatus, UserCatalog
from sqlalchemy import select
from payments.payments import create_checkout_session
from services.catalog_service import CatalogService
from services.user_catalog_service import UserCatalogService
from services.user_service import UserService
from dotenv import load_dotenv

load_dotenv()

router = Router()
logger = logging.getLogger(__name__)


class OrderStates(StatesGroup):  # стейти для оформлення замовлення
    waiting_contact = State()
    waiting_confirmation = State()


@router.message(Command("order"))
@router.message(lambda m: m.text == "☑️ Complete order")
async def start_order(message: Message, state: FSMContext):
    telegram_id = message.from_user.id

    with SessionLocal() as session:
        user_service = UserService(session)
        user_catalog_service = UserCatalogService(session)

        try:
            user = user_service.get_user(telegram_id=telegram_id)
        except ValueError:  # можна винести потім в окремий модуль
            await message.answer(
                "❌ Користувача не знайдено. Натисніть /start для реєстрації",
                reply_markup=main_kb(),
            )
            return

        links = user_catalog_service.get_user_items(user.id)

        if not links:
            await message.answer(
                "❌ Ваш кошик порожній. Додайте товари перед оформленням замовлення.",
                reply_markup=main_kb(),
            )
            return

        # перевірка наявності товарів на складі
        catalog_service = CatalogService(session)
        validation_errors = []
        total_amount = 0

        for link in links:
            item = catalog_service.get_item(link.item_id)
            if not item:
                validation_errors.append(f"Товар '{link.item.name}' більше не існує")
                continue
                # ось це дуже корисна перевірка
            if item.quantity < link.quantity:
                validation_errors.append(
                    f"Товар '{item.name}': доступно {item.quantity} шт, а ви хочете {link.quantity} шт"
                )
                continue

            total_amount += item.price * link.quantity

        if validation_errors:
            error_text = "❌ <b>Помилки валідації:</b>\n\n" + "\n".join(
                f"---{err}---" for err in validation_errors
            )
            await message.answer(error_text, reply_markup=basket_kb())
            logger.warning(
                f"User {telegram_id} order validation failed: {validation_errors}"
            )
            return

        # Збереження даних замовлення
        await state.update_data(
            user_id=user.id, telegram_id=telegram_id, total_amount=total_amount
        )

        # ну тут зрозуміло
        order = Order(
            user_id=user.id, total_amount=total_amount, status=PaymentStatus.PENDING
        )
        session.add(order)
        session.commit()
        session.refresh(order)

        await state.update_data(order_id=order.id)
        await state.set_state(OrderStates.waiting_confirmation)  # ставимо стейт

        # відправляємо до адміну
        await send_order_to_admins(message.bot, order, user, links, session)

        # Підтвердження користувачу
        order_text = (
            f"📋 <b>Ваше замовлення №{order.id}</b>\n\n"
            f"💰 <b>Загальна сума:</b> {total_amount} грн\n\n"
            f"✅ Замовлення прийнято та відправлено адміністраторам для обробки.\n"
            f"Очікуйте підтвердження."
        )

        await message.answer(order_text, reply_markup=main_kb())
        logger.info(  # Звісно логуємо
            f"User {telegram_id} created order {order.id} with total {total_amount} грн"
        )

        try:
            SUCCESS_URL = os.getenv("SUCCESS_URL")  # отримуємо все для стріпу
            CANCEL_URL = os.getenv("CANCEL_URL")
            CURRENCY = os.getenv("CURRENCY", "usd")

            logger.info(
                f"Payment config: SUCCESS_URL={SUCCESS_URL}, CANCEL_URL={CANCEL_URL}, CURRENCY={CURRENCY}"
            )

            if SUCCESS_URL and CANCEL_URL:
                line_items = []
                for link in links:
                    item = link.item
                    line_items.append(
                        {
                            "price_data": {
                                "currency": CURRENCY,
                                "product_data": {"name": item.name},
                                "unit_amount": item.price * 100,
                            },
                            "quantity": link.quantity,
                        }
                    )

                logger.info(f"Creating checkout session with {len(line_items)} items")
                checkout_url = create_checkout_session(
                    line_items=line_items,
                    success_url=SUCCESS_URL,
                    cancel_url=CANCEL_URL,
                    total_amount=total_amount * 100,
                    user_id=user.id,
                    telegram_id=telegram_id,
                )

                logger.info(
                    f"Checkout URL created: {checkout_url}"
                )  # логуємо все все все бо фіксити я це більше не хочу
                await message.answer(
                    f"💳 Для завершення замовлення перейдіть за посиланням:\n{checkout_url}",
                    reply_markup=main_kb(),
                )
            else:
                logger.warning(
                    f"SUCCESS_URL or CANCEL_URL not set. SUCCESS_URL={SUCCESS_URL}, CANCEL_URL={CANCEL_URL}"
                )
                await message.answer(
                    "⚠️ Оплата не налаштована. Ми в...",
                    reply_markup=main_kb(),
                )
        except Exception as e:
            logger.error(
                f"Payment error for user {telegram_id}: {e}", exc_info=True
            )  # не зважайте увагу на багатомовність, тут ще навіть німецкьої немає xD
            await message.answer(
                f"❌ Помилка при створенні платежу: {str(e)}", reply_markup=main_kb()
            )

        await state.clear()


@router.callback_query(
    lambda c: c.data.startswith("order_item:")
)  # ось ця штука для оформлення замовлення одного товару з каталогу чисто по приколу
async def order_single_item(call: CallbackQuery):
    item_id = int(call.data.split(":")[1])
    telegram_id = call.from_user.id

    with SessionLocal() as session:
        user_service = UserService(session)
        user_catalog_service = UserCatalogService(session)
        catalog_service = CatalogService(session)

        try:
            user = user_service.get_user(telegram_id=telegram_id)
        except ValueError:
            user = user_service.get_or_create_user(
                telegram_id=telegram_id,
                full_name=call.from_user.full_name or call.from_user.username,
            )

        item = catalog_service.get_item(item_id)
        if not item:
            await call.answer("❌ Товар не знайдено", show_alert=True)
            return

        if item.quantity <= 0:
            await call.answer("❌ Товар закінчився", show_alert=True)
            return

        user_catalog_service.add_or_increment(  # Товар до кошика !!
            user_id=user.id, item_id=item_id, quantity=1
        )

        # ну тут зрозуміло
        order = Order(
            user_id=user.id, total_amount=item.price, status=PaymentStatus.PENDING
        )
        session.add(order)
        session.commit()
        session.refresh(order)

        # Відправка адміном (не працює доречі)
        link = session.execute(
            select(UserCatalog).where(
                UserCatalog.user_id == user.id, UserCatalog.item_id == item_id
            )
        ).scalar_one_or_none()

        if link:
            await send_order_to_admins(call.bot, order, user, [link], session)

        await call.answer("✅ Замовлення оформлено!", show_alert=True)
        logger.info(
            f"User {telegram_id} ordered single item {item_id}, order {order.id}"
        )


async def send_order_to_admins(bot: Bot, order: Order, user, links, session):
    from services.user_service import UserService

    user_service = UserService(session)
    admins = user_service.get_all_admins()

    if not admins:
        logger.warning("GG no admins, we fucked up =)")
        return

    order_lines = []
    for link in links:
        item = link.item
        order_lines.append(
            f"{item.name} - {link.quantity} шт * {item.price} грн = {item.price * link.quantity} грн"  # математика для дошколят
        )

    order_text = (
        f"📋 <b>Нове замовлення №{order.id}</b>\n\n"
        f"👤 <b>Користувач:</b> {user.full_name} (ID: {user.id})\n"
        f"🆔 <b>Telegram ID:</b> {user.telegram_id}\n\n"
        f"🛒 <b>Товари:</b>\n" + "\n".join(order_lines) + "\n\n"
        f"💰 <b>Загальна сума:</b> {order.total_amount} грн\n"
        f"📊 <b>Статус:</b> {order.status.value}"
    )

    for admin in admins:  # відправляємо адміну
        try:
            await bot.send_message(
                admin.telegram_id,
                order_text,
                reply_markup=order_confirmation_kb(order.id),
            )
            logger.info(f"Order {order.id} sent to admin {admin.telegram_id}")
        except Exception as e:
            logger.error(
                f"Failed to send order {order.id} to admin {admin.telegram_id}: {e}"
            )
