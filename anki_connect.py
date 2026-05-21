"""
Модуль для работы с Anki через AnkiConnect API
"""

import base64
import requests
from typing import Any, Dict, List, Optional

ANKI_URL = "http://127.0.0.1:8765"


class AnkiConnectError(Exception):
    """Исключение для ошибок AnkiConnect"""
    pass


class AnkiConnect:
    """Клиент для работы с AnkiConnect API"""

    def __init__(self, url: str = ANKI_URL):
        self.url = url
        self.version = 6

    def _request(self, action: str, **params) -> Any:
        """Выполнить запрос к AnkiConnect"""
        payload = {
            "action": action,
            "version": self.version,
            "params": params
        }

        try:
            response = requests.post(self.url, json=payload, timeout=30)
            response.raise_for_status()
            result = response.json()

            if result.get("error"):
                raise AnkiConnectError(f"{action}: {result['error']}")

            return result.get("result")

        except requests.exceptions.RequestException as e:
            raise AnkiConnectError(f"Ошибка соединения с AnkiConnect: {e}")

    def find_notes(self, query: str) -> List[int]:
        """Найти заметки по запросу"""
        return self._request("findNotes", query=query)

    def notes_info(self, notes: List[int]) -> List[Dict]:
        """Получить информацию о заметках"""
        return self._request("notesInfo", notes=notes)

    def model_field_names(self, model_name: str) -> List[str]:
        """Получить список полей модели"""
        return self._request("modelFieldNames", modelName=model_name)

    def model_field_add(self, model_name: str, field_name: str) -> Dict:
        """Добавить поле в модель"""
        return self._request("modelFieldAdd", modelName=model_name, fieldName=field_name)

    def store_media_file(self, filename: str, data: bytes) -> None:
        """Сохранить медиафайл в collection.media"""
        b64_data = base64.b64encode(data).decode("ascii")
        self._request("storeMediaFile", filename=filename, data=b64_data)

    def update_note_fields(self, note_id: int, fields: Dict[str, str]) -> None:
        """Обновить поля заметки"""
        self._request("updateNoteFields", note={"id": note_id, "fields": fields})