# auth_storage.py
import os
import json
import base64
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC


class AuthStorage:
    def __init__(self):
        self.app_name = "SeaBattle"
        self.config_dir = os.path.join(os.path.expanduser("~"), f".{self.app_name}")
        self.token_file = os.path.join(self.config_dir, "auth.json")
        self.key_file = os.path.join(self.config_dir, "key.bin")
        self._ensure_dir()

    def _ensure_dir(self):
        """Создаёт папку для хранения данных, если её нет"""
        if not os.path.exists(self.config_dir):
            os.makedirs(self.config_dir)

    def _get_or_create_key(self):
        """Получает или создаёт ключ шифрования"""
        if os.path.exists(self.key_file):
            with open(self.key_file, 'rb') as f:
                return f.read()
        else:
            # Генерируем новый ключ
            key = Fernet.generate_key()
            with open(self.key_file, 'wb') as f:
                f.write(key)
            return key

    def save_auth(self, token, user_id, username):
        """Сохраняет данные авторизации"""
        try:
            key = self._get_or_create_key()
            cipher = Fernet(key)

            data = {
                'token': token,
                'user_id': user_id,
                'username': username
            }

            json_str = json.dumps(data)
            encrypted = cipher.encrypt(json_str.encode())

            with open(self.token_file, 'wb') as f:
                f.write(encrypted)
            return True
        except Exception as e:
            print(f"Ошибка сохранения авторизации: {e}")
            return False

    def load_auth(self):
        """Загружает сохранённые данные авторизации"""
        try:
            if not os.path.exists(self.token_file):
                return None

            key = self._get_or_create_key()
            cipher = Fernet(key)

            with open(self.token_file, 'rb') as f:
                encrypted = f.read()

            decrypted = cipher.decrypt(encrypted)
            data = json.loads(decrypted.decode())

            return data
        except Exception as e:
            print(f"Ошибка загрузки авторизации: {e}")
            return None

    def clear_auth(self):
        """Удаляет сохранённые данные"""
        try:
            if os.path.exists(self.token_file):
                os.remove(self.token_file)
            return True
        except Exception as e:
            print(f"Ошибка удаления авторизации: {e}")
            return False