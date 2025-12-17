import logging
from aiogram import Router
from aiogram.types import Message
from aiogram.filters import Command
from db import SessionLocal
from keyboards import main_kb
from models import Roles
from services.user_service import UserService

router = Router()
logger = logging.getLogger(__name__)


@router.message(Command("help"))
@router.message(lambda m: m.text == "❓ Help")
async def cmd_help(message: Message):
    help_text = (
        "<b>Доступні команди:</b>\n\n"
        "<b>Основні команди:</b>\n"
        "/start - початок роботи з ботом\n"
        "/help - цей список команд\n"
        "/info - інформація про бота\n\n"
        "<b>Каталог та замовлення:</b>\n"
        "/catalog - перегляд каталогу товарів\n"
        "/order - оформлення замовлення\n\n"
        "<b>Адміністративні команди:</b>\n"
        "/admin - панель адміністратора\n"
        "/add_item - додати товар до каталогу\n"
        "/remove_item - видалити товар з каталогу\n"
        "/orders - перегляд замовлень\n\n"
        "<b>Підказка:</b> Використовуйте кнопки нижче для швидкого доступу."
    )

    await message.answer(help_text, reply_markup=main_kb())
    logger.info(f"User {message.from_user.id} requested help")


@router.message(Command("info"))
@router.message(lambda m: m.text == "ℹ️ Info")
async def cmd_info(message: Message):
    """Обробник команди /info - інформація про бота"""
    info_text = (
        "ℹ<b>Інформація про бота</b>\n\n"
        "<b>Функціонал:</b>\n"
        "Цей бот дозволяє вам:\n"
        "Переглядати каталог товарів\n"
        "Додавати товари в кошик\n"
        "Оформляти замовлення\n"
        "Здійснювати оплату через Telegram Payments API\n\n"
        "<b>Контактна інформація:</b>\n"
        "Якщо у вас виникли питання або проблеми, зверніться до адміністратора.\n\n"
        "<b>Безпека:</b>\n"
        "Всі ваші дані захищені та обробляються відповідно до правил конфіденційності."
    )

    await message.answer(info_text, reply_markup=main_kb())
    logger.info(f"User {message.from_user.id} requested info")


@router.message(Command("add_admin"))
async def add_admin(message: Message):
    telegram_id = message.from_user.id

    with SessionLocal() as session:
        user_service = UserService(session)
        try:
            user = user_service.get_user(telegram_id)
        except ValueError:
            user = user_service.get_or_create_user(
                telegram_id=telegram_id,
                full_name=message.from_user.full_name or message.from_user.username,
            )

        user_service.set_user_role(telegram_id=telegram_id, role=Roles.ADMIN)

        await message.answer("✅ Ви тепер адміністратор!", reply_markup=main_kb())
        logger.info(f"User {telegram_id} was granted admin role")
