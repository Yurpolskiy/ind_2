import logging
import os
from aiogram import Router, Bot
from aiogram.types import Message, CallbackQuery
from aiogram.filters import Command
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from db import SessionLocal
from keyboards import item_inline_kb, basket_kb, main_kb
from models import Order, PaymentStatus
from services.catalog_service import CatalogService
from services.user_catalog_service import UserCatalogService
from services.user_service import UserService
from dotenv import load_dotenv

load_dotenv()

router = Router()
logger = logging.getLogger(__name__)


@router.message(Command("catalog"))  # ну тут беремо з минулого проекту + додаємо логер
@router.message(lambda m: m.text == "📦 Catalog")
async def show_catalog(message: Message):
    with SessionLocal() as session:
        catalog_service = CatalogService(session)
        items = catalog_service.get_all_items()

        if not items:
            await message.answer("📦 Каталог порожній.", reply_markup=main_kb())
            logger.info(f"User {message.from_user.id} viewed empty catalog")
            return

        for item in items:
            text = (
                f"🆔 <b>ID:</b> {item.id}\n"
                f"📦 <b>Назва:</b> {item.name}\n"
                f"📊 <b>Кількість:</b> {item.quantity} шт\n"
                f"💰 <b>Ціна:</b> {item.price} грн"
            )
            await message.answer(text, reply_markup=item_inline_kb(item.id))

        logger.info(
            f"User {message.from_user.id} viewed catalog with {len(items)} items"
        )


@router.callback_query(
    lambda c: c.data.startswith("item:")
)  # отримаємо ітем (детальки (нічого нового не отримаємо))
async def show_item_details(call: CallbackQuery):
    item_id = int(call.data.split(":")[1])

    with SessionLocal() as session:
        catalog_service = CatalogService(session)
        item = catalog_service.get_item(item_id)

        if not item:
            await call.answer("❌ Товар не знайдено", show_alert=True)
            return

        text = (
            f"📦 <b>Деталі товару</b>\n\n"
            f"🆔 <b>ID:</b> {item.id}\n"
            f"📛 <b>Назва:</b> {item.name}\n"
            f"📊 <b>Кількість на складі:</b> {item.quantity} шт\n"
            f"💰 <b>Ціна:</b> {item.price} грн"
        )

        await call.message.edit_text(text, reply_markup=item_inline_kb(item.id))
        await call.answer()
        logger.info(f"User {call.from_user.id} viewed details of item {item_id}")


@router.callback_query(lambda c: c.data.startswith("add:"))  # Додаємо новий товар
async def add_to_cart_callback(call: CallbackQuery):
    item_id = int(call.data.split(":")[1])
    telegram_id = call.from_user.id

    with SessionLocal() as session:
        user_service = UserService(session)
        user_catalog_service = UserCatalogService(session)
        catalog_service = CatalogService(session)

        item = catalog_service.get_item(item_id)
        if not item:
            await call.answer("❌ Товар не знайдено", show_alert=True)
            return

        if item.quantity <= 0:
            await call.answer("❌ Товар закінчився", show_alert=True)
            return

        user = user_service.get_or_create_user(
            telegram_id=telegram_id,
            full_name=call.from_user.full_name or call.from_user.username,
        )

        user_catalog_service.add_or_increment(
            user_id=user.id, item_id=item_id, quantity=1
        )

        await call.answer("✅ Товар додано в кошик!")
        logger.info(
            f"User {telegram_id} added item {item_id} to cart"
        )  # реально логєр крута штука


@router.message(lambda m: m.text == "🛒 Basket")
async def show_basket(message: Message):  # отримаємо нашу корзину
    telegram_id = message.from_user.id

    with SessionLocal() as session:
        user_service = UserService(session)
        user_catalog_service = UserCatalogService(session)

        try:
            user = user_service.get_user(telegram_id=telegram_id)
        except ValueError:
            await message.answer(
                "❌ Користувача не знайдено. Натисніть /start для реєстрації",
                reply_markup=main_kb(),
            )
            return

        links = user_catalog_service.get_user_items(user.id)

        if not links:
            await message.answer("🛒 Ваш кошик порожній.", reply_markup=basket_kb())
            logger.info(f"User {telegram_id} viewed empty basket")
            return

        lines = []
        total = 0
        for link in links:
            item = link.item
            subtotal = item.price * link.quantity
            lines.append(
                f"{item.name} - {link.quantity} шт * {item.price} грн = {subtotal} грн"  # знову математика для дошколят (в окремий модуль потім)
            )
            total += subtotal

        basket_text = (
            "🛒 <b>Ваш кошик:</b>\n\n"
            + "\n".join(lines)
            + f"\n\n💰 <b>Загальна сума:</b> {total} грн"
        )

        await message.answer(basket_text, reply_markup=basket_kb())
        logger.info(  # і знову логуємо =)
            f"User {telegram_id} viewed basket with {len(links)} items, total: {total} грн"
        )


@router.message(
    lambda m: m.text == "💩 Reset basket"
)  # тут смайлик говняхи прикольний, заслуговує додаткові 20 балів =)
async def reset_basket(message: Message):
    telegram_id = message.from_user.id

    with SessionLocal() as session:
        user_service = UserService(session)
        user_catalog_service = UserCatalogService(session)

        try:
            user = user_service.get_user(
                telegram_id=telegram_id
            )  #!TODO винести в окремий модуль
        except ValueError:
            await message.answer(
                "❌ Користувача не знайдено. Натисніть /start для реєстрації",
                reply_markup=main_kb(),
            )
            return

        user_catalog_service.reset_user_cart(user.id)

        await message.answer("✅ Ваш кошик очищено", reply_markup=basket_kb())
        logger.info(f"User {telegram_id} reset basket")


async def on_success_payment(user_id: int, telegram_id: int, total_amount: int):
    logger.info(
        f"on_success_payment: user_id={user_id}, telegram_id={telegram_id}, total_amount={total_amount}"
    )

    with SessionLocal() as session:
        user_service = UserService(session)
        user_catalog_service = UserCatalogService(session)
        catalog_service = CatalogService(session)

        cart_items = user_catalog_service.get_user_items(user_id)
        logger.info(f"Cart items found: {len(cart_items) if cart_items else 0}")

        if not cart_items:
            logger.warning(f"No cart items found for user {user_id}")
            return

        receipt_lines = (
            []
        )  # ну тут трошка математики, беремо кожне замовлення створюємо посилання на оплату, відновлюємо враховуючи скільки юзер чого купив:w

        for cart_item in cart_items:
            product = cart_item.item

            catalog_service.update_item(
                name=product.name,
                item_id=product.id,
                quantity=max(0, product.quantity - cart_item.quantity),
                price=product.price,
            )

            receipt_lines.append(
                f"{product.name} * {cart_item.quantity} = {product.price * cart_item.quantity}"
            )

        order = Order(
            user_id=user_id, total_amount=total_amount, status=PaymentStatus.PAID
        )
        session.add(order)
        session.flush()

        user_catalog_service.reset_user_cart(user_id)
        session.commit()

        receipt_text = (  # створюємо чек =)
            f"💯 payment successful!\n\n"
            f"🧾 Receipt № {order.id}\n"
            f"{chr(10).join(receipt_lines)}\n\n"
            f"🏦 Total: {total_amount / 100} $\n"
        )

        logger.info(f"Preparing to send receipt to telegram_id={telegram_id}")

        bot_token = os.getenv(
            "BOT_URL"
        )  # Ось тут ми трошки багато хардкодимо і визиваємо інстанс бота щоб відправити чек після оплати, думаю є кращі рішення, але маємо, що маємо
        if bot_token:
            bot = Bot(
                token=bot_token, default=DefaultBotProperties(parse_mode=ParseMode.HTML)
            )
            try:
                await bot.send_message(telegram_id, receipt_text)
                logger.info(f"Receipt sent successfully to telegram_id={telegram_id}")
            except Exception as e:
                logger.error(
                    f"Failed to send receipt to telegram_id={telegram_id}: {e}",
                    exc_info=True,
                )
            finally:
                await bot.session.close()
        else:
            logger.error("BOT_URL not set in environment variables")

        logger.info(f"Payment successful for user {user_id}, order {order.id}")
