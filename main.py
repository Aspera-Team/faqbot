import os
import asyncio
import logging
import yaml
from pathlib import Path
from aiogram import Bot, Dispatcher, types
from aiogram.filters import Command
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.context import FSMContext
from dotenv import load_dotenv

# Загружаем переменные окружения
load_dotenv()

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Получаем токен бота из переменных окружения
BOT_TOKEN = os.getenv('BOT_TOKEN')
ADMIN_ID = int(os.getenv('ADMIN_ID', 0))

if not BOT_TOKEN:
    raise ValueError("BOT_TOKEN не найден в переменных окружения!")

if not ADMIN_ID:
    raise ValueError("ADMIN_ID не найден в переменных окружения!")


# States для FSM (Finite State Machine)
class ContactAdminState(StatesGroup):
    waiting_for_message = State()


class AdminReplyState(StatesGroup):
    waiting_for_reply = State()


# Словарь для хранения активных диалогов (user_id -> admin_message_id)
active_conversations = {}


def load_faq_data():
    """Загружает FAQ данные из YAML файла"""
    try:
        faq_path = Path(__file__).parent / "faq.yaml"
        with open(faq_path, 'r', encoding='utf-8') as file:
            return yaml.safe_load(file)
    except FileNotFoundError:
        logger.error("Файл faq.yaml не найден!")
        return {}
    except yaml.YAMLError as e:
        logger.error(f"Ошибка при парсинге YAML: {e}")
        return {}
    except Exception as e:
        logger.error(f"Ошибка при загрузке FAQ: {e}")
        return {}

# Загружаем FAQ данные из YAML файла
FAQ_DATA = load_faq_data()

# Инициализация бота и диспетчера
bot = Bot(token=BOT_TOKEN)
storage = MemoryStorage()
dp = Dispatcher(storage=storage)


def get_main_keyboard():
    """Создает главную клавиатуру с FAQ опциями"""
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="ℹ️ О команде", callback_data="faq_about"),
            InlineKeyboardButton(text="⚙️ Технологии", callback_data="faq_stack")
        ],
        [
            InlineKeyboardButton(text="🚀 Особенности", callback_data="faq_features"),
            InlineKeyboardButton(text="� Безопасность", callback_data="faq_security")
        ],
        [
            InlineKeyboardButton(text="� Релиз", callback_data="faq_release"),
            InlineKeyboardButton(text="🧪 Тестирование", callback_data="faq_testing")
        ],
        [
            InlineKeyboardButton(text="👥 Вакансии", callback_data="faq_team"),
            InlineKeyboardButton(text="⏱️ Разработка", callback_data="faq_development")
        ],
        [
            InlineKeyboardButton(text="💬 Связаться с админом", callback_data="contact_admin")
        ]
    ])
    return keyboard


def get_back_keyboard():
    """Создает клавиатуру с кнопкой 'Назад'"""
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⬅️ Назад", callback_data="back_to_main")]
    ])
    return keyboard


@dp.message(Command("start"))
async def cmd_start(message: types.Message):
    """Обработчик команды /start"""
    welcome_text = """👋 Добро пожаловать в FAQ бот мессенджера Aspera!

🚀 Я помогу вам узнать всё о нашем инновационном мессенджере.
Выберите интересующую вас тему из меню ниже:"""
    
    await message.answer(
        welcome_text,
        reply_markup=get_main_keyboard()
    )


@dp.message(Command("help"))
async def cmd_help(message: types.Message):
    """Обработчик команды /help"""
    help_text = """🆘 Справка по боту Aspera

Доступные команды:
• /start - Главное меню
• /help - Эта справка
• /menu - Показать меню FAQ

Просто нажимайте на кнопки, чтобы узнать о мессенджере Aspera!"""
    
    # Дополнительная справка для админа
    if message.from_user.id == ADMIN_ID:
        help_text += """\n\n👑 Команды админа:
• /reply <user_id> - Ответить пользователю
• /dialogs - Показать активные диалоги"""
    
    await message.answer(help_text)


@dp.message(Command("menu"))
async def cmd_menu(message: types.Message):
    """Обработчик команды /menu"""
    await message.answer(
        "📋 Выберите раздел FAQ о мессенджере Aspera:",
        reply_markup=get_main_keyboard()
    )


@dp.callback_query(lambda c: c.data.startswith('faq_'))
async def process_faq_callback(callback_query: types.CallbackQuery):
    """Обработчик нажатий на кнопки FAQ"""
    await callback_query.answer()
    
    # Извлекаем ключ FAQ из callback_data
    faq_key = callback_query.data.replace('faq_', '')
    
    if faq_key in FAQ_DATA:
        faq_item = FAQ_DATA[faq_key]
        await callback_query.message.edit_text(
            f"{faq_item['title']}\n\n{faq_item['text']}",
            reply_markup=get_back_keyboard()
        )
    else:
        await callback_query.message.edit_text(
            "❌ Раздел не найден",
            reply_markup=get_back_keyboard()
        )


@dp.callback_query(lambda c: c.data == 'back_to_main')
async def process_back_callback(callback_query: types.CallbackQuery, state: FSMContext):
    """Обработчик кнопки 'Назад'"""
    await callback_query.answer()
    
    # Очищаем состояние при возврате в главное меню
    await state.clear()
    
    await callback_query.message.edit_text(
        "📋 Выберите раздел FAQ о мессенджере Aspera:",
        reply_markup=get_main_keyboard()
    )


@dp.callback_query(lambda c: c.data == 'contact_admin')
async def process_contact_admin(callback_query: types.CallbackQuery, state: FSMContext):
    """Обработчик кнопки 'Связаться с админом'"""
    await callback_query.answer()
    
    await callback_query.message.edit_text(
        "💬 Напишите ваше сообщение администратору:\n\n"
        "Опишите вашу проблему или вопрос максимально подробно. "
        "Администратор получит ваше сообщение и ответит вам.",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="❌ Отмена", callback_data="back_to_main")]
        ])
    )
    
    # Устанавливаем состояние ожидания сообщения
    await state.set_state(ContactAdminState.waiting_for_message)


@dp.message(ContactAdminState.waiting_for_message)
async def process_user_message_to_admin(message: types.Message, state: FSMContext):
    """Обработчик сообщения пользователя для админа"""
    user_id = message.from_user.id
    username = message.from_user.username or "Нет username"
    full_name = message.from_user.full_name or "Неизвестно"
    
    # Формируем сообщение для админа
    admin_message = f"""📩 Новое сообщение от пользователя:

👤 Пользователь: {full_name} (@{username})
🆔 ID: {user_id}
📝 Сообщение:

{message.text}

---
Для ответа используйте команду: /reply {user_id}"""
    
    try:
        # Отправляем сообщение админу
        admin_msg = await bot.send_message(ADMIN_ID, admin_message)
        
        # Сохраняем информацию о диалоге
        active_conversations[user_id] = {
            'admin_message_id': admin_msg.message_id,
            'user_message_id': message.message_id,
            'username': username,
            'full_name': full_name
        }
        
        # Подтверждаем пользователю
        await message.answer(
            "✅ Ваше сообщение отправлено администратору!\n\n"
            "Администратор получил ваше обращение и свяжется с вами в ближайшее время.",
            reply_markup=get_main_keyboard()
        )
        
        logger.info(f"Сообщение от пользователя {user_id} отправлено админу")
        
    except Exception as e:
        logger.error(f"Ошибка при отправке сообщения админу: {e}")
        await message.answer(
            "❌ Произошла ошибка при отправке сообщения администратору. "
            "Попробуйте позже или используйте другие способы связи.",
            reply_markup=get_main_keyboard()
        )
    
    # Очищаем состояние
    await state.clear()


@dp.message(Command("reply"))
async def cmd_reply(message: types.Message, state: FSMContext):
    """Команда для ответа админа пользователю"""
    if message.from_user.id != ADMIN_ID:
        await message.answer("❌ У вас нет прав для использования этой команды.")
        return
    
    # Извлекаем user_id из команды
    try:
        parts = message.text.split()
        if len(parts) < 2:
            await message.answer(
                "❌ Неверный формат команды.\n"
                "Используйте: /reply <user_id>"
            )
            return
        
        user_id = int(parts[1])
        
        # Проверяем, есть ли активный диалог с этим пользователем
        if user_id not in active_conversations:
            await message.answer(
                f"❌ Активный диалог с пользователем {user_id} не найден.\n"
                "Возможно, диалог уже завершен или пользователь еще не писал."
            )
            return
        
        # Сохраняем user_id в состоянии
        await state.update_data(target_user_id=user_id)
        await state.set_state(AdminReplyState.waiting_for_reply)
        
        user_info = active_conversations[user_id]
        await message.answer(
            f"💬 Отвечаем пользователю {user_info['full_name']} (@{user_info['username']})\n"
            f"ID: {user_id}\n\n"
            "Напишите ваш ответ:"
        )
        
    except ValueError:
        await message.answer(
            "❌ Неверный формат user_id.\n"
            "Используйте: /reply <user_id>"
        )
    except Exception as e:
        logger.error(f"Ошибка в команде reply: {e}")
        await message.answer("❌ Произошла ошибка при обработке команды.")


@dp.message(AdminReplyState.waiting_for_reply)
async def process_admin_reply(message: types.Message, state: FSMContext):
    """Обработчик ответа админа пользователю"""
    if message.from_user.id != ADMIN_ID:
        await message.answer("❌ У вас нет прав для использования этой функции.")
        return
    
    # Получаем данные из состояния
    data = await state.get_data()
    target_user_id = data.get('target_user_id')
    
    if not target_user_id:
        await message.answer("❌ Ошибка: не найден ID пользователя для ответа.")
        await state.clear()
        return
    
    try:
        # Отправляем ответ пользователю
        user_message = f"""📧 Ответ от администратора:

{message.text}

---
Если у вас есть дополнительные вопросы, вы можете снова связаться с администратором через меню."""
        
        await bot.send_message(
            target_user_id, 
            user_message,
            reply_markup=get_main_keyboard()
        )
        
        # Подтверждаем админу
        user_info = active_conversations.get(target_user_id, {})
        await message.answer(
            f"✅ Ответ отправлен пользователю {user_info.get('full_name', 'Unknown')} "
            f"(ID: {target_user_id})"
        )
        
        # Удаляем диалог из активных (по желанию)
        # active_conversations.pop(target_user_id, None)
        
        logger.info(f"Админ ответил пользователю {target_user_id}")
        
    except Exception as e:
        logger.error(f"Ошибка при отправке ответа пользователю {target_user_id}: {e}")
        await message.answer(
            f"❌ Ошибка при отправке ответа пользователю {target_user_id}.\n"
            f"Возможно, пользователь заблокировал бота."
        )
    
    # Очищаем состояние
    await state.clear()


@dp.message(Command("dialogs"))
async def cmd_dialogs(message: types.Message):
    """Команда для просмотра активных диалогов (только для админа)"""
    if message.from_user.id != ADMIN_ID:
        await message.answer("❌ У вас нет прав для использования этой команды.")
        return
    
    if not active_conversations:
        await message.answer("📭 Активных диалогов нет.")
        return
    
    dialogs_text = "📋 Активные диалоги:\n\n"
    for user_id, info in active_conversations.items():
        dialogs_text += f"👤 {info['full_name']} (@{info['username']})\n"
        dialogs_text += f"🆔 ID: {user_id}\n"
        dialogs_text += f"Для ответа: /reply {user_id}\n\n"
    
    await message.answer(dialogs_text)


@dp.message()
async def handle_unknown_message(message: types.Message, state: FSMContext):
    """Обработчик неизвестных сообщений"""
    # Если пользователь в состоянии - не обрабатываем как неизвестное сообщение
    current_state = await state.get_state()
    if current_state:
        return
    
    await message.answer(
        "🤔 Я вас не понимаю. Используйте меню или команды:\n"
        "• /start - Главное меню\n"
        "• /help - Справка\n"
        "• /menu - Меню FAQ",
        reply_markup=get_main_keyboard()
    )


async def main():
    """Главная функция запуска бота"""
    logger.info("Запуск FAQ бота...")
    
    try:
        # Запускаем polling
        await dp.start_polling(bot)
    except Exception as e:
        logger.error(f"Ошибка при запуске бота: {e}")
    finally:
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
