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

# Получаем токен бота и админа из переменных окружения
BOT_TOKEN = os.getenv('BOT_TOKEN')
ADMIN_ID = int(os.getenv('ADMIN_ID', 0))

if not BOT_TOKEN:
    raise ValueError("BOT_TOKEN не найден в переменных окружения!")

if not ADMIN_ID:
    raise ValueError("ADMIN_ID не найден в переменных окружения!")


# States для FSM
class ContactAdminState(StatesGroup):
    waiting_for_message = State()


class AdminReplyState(StatesGroup):
    waiting_for_reply = State()


class AsperaBot:
    """Упрощенный FAQ бот Aspera"""
    
    def __init__(self, token: str, admin_id: int):
        self.token = token
        self.admin_id = admin_id
        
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
        self.dp.message(Command("reply"))(self.cmd_reply)
        self.dp.message(Command("dialogs"))(self.cmd_dialogs)
        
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
        if message.from_user.id == self.admin_id:
            help_text += self.config.get_message('help_admin')
        await message.answer(help_text)
    
    async def cmd_menu(self, message: types.Message):
        """Обработчик команды /menu"""
        menu_text = self.config.get_message('menu')
        await message.answer(menu_text, reply_markup=self.keyboard.get_main_keyboard())
    
    async def cmd_reply(self, message: types.Message, state: FSMContext):
        """Команда для ответа админа пользователю"""
        if message.from_user.id != self.admin_id:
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
        if message.from_user.id != self.admin_id:
            await message.answer(self.config.get_admin_message('permission_denied'))
            return
        
        dialogs_text = self.message_handler.format_conversations_list()
        await message.answer(dialogs_text)
    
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
        conversation = await self.message_handler.send_user_message_to_admin(
            self.bot, self.admin_id, message
        )
        
        if conversation:
            confirmation_text = self.config.get_message('message_sent_confirmation')
        else:
            confirmation_text = self.config.get_message('message_send_error')
            
        await message.answer(confirmation_text, reply_markup=self.keyboard.get_main_keyboard())
        await state.clear()
    
    async def process_admin_reply(self, message: types.Message, state: FSMContext):
        """Обработчик ответа админа пользователю"""
        if message.from_user.id != self.admin_id:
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
        bot = AsperaBot(BOT_TOKEN, ADMIN_ID)
        await bot.start_polling()
    except KeyboardInterrupt:
        logger.info("Бот остановлен")
    except Exception as e:
        logger.error(f"Ошибка: {e}")


if __name__ == "__main__":
    asyncio.run(main())
