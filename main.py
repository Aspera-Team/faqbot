"""
Упрощенный FAQ бот для мессенджера Aspera.
Версия 2.1 - data-driven подход с автогенерацией клавиатуры из FAQ.

Особенности:
- Автоматическая генерация клавиатуры из FAQ секций
- Упрощенная архитектура без legacy кода
- Простая реализация без усложнений
"""

import os
import asyncio
import logging
from aiogram import Bot, Dispatcher, types
from aiogram.enums.parse_mode import ParseMode
from aiogram.client.default import DefaultBotProperties
from aiogram.filters import Command
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.context import FSMContext
from dotenv import load_dotenv

# Импортируем наши модули
from config_manager import ConfigManager
from keyboard_manager import KeyboardManager
from message_handler import MessageHandler

# Загружаем переменные окружения
load_dotenv()

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Получаем токен бота и админов из переменных окружения
BOT_TOKEN = os.getenv('BOT_TOKEN')
ADMIN_IDS_STR = os.getenv('ADMIN_IDS', '')
ADMIN_CHAT_ID_STR = os.getenv('ADMIN_CHAT_ID', '')

if not BOT_TOKEN:
    raise ValueError("BOT_TOKEN не найден в переменных окружения!")

if not ADMIN_IDS_STR:
    raise ValueError("ADMIN_IDS не найден в переменных окружения!")

# Парсим список ID админов
try:
    ADMIN_IDS = [int(admin_id.strip()) for admin_id in ADMIN_IDS_STR.split(',') if admin_id.strip()]
    if not ADMIN_IDS:
        raise ValueError("Список ADMIN_IDS пуст!")
except ValueError as e:
    raise ValueError(f"Ошибка при парсинге ADMIN_IDS: {e}")

# Парсим ADMIN_CHAT_ID (опционально)
ADMIN_CHAT_ID = None
if ADMIN_CHAT_ID_STR:
    try:
        ADMIN_CHAT_ID = int(ADMIN_CHAT_ID_STR.strip())
        logger.info(f"Сообщения от пользователей будут отправляться в чат: {ADMIN_CHAT_ID}")
    except ValueError:
        logger.warning(f"Неверный формат ADMIN_CHAT_ID: {ADMIN_CHAT_ID_STR}. Сообщения будут отправляться админам напрямую.")
else:
    logger.info("ADMIN_CHAT_ID не указан. Сообщения будут отправляться админам напрямую.")


# States для FSM
class ContactAdminState(StatesGroup):
    waiting_for_message = State()


class AdminReplyState(StatesGroup):
    waiting_for_reply = State()


class AsperaBot:
    """Упрощенный FAQ бот Aspera"""
    
    def __init__(self, token: str, admin_ids: list[int], admin_chat_id: int = None):
        self.token = token
        self.admin_ids = admin_ids
        self.admin_chat_id = admin_chat_id
        
        # Инициализируем менеджеры
        self.config = ConfigManager()
        self.keyboard = KeyboardManager(self.config)
        self.message_handler = MessageHandler(self.config, self.keyboard)
        # Инициализируем бот и диспетчер
        # Устанавливаем Markdown как глобальный парсер по умолчанию для всех сообщений бота
        default_props = DefaultBotProperties(parse_mode=ParseMode.HTML)
        self.bot = Bot(token=self.token, default=default_props)
        self.dp = Dispatcher(storage=MemoryStorage())

        # Регистрируем обработчики
        self._register_handlers()

        logger.info(f"Бот {self.config.get_bot_name()} готов к работе")
    
    def _register_handlers(self):
        """Регистрирует обработчики"""
        # Команды
        self.dp.message(Command("start"))(self.cmd_start)
        self.dp.message(Command("help"))(self.cmd_help)
        self.dp.message(Command("menu"))(self.cmd_menu)
        self.dp.message(Command("whoami"))(self.cmd_whoami)
        self.dp.message(Command("reply"))(self.cmd_reply)
        self.dp.message(Command("dialogs"))(self.cmd_dialogs)
        self.dp.message(Command("add_moderator"))(self.cmd_add_moderator)
        self.dp.message(Command("add_group"))(self.cmd_add_group)
        
        # Callback обработчики
        self.dp.callback_query(lambda c: c.data.startswith('faq_'))(self.process_faq_callback)
        self.dp.callback_query(lambda c: c.data == 'back_to_main')(self.process_back_callback)
        self.dp.callback_query(lambda c: c.data == 'contact_admin')(self.process_contact_admin)
        
        # Состояния
        self.dp.message(ContactAdminState.waiting_for_message)(self.process_user_message_to_admin)
        self.dp.message(AdminReplyState.waiting_for_reply)(self.process_admin_reply)
        
        # Неизвестные сообщения
        self.dp.message()(self.handle_unknown_message)
    
    async def cmd_start(self, message: types.Message):
        """Обработчик команды /start"""
        welcome_text = self.config.get_message('welcome')
        await message.answer(welcome_text, reply_markup=self.keyboard.get_main_keyboard())
        logger.info(f"Пользователь {message.from_user.id} запустил бота")
    
    async def cmd_help(self, message: types.Message):
        """Обработчик команды /help"""
        help_text = self.config.get_message('help')
        if message.from_user.id in self.admin_ids:
            help_text += self.config.get_message('help_admin')
        await message.answer(help_text)
    
    async def cmd_menu(self, message: types.Message):
        """Обработчик команды /menu"""
        menu_text = self.config.get_message('menu')
        await message.answer(menu_text, reply_markup=self.keyboard.get_main_keyboard())
    
    async def cmd_whoami(self, message: types.Message):
        """Обработчик команды /whoami - показывает информацию о пользователе и чате"""
        user_id = message.from_user.id
        username = message.from_user.username or "Нет username"
        full_name = message.from_user.full_name or "Неизвестно"
        chat_id = message.chat.id
        chat_type = message.chat.type
        
        # Определяем тип чата
        chat_type_text = {
            'private': 'Личный чат',
            'group': 'Группа',
            'supergroup': 'Супергруппа',
            'channel': 'Канал'
        }.get(chat_type, chat_type)
        
        # Проверяем, является ли пользователь админом
        is_admin = user_id in self.admin_ids
        admin_status = "✅ Да" if is_admin else "❌ Нет"
        
        whoami_text = self.config.get_message(
            'whoami',
            full_name=full_name,
            username=username,
            user_id=user_id,
            chat_id=chat_id,
            chat_type=chat_type_text,
            admin_status=admin_status
        )
        
        await message.answer(whoami_text)
    
    async def cmd_reply(self, message: types.Message, state: FSMContext):
        """Команда для ответа админа/модератора пользователю"""
        # Проверяем права: админ или модератор
        is_admin = message.from_user.id in self.admin_ids
        is_moderator = self.config.is_moderator(message.from_user.id, message.chat.id)
        
        if not is_admin and not is_moderator:
            await message.answer(self.config.get_admin_message('permission_denied'))
            return
        
        user_id = self.message_handler.parse_reply_command(message.text)
        if not user_id:
            await message.answer(self.config.get_admin_message('invalid_command_format'))
            return
        
        conversation = self.message_handler.get_conversation(user_id)
        if not conversation:
            await message.answer(self.config.get_admin_message('dialog_not_found', user_id=user_id))
            return
        
        await state.update_data(target_user_id=user_id)
        await state.set_state(AdminReplyState.waiting_for_reply)
        
        reply_prompt = self.config.get_admin_message(
            'reply_prompt',
            full_name=conversation.full_name,
            username=conversation.username,
            user_id=user_id
        )
        await message.answer(reply_prompt)
    
    async def cmd_dialogs(self, message: types.Message):
        """Команда для просмотра активных диалогов"""
        if message.from_user.id not in self.admin_ids:
            await message.answer(self.config.get_admin_message('permission_denied'))
            return
        
        dialogs_text = self.message_handler.format_conversations_list()
        await message.answer(dialogs_text)
    
    async def cmd_add_moderator(self, message: types.Message):
        """Команда для добавления модератора"""
        # Проверяем права администратора
        if message.from_user.id not in self.admin_ids:
            await message.answer("❌ У вас нет прав для выполнения этой команды.")
            return
        
        # Парсим команду
        parts = message.text.split()
        if len(parts) < 2:
            await message.answer("❌ Использование: /add_moderator <USER_ID>\n\nПример: /add_moderator 123456789")
            return
        
        try:
            user_id = int(parts[1])
        except ValueError:
            await message.answer("❌ Некорректный USER_ID. Должно быть целое число.")
            return
        
        # Проверяем, не является ли пользователь уже модератором
        if user_id in self.config.get_moderators():
            await message.answer(f"ℹ️ Пользователь {user_id} уже является модератором.")
            return
        
        # Добавляем модератора
        if self.config.add_moderator(user_id):
            await message.answer(f"✅ Пользователь {user_id} добавлен в список модераторов.\n\n"
                               f"Модератор может отвечать на запросы пользователей, но не имеет прав на управление конфигом.")
            logger.info(f"Администратор {message.from_user.id} добавил модератора {user_id}")
        else:
            await message.answer("❌ Ошибка при добавлении модератора.")
    
    async def cmd_add_group(self, message: types.Message):
        """Команда для добавления группы-модератора"""
        # Проверяем права администратора
        if message.from_user.id not in self.admin_ids:
            await message.answer("❌ У вас нет прав для выполнения этой команды.")
            return
        
        # Проверяем, что команда используется в группе
        if message.chat.type not in ['group', 'supergroup']:
            await message.answer("❌ Эта команда работает только в группах.\n\n"
                               "Добавьте бота в группу и выполните команду там.")
            return
        
        group_id = message.chat.id
        
        # Проверяем, не является ли группа уже группой-модератором
        if group_id in self.config.get_moderator_groups():
            await message.answer(f"ℹ️ Эта группа уже является группой-модератором.")
            return
        
        # Добавляем группу
        if self.config.add_moderator_group(group_id):
            await message.answer(f"✅ Группа добавлена в список групп-модераторов.\n\n"
                               f"Все участники этой группы теперь могут отвечать на запросы пользователей.")
            logger.info(f"Администратор {message.from_user.id} добавил группу-модератор {group_id}")
        else:
            await message.answer("❌ Ошибка при добавлении группы.")
    
    async def process_faq_callback(self, callback_query: types.CallbackQuery):
        """Обработчик нажатий на кнопки FAQ"""
        await callback_query.answer()
        
        faq_key = callback_query.data.replace('faq_', '')
        faq_item = self.config.get_faq_item(faq_key)
        
        if faq_item:
            await callback_query.message.edit_text(
                f"{faq_item.title}\n\n{faq_item.text}",
                reply_markup=self.keyboard.get_back_keyboard()
            )
        else:
            await callback_query.message.edit_text(
                self.config.get_message('section_not_found'),
                reply_markup=self.keyboard.get_back_keyboard()
            )
    
    async def process_back_callback(self, callback_query: types.CallbackQuery, state: FSMContext):
        """Обработчик кнопки 'Назад'"""
        await callback_query.answer()
        await state.clear()
        
        menu_text = self.config.get_message('menu')
        await callback_query.message.edit_text(
            menu_text,
            reply_markup=self.keyboard.get_main_keyboard()
        )
    
    async def process_contact_admin(self, callback_query: types.CallbackQuery, state: FSMContext):
        """Обработчик кнопки 'Связаться с админом'"""
        await callback_query.answer()
        
        contact_prompt = self.config.get_message('contact_admin_prompt')
        await callback_query.message.edit_text(
            contact_prompt,
            reply_markup=self.keyboard.get_contact_keyboard()
        )
        await state.set_state(ContactAdminState.waiting_for_message)
    
    async def process_user_message_to_admin(self, message: types.Message, state: FSMContext):
        """Обработчик сообщения пользователя для админа"""
        # Отправляем сообщение в админский чат или всем админам
        if self.admin_chat_id:
            conversation = await self.message_handler.send_user_message_to_chat(
                self.bot, self.admin_chat_id, message
            )
        else:
            conversation = await self.message_handler.send_user_message_to_admins(
                self.bot, self.admin_ids, message
            )
        
        if conversation:
            confirmation_text = self.config.get_message('message_sent_confirmation')
        else:
            confirmation_text = self.config.get_message('message_send_error')
            
        await message.answer(confirmation_text, reply_markup=self.keyboard.get_main_keyboard())
        await state.clear()
    
    async def process_admin_reply(self, message: types.Message, state: FSMContext):
        """Обработчик ответа админа/модератора пользователю"""
        # Проверяем права: админ или модератор
        is_admin = message.from_user.id in self.admin_ids
        is_moderator = self.config.is_moderator(message.from_user.id, message.chat.id)
        
        if not is_admin and not is_moderator:
            await message.answer(self.config.get_admin_message('permission_denied'))
            return
        
        data = await state.get_data()
        target_user_id = data.get('target_user_id')
        
        if not target_user_id:
            await message.answer("❌ Ошибка: не найден ID пользователя для ответа.")
            await state.clear()
            return
        
        success = await self.message_handler.send_admin_reply_to_user(
            self.bot, target_user_id, message.text
        )
        
        if success:
            conversation = self.message_handler.get_conversation(target_user_id)
            confirmation = self.config.get_admin_message(
                'reply_sent',
                full_name=conversation.full_name if conversation else "Пользователь",
                user_id=target_user_id
            )
        else:
            confirmation = self.config.get_admin_message('send_error', user_id=target_user_id)
            
        await message.answer(confirmation)
        await state.clear()
    
    async def handle_unknown_message(self, message: types.Message, state: FSMContext):
        """Обработчик неизвестных сообщений"""
        current_state = await state.get_state()
        if current_state:
            return
        
        # В группах не отвечаем на неизвестные сообщения
        if message.chat.type in ['group', 'supergroup']:
            logger.info(f"Игнорируем сообщение в группе {message.chat.id} от пользователя {message.from_user.id}")
            return
        
        # В личных чатах отправляем сообщение "я вас не понимаю"
        unknown_text = self.config.get_message('unknown')
        await message.answer(unknown_text, reply_markup=self.keyboard.get_main_keyboard())
        
        logger.info(f"Пользователь {message.from_user.id} отправил неизвестную команду: {message.text}")
    
    async def start_polling(self):
        """Запускает бота"""
        logger.info(f"Запуск {self.config.get_bot_name()}...")
        await self.dp.start_polling(self.bot)


async def main():
    """Главная функция запуска бота"""
    try:
        bot = AsperaBot(BOT_TOKEN, ADMIN_IDS, ADMIN_CHAT_ID)
        await bot.start_polling()
    except KeyboardInterrupt:
        logger.info("Бот остановлен")
    except Exception as e:
        logger.error(f"Ошибка: {e}")


if __name__ == "__main__":
    asyncio.run(main())
