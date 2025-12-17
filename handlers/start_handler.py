import logging
from aiogram import Router
from aiogram.types import Message
from aiogram.filters import Command
from db import SessionLocal
from services.user_service import UserService
from keyboards import main_kb

router = Router()
logger = logging.getLogger(__name__)


@router.message(Command("start"))  # стартовий месседж хто не зрозумів
async def cmd_start(message: Message):
    telegram_id = message.from_user.id
    full_name = (
        message.from_user.full_name or message.from_user.username or "Користувач"
    )

    with SessionLocal() as session:
        user_service = UserService(session)
        user = user_service.get_or_create_user(telegram_id, full_name=full_name)

        logger.info(f"User {telegram_id} ({full_name}) started the bot")

    welcome_text = (
        "Вітаємо в інтернет-магазині!\n\n"
        "<b>Доступні команди:</b>\n"
        "/start - початок роботи з ботом\n"
        "/help - список доступних команд\n"
        "/info - інформація про бота\n"
        "/catalog - перегляд каталогу товарів\n"
        "/order - оформлення замовлення\n\n"
    )

    await message.answer(welcome_text, reply_markup=main_kb())


@router.message(lambda m: m.text == "ℹ️ Profile")  # тут для профіля користувача
async def show_profile(message: Message):
    telegram_id = message.from_user.id

    with SessionLocal() as session:
        user_service = UserService(session)
        try:
            user = user_service.get_user(telegram_id)
            text = (
                f"👤 <b>Профіль</b>\n\n"
                f"🆔 ID: {user.id}\n"
                f"📛 Ім'я: {user.full_name}\n"
                f"👑 Роль: {user.role.value}"
            )
            logger.info(f"User {telegram_id} viewed profile")
        except ValueError:  # трошка обробки
            text = "❌ Користувача не знайдено. Натисніть /start для реєстрації"
            logger.warning(
                f"User {telegram_id} tried to view profile but not registered"
            )

    await message.answer(text, reply_markup=main_kb())


@router.message(lambda m: m.text == "🔙 In menu")  # ну тут зрозуміло, або ?
async def in_menu(message: Message):
    await message.answer("🏠 Повернення в меню...", reply_markup=main_kb())
    logger.info(
        f"User {message.from_user.id} returned to main menu"
    )  # завжди логуємо, тому-що я заколібався все фіксити
