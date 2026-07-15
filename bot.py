"""
Простой Telegram-бот:
1) Авторизация: логин, пароль, возраст (без базы данных — всё хранится в памяти процесса).
2) После успешной авторизации — калькулятор: сложение, вычитание, умножение, деление.

Запуск:
    pip install -r requirements.txt
    python bot.py

Логин/пароль задаются в .env (см. .env.example).
"""

import logging
import os

from dotenv import load_dotenv
from telegram import ReplyKeyboardMarkup, ReplyKeyboardRemove, Update
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
    ConversationHandler,
    MessageHandler,
    filters,
)

# --------------------------------------------------------------------------
# Настройка
# --------------------------------------------------------------------------

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")
AUTH_LOGIN = os.getenv("AUTH_LOGIN")
AUTH_PASSWORD = os.getenv("AUTH_PASSWORD")

if not BOT_TOKEN or not AUTH_LOGIN or not AUTH_PASSWORD:
    raise RuntimeError(
        "Не заданы переменные окружения. Проверьте файл .env "
        "(нужны BOT_TOKEN, AUTH_LOGIN, AUTH_PASSWORD)."
    )

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

# Состояния диалога
LOGIN, PASSWORD, AGE, MENU, NUM1, NUM2 = range(6)

# Хранилище авторизованных пользователей — просто множество ID в памяти.
# База данных не нужна: при перезапуске бота авторизация слетает, это ок.
authorized_users: set[int] = set()

OPERATIONS = {
    "➕ Сложение": "+",
    "➖ Вычитание": "-",
    "✖️ Умножение": "*",
    "➗ Деление": "/",
}

menu_keyboard = ReplyKeyboardMarkup(
    [[label] for label in OPERATIONS.keys()],
    resize_keyboard=True,
)


# --------------------------------------------------------------------------
# Авторизация
# --------------------------------------------------------------------------

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    user_id = update.effective_user.id

    if user_id in authorized_users:
        await update.message.reply_text(
            "Вы уже авторизованы. Выберите операцию:",
            reply_markup=menu_keyboard,
        )
        return MENU

    await update.message.reply_text(
        "Добро пожаловать! Для доступа к боту нужно авторизоваться.\n\n"
        "Введите логин:",
        reply_markup=ReplyKeyboardRemove(),
    )
    return LOGIN


async def get_login(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data["login"] = update.message.text.strip()
    await update.message.reply_text("Введите пароль:")
    return PASSWORD


async def get_password(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    password = update.message.text.strip()
    login = context.user_data.get("login")

    if login != AUTH_LOGIN or password != AUTH_PASSWORD:
        await update.message.reply_text(
            "Неверный логин или пароль. Попробуйте снова.\n\nВведите логин:"
        )
        return LOGIN

    context.user_data["password_ok"] = True
    await update.message.reply_text("Пароль верный. Укажите ваш возраст:")
    return AGE


async def get_age(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    age_text = update.message.text.strip()

    if not age_text.isdigit() or not (1 <= int(age_text) <= 120):
        await update.message.reply_text(
            "Возраст должен быть числом от 1 до 120. Попробуйте ещё раз:"
        )
        return AGE

    context.user_data["age"] = int(age_text)
    authorized_users.add(update.effective_user.id)

    await update.message.reply_text(
        f"Авторизация успешна! Возраст сохранён: {age_text}.\n\n"
        "Выберите операцию:",
        reply_markup=menu_keyboard,
    )
    return MENU


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    await update.message.reply_text(
        "Диалог отменён. Отправьте /start, чтобы начать заново.",
        reply_markup=ReplyKeyboardRemove(),
    )
    return ConversationHandler.END


# --------------------------------------------------------------------------
# Калькулятор
# --------------------------------------------------------------------------

async def choose_operation(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    text = update.message.text.strip()

    if text not in OPERATIONS:
        await update.message.reply_text(
            "Пожалуйста, выберите операцию с клавиатуры.",
            reply_markup=menu_keyboard,
        )
        return MENU

    context.user_data["operation"] = OPERATIONS[text]
    await update.message.reply_text(
        "Введите первое число:", reply_markup=ReplyKeyboardRemove()
    )
    return NUM1


async def get_num1(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    try:
        context.user_data["num1"] = float(update.message.text.strip().replace(",", "."))
    except ValueError:
        await update.message.reply_text("Это не похоже на число. Введите первое число:")
        return NUM1

    await update.message.reply_text("Введите второе число:")
    return NUM2


async def get_num2(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    try:
        num2 = float(update.message.text.strip().replace(",", "."))
    except ValueError:
        await update.message.reply_text("Это не похоже на число. Введите второе число:")
        return NUM2

    num1 = context.user_data["num1"]
    op = context.user_data["operation"]

    if op == "+":
        result = num1 + num2
    elif op == "-":
        result = num1 - num2
    elif op == "*":
        result = num1 * num2
    elif op == "/":
        if num2 == 0:
            await update.message.reply_text(
                "На ноль делить нельзя. Выберите операцию заново:",
                reply_markup=menu_keyboard,
            )
            return MENU
        result = num1 / num2
    else:
        result = None

    # Красиво обрезаем лишние нули у результата
    result_str = f"{result:g}" if result is not None else "ошибка"

    await update.message.reply_text(
        f"Результат: {num1:g} {op} {num2:g} = {result_str}\n\nВыберите операцию:",
        reply_markup=menu_keyboard,
    )
    return MENU


# --------------------------------------------------------------------------
# Точка входа
# --------------------------------------------------------------------------

def main() -> None:
    application = Application.builder().token(BOT_TOKEN).build()

    conv_handler = ConversationHandler(
        entry_points=[CommandHandler("start", start)],
        states={
            LOGIN: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_login)],
            PASSWORD: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_password)],
            AGE: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_age)],
            MENU: [MessageHandler(filters.TEXT & ~filters.COMMAND, choose_operation)],
            NUM1: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_num1)],
            NUM2: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_num2)],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
    )

    application.add_handler(conv_handler)
    application.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
