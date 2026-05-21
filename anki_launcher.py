"""
Модуль для управления запуском Anki
"""

import os
import subprocess
import time
import socket
from typing import Optional


class AnkiLauncher:
    """Класс для запуска и проверки статуса Anki"""

    def __init__(self, anki_path: Optional[str] = None):
        self.anki_path = anki_path
        self.process = None

    def is_anki_running(self, host: str = "127.0.0.1", port: int = 8765) -> bool:
        """Проверяет, запущен ли AnkiConnect"""
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(1)
            result = sock.connect_ex((host, port))
            sock.close()
            return result == 0
        except Exception:
            return False

    def start_anki(self, wait_time: int = 5) -> bool:
        """Запускает Anki из указанного пути"""
        if not self.anki_path:
            print("⚠️ Путь к Anki не указан в конфигурации")
            return False

        if not os.path.exists(self.anki_path):
            print(f"❌ Anki не найден по пути: {self.anki_path}")
            print("   Проверь путь в config.json (секция 'anki_path')")
            return False

        print(f"🚀 Запускаю Anki: {self.anki_path}")

        try:
            # Запускаем Anki
            if os.name == 'nt':  # Windows
                self.process = subprocess.Popen([self.anki_path], shell=True)
            else:  # Linux/Mac
                self.process = subprocess.Popen([self.anki_path])

            print(f"   Ожидаю запуска AnkiConnect (до {wait_time} сек)...")

            # Ждем, пока AnkiConnect станет доступен
            for i in range(wait_time):
                time.sleep(1)
                if self.is_anki_running():
                    print(f"   ✓ AnkiConnect готов через {i + 1} сек")
                    return True
                print(f"   ... {i + 1}/{wait_time} сек")

            print("❌ AnkiConnect не ответил после запуска")
            return False

        except Exception as e:
            print(f"❌ Ошибка при запуске Anki: {e}")
            return False

    def ensure_anki_running(self, wait_time: int = 10) -> bool:
        """Убеждается, что Anki запущен, если нет - запускает"""
        if self.is_anki_running():
            print("✓ Anki уже запущен")
            return True

        print("⚠️ Anki не запущен")
        return self.start_anki(wait_time)