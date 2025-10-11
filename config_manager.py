"""
Упрощенный модуль для работы с конфигурацией бота.
Data-driven подход: все элементы генерируются из YAML структуры.
"""

import yaml
import json
import logging
from pathlib import Path
from typing import Dict, Optional, Any, List
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class FAQItem:
    """Элемент FAQ"""
    title: str
    text: str
    button_text: str


class ConfigManager:
    """Упрощенный менеджер конфигурации бота"""
    
    def __init__(self, config_path: str = "config.yaml", moderators_path: str = "moderators.json"):
        self.config_path = Path(config_path)
        self.moderators_path = Path(moderators_path)
        self._config: Dict[str, Any] = {}
        self._moderators_config: Dict[str, Any] = {}
        self.load_config()
        self.load_moderators_config()
    
    def load_config(self) -> None:
        """Загружает конфигурацию из YAML файла"""
        try:
            if not self.config_path.exists():
                raise FileNotFoundError(f"Конфигурационный файл не найден: {self.config_path}")
            
            with open(self.config_path, 'r', encoding='utf-8') as file:
                self._config = yaml.safe_load(file) or {}
                logger.info(f"Конфигурация загружена из {self.config_path}")
                
        except FileNotFoundError:
            logger.error(f"Файл конфигурации не найден: {self.config_path}")
            self._config = {}
        except yaml.YAMLError as e:
            logger.error(f"Ошибка при парсинге YAML: {e}")
            self._config = {}
        except Exception as e:
            logger.error(f"Ошибка при загрузке конфигурации: {e}")
            self._config = {}
    
    def get_bot_name(self) -> str:
        """Возвращает название бота"""
        return self._config.get('bot', {}).get('name', 'FAQ Бот')
    
    def get_message(self, key: str, **kwargs) -> str:
        """Возвращает сообщение по ключу с поддержкой форматирования"""
        messages = self._config.get('bot', {}).get('messages', {})
        message = messages.get(key, f"Сообщение '{key}' не найдено")
        
        if kwargs:
            try:
                return message.format(**kwargs)
            except KeyError as e:
                logger.warning(f"Ошибка форматирования сообщения '{key}': {e}")
                return message
        
        return message
    
    def get_admin_message(self, key: str, **kwargs) -> str:
        """Возвращает админское сообщение по ключу"""
        admin_messages = self._config.get('admin', {}).get('messages', {})
        message = admin_messages.get(key, f"Админское сообщение '{key}' не найдено")
        
        if kwargs:
            try:
                return message.format(**kwargs)
            except KeyError as e:
                logger.warning(f"Ошибка форматирования админского сообщения '{key}': {e}")
                return message
        
        return message
    
    def get_faq_items(self) -> Dict[str, FAQItem]:
        """Возвращает все FAQ элементы"""
        faq_data = self._config.get('faq', {})
        items = {}
        
        for key, item_data in faq_data.items():
            items[key] = FAQItem(
                title=item_data.get('title', ''),
                text=item_data.get('text', ''),
                button_text=item_data.get('button_text', item_data.get('title', ''))
            )
        
        return items
    
    def get_faq_item(self, key: str) -> Optional[FAQItem]:
        """Возвращает элемент FAQ по ключу"""
        faq_items = self.get_faq_items()
        return faq_items.get(key)
    
    def get_special_buttons(self) -> Dict[str, Any]:
        """Возвращает специальные кнопки (не FAQ)"""
        return self._config.get('special', {})
    
    def get_navigation_text(self, key: str) -> str:
        """Возвращает текст навигационных кнопок"""
        navigation = self._config.get('navigation', {})
        return navigation.get(key, f"Кнопка '{key}' не найдена")
    
    def reload_config(self) -> None:
        """Перезагружает конфигурацию"""
        logger.info("Перезагрузка конфигурации...")
        self.load_config()
    
    def load_moderators_config(self) -> None:
        """Загружает конфигурацию модераторов из JSON файла"""
        try:
            if not self.moderators_path.exists():
                # Создаем файл с пустой конфигурацией
                self._moderators_config = {"moderators": [], "moderator_groups": []}
                self.save_moderators_config()
                logger.info(f"Создан новый файл конфигурации модераторов: {self.moderators_path}")
                return
            
            with open(self.moderators_path, 'r', encoding='utf-8') as file:
                self._moderators_config = json.load(file)
                logger.info(f"Конфигурация модераторов загружена из {self.moderators_path}")
                
        except json.JSONDecodeError as e:
            logger.error(f"Ошибка при парсинге JSON: {e}")
            self._moderators_config = {"moderators": [], "moderator_groups": []}
        except Exception as e:
            logger.error(f"Ошибка при загрузке конфигурации модераторов: {e}")
            self._moderators_config = {"moderators": [], "moderator_groups": []}
    
    def save_moderators_config(self) -> bool:
        """Сохраняет конфигурацию модераторов в JSON файл"""
        try:
            with open(self.moderators_path, 'w', encoding='utf-8') as file:
                json.dump(self._moderators_config, file, indent=2, ensure_ascii=False)
            logger.info(f"Конфигурация модераторов сохранена в {self.moderators_path}")
            return True
        except Exception as e:
            logger.error(f"Ошибка при сохранении конфигурации модераторов: {e}")
            return False
    
    def get_moderators(self) -> List[int]:
        """Возвращает список ID модераторов"""
        return self._moderators_config.get('moderators', [])
    
    def get_moderator_groups(self) -> List[int]:
        """Возвращает список ID групп-модераторов"""
        return self._moderators_config.get('moderator_groups', [])
    
    def add_moderator(self, user_id: int) -> bool:
        """Добавляет модератора"""
        moderators = self._moderators_config.get('moderators', [])
        if user_id not in moderators:
            moderators.append(user_id)
            self._moderators_config['moderators'] = moderators
            return self.save_moderators_config()
        return False
    
    def remove_moderator(self, user_id: int) -> bool:
        """Удаляет модератора"""
        moderators = self._moderators_config.get('moderators', [])
        if user_id in moderators:
            moderators.remove(user_id)
            self._moderators_config['moderators'] = moderators
            return self.save_moderators_config()
        return False
    
    def add_moderator_group(self, group_id: int) -> bool:
        """Добавляет группу-модератор"""
        groups = self._moderators_config.get('moderator_groups', [])
        if group_id not in groups:
            groups.append(group_id)
            self._moderators_config['moderator_groups'] = groups
            return self.save_moderators_config()
        return False
    
    def remove_moderator_group(self, group_id: int) -> bool:
        """Удаляет группу-модератор"""
        groups = self._moderators_config.get('moderator_groups', [])
        if group_id in groups:
            groups.remove(group_id)
            self._moderators_config['moderator_groups'] = groups
            return self.save_moderators_config()
        return False
    
    def is_moderator(self, user_id: int, chat_id: int = None) -> bool:
        """Проверяет, является ли пользователь модератором"""
        # Проверяем прямое модераторство
        if user_id in self.get_moderators():
            return True
        
        # Проверяем, находится ли пользователь в группе-модераторе
        if chat_id and chat_id in self.get_moderator_groups():
            return True
        
        return False