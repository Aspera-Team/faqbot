"""
Модуль для обработки сообщений пользователей и админских функций.
Управляет диалогами между пользователями и администраторами.
"""

import logging
from typing import Dict, Optional, Any
from aiogram import Bot
from aiogram.types import Message

from config_manager import ConfigManager
from keyboard_manager import KeyboardManager

logger = logging.getLogger(__name__)



class ConversationData:
    """Данные о диалоге пользователя с админом"""
    
    def __init__(self, user_id: int, username: str, full_name: str, 
                 admin_message_id: int, user_message_id: int):
        self.user_id = user_id
        self.username = username or "Нет username"
        self.full_name = full_name or "Неизвестно"
        self.admin_message_id = admin_message_id
        self.user_message_id = user_message_id
    
    def to_dict(self) -> Dict[str, Any]:
        """Преобразует данные диалога в словарь"""
        return {
            'user_id': self.user_id,
            'username': self.username,
            'full_name': self.full_name,
            'admin_message_id': self.admin_message_id,
            'user_message_id': self.user_message_id
        }


class MessageHandler:
    """Обработчик сообщений и админских функций"""
    
    def __init__(self, config_manager: ConfigManager, keyboard_manager: KeyboardManager):
        self.config = config_manager
        self.keyboard = keyboard_manager
        self.active_conversations: Dict[int, ConversationData] = {}
    
    async def send_user_message_to_chat(self, bot: Bot, chat_id: int,
                                       message: Message) -> Optional[ConversationData]:
        """Отправляет сообщение пользователя в указанный чат (группу или личный чат)"""
        try:
            user_id = message.from_user.id
            username = message.from_user.username
            full_name = message.from_user.full_name
            chat_id_from = message.chat.id
            chat_type = message.chat.type
            
            # Определяем тип чата
            chat_type_text = {
                'private': 'Личный чат',
                'group': 'Группа',
                'supergroup': 'Супергруппа',
                'channel': 'Канал'
            }.get(chat_type, chat_type)

            admin_message_text = self.config.get_admin_message(
                'user_message_template',
                full_name=full_name,
                username=username,
                user_id=user_id,
                chat_id=chat_id_from,
                chat_type=chat_type_text,
                message_text=message.text
            )
            
            # Отправляем сообщение в указанный чат
            admin_msg = await bot.send_message(
                chat_id,
                admin_message_text,
            )
            
            # Создаем и сохраняем данные диалога
            conversation = ConversationData(
                user_id=user_id,
                username=username,
                full_name=full_name,
                admin_message_id=admin_msg.message_id,
                user_message_id=message.message_id
            )
            
            self.active_conversations[user_id] = conversation
            
            logger.info(f"Сообщение от пользователя {user_id} отправлено в чат {chat_id}")
            return conversation
            
        except Exception as e:
            logger.error(f"Ошибка при отправке сообщения в чат {chat_id}: {e}")
            return None
    
    async def send_user_message_to_admins(self, bot: Bot, admin_ids: list[int], 
                                         message: Message) -> Optional[ConversationData]:
        """Отправляет сообщение пользователя всем админам"""
        try:
            user_id = message.from_user.id
            username = message.from_user.username
            full_name = message.from_user.full_name
            chat_id = message.chat.id
            chat_type = message.chat.type
            
            # Определяем тип чата
            chat_type_text = {
                'private': 'Личный чат',
                'group': 'Группа',
                'supergroup': 'Супергруппа',
                'channel': 'Канал'
            }.get(chat_type, chat_type)

            admin_message_text = self.config.get_admin_message(
                'user_message_template',
                full_name=full_name,
                username=username,
                user_id=user_id,
                chat_id=chat_id,
                chat_type=chat_type_text,
                message_text=message.text
            )
            
            # Отправляем сообщение всем админам
            conversation = None
            for admin_id in admin_ids:
                try:
                    admin_msg = await bot.send_message(
                        admin_id,
                        admin_message_text,
                    )
                    
                    # Создаем данные диалога только один раз
                    if not conversation:
                        conversation = ConversationData(
                            user_id=user_id,
                            username=username,
                            full_name=full_name,
                            admin_message_id=admin_msg.message_id,
                            user_message_id=message.message_id
                        )
                    
                    logger.info(f"Сообщение от пользователя {user_id} отправлено админу {admin_id}")
                except Exception as e:
                    logger.error(f"Ошибка при отправке сообщения админу {admin_id}: {e}")
            
            if conversation:
                self.active_conversations[user_id] = conversation
                logger.info(f"Сообщение от пользователя {user_id} отправлено всем админам")
                return conversation
            else:
                logger.error("Не удалось отправить сообщение ни одному админу")
                return None
            
        except Exception as e:
            logger.error(f"Ошибка при отправке сообщения админам: {e}")
            return None
    
    async def send_admin_reply_to_user(self, bot: Bot, target_user_id: int, 
                                     reply_text: str) -> bool:
        """Отправляет ответ админа пользователю"""
        try:
            # Формируем сообщение для пользователя
            # Escape reply_text from admin as well (admin-controlled but safe to escape)
            

            user_message_text = self.config.get_admin_message(
                'user_reply_template',
                reply_text=reply_text
            )
            
            # Отправляем ответ пользователю
            # Send as plain text to avoid entity parsing issues in user's messages
            # Send user-facing message as plain text (no entity parsing)
            await bot.send_message(
                target_user_id,
                user_message_text,
                reply_markup=self.keyboard.get_main_keyboard(),
                
            )
            
            logger.info(f"Админ ответил пользователю {target_user_id}")
            return True
            
        except Exception as e:
            logger.error(f"Ошибка при отправке ответа пользователю {target_user_id}: {e}")
            return False
    
    def get_conversation(self, user_id: int) -> Optional[ConversationData]:
        """Возвращает данные диалога по ID пользователя"""
        return self.active_conversations.get(user_id)
    
    def remove_conversation(self, user_id: int) -> bool:
        """Удаляет диалог из активных"""
        if user_id in self.active_conversations:
            del self.active_conversations[user_id]
            logger.info(f"Диалог с пользователем {user_id} завершен")
            return True
        return False
    
    def get_all_conversations(self) -> Dict[int, ConversationData]:
        """Возвращает все активные диалоги"""
        return self.active_conversations.copy()
    
    def format_conversations_list(self) -> str:
        """Форматирует список активных диалогов для админа"""
        if not self.active_conversations:
            return self.config.get_admin_message('no_active_dialogs')
        
        dialogs_text = self.config.get_admin_message('active_dialogs_header')
        
        for user_id, conversation in self.active_conversations.items():
            dialog_item = self.config.get_admin_message(
                'dialog_item',
                full_name=conversation.full_name,
                username=conversation.username,
                user_id=user_id
            )
            dialogs_text += dialog_item
        
        return dialogs_text
    
    def validate_admin_permissions(self, user_id: int, admin_ids: list[int]) -> bool:
        """Проверяет права администратора"""
        return user_id in admin_ids
    
    def parse_reply_command(self, command_text: str) -> Optional[int]:
        """Парсит команду /reply и возвращает user_id"""
        try:
            parts = command_text.split()
            if len(parts) < 2:
                return None
            
            user_id = int(parts[1])
            return user_id
            
        except (ValueError, IndexError):
            return None
    
    def get_conversation_stats(self) -> Dict[str, Any]:
        """Возвращает статистику по диалогам"""
        return {
            'total_conversations': len(self.active_conversations),
            'conversation_ids': list(self.active_conversations.keys()),
            'oldest_conversation': min(self.active_conversations.keys()) if self.active_conversations else None,
            'newest_conversation': max(self.active_conversations.keys()) if self.active_conversations else None
        }
    
    async def notify_admin_new_conversation(self, bot: Bot, admin_id: int, 
                                          user_data: ConversationData) -> None:
        """Уведомляет админа о новом диалоге (дополнительно)"""
        try:
            stats = self.get_conversation_stats()
            notification = f"🔔 Новый диалог!\n\n" \
                          f"Всего активных диалогов: {stats['total_conversations']}\n" \
                          f"От: {user_data.full_name} (@{user_data.username})"
            
            await bot.send_message(admin_id, notification)
            
        except Exception as e:
            logger.error(f"Ошибка при отправке уведомления админу: {e}")
    
    def cleanup_old_conversations(self, max_conversations: int = 50) -> int:
        """Очищает старые диалоги, если их слишком много"""
        if len(self.active_conversations) <= max_conversations:
            return 0
        
        # Сортируем по user_id (можно добавить timestamp для более точной сортировки)
        sorted_conversations = sorted(self.active_conversations.items())
        to_remove = len(self.active_conversations) - max_conversations
        
        removed_count = 0
        for user_id, _ in sorted_conversations[:to_remove]:
            del self.active_conversations[user_id]
            removed_count += 1
            logger.info(f"Удален старый диалог с пользователем {user_id}")
        
        return removed_count