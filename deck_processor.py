"""
Модуль для обработки одной колоды Anki
"""

import re
import time
from typing import Dict, Any, Set, Tuple, List

from anki_connect import AnkiConnect
from audio_utils import tts_bytes, save_media, generate_audio_filename


class DeckProcessor:
    """Обработчик одной колоды Anki"""

    def __init__(self, anki: AnkiConnect, deck_config: Dict[str, Any]):
        self.anki = anki
        self.config = deck_config
        self.processed_models: Set[str] = set()

        # Статистика по всем источникам
        self.total_stats = {
            "added": 0,
            "skipped_exist": 0,
            "skipped_empty": 0,
            "failed": 0
        }

    @property
    def deck_name(self) -> str:
        return self.config["name"]

    @property
    def sources(self) -> List[Dict[str, Any]]:
        return self.config["sources"]

    @property
    def lang(self) -> str:
        return self.config["lang"]

    @property
    def tts_slow(self) -> bool:
        return self.config["tts_slow"]

    @property
    def sleep_sec(self) -> float:
        return self.config["sleep_sec"]

    def print_header(self) -> None:
        """Выводит заголовок с информацией о колоде"""
        sources_info = "\n".join([f"    {i+1}. {s['source_field']} → {s['audio_field']}"
                                   for i, s in enumerate(self.sources)])

        print(f"""
{'='*60}
Обработка колоды: {self.deck_name}
  язык: {self.lang}
  медленная речь: {self.tts_slow}
  пауза: {self.sleep_sec} сек
  источники:
{sources_info}
{'='*60}
""")

    def print_stats(self) -> None:
        """Выводит статистику обработки колоды"""
        print(f"""
Итог для колоды '{self.deck_name}':
  добавлено: {self.total_stats['added']}
  пропущено (уже было): {self.total_stats['skipped_exist']}
  пропущено (пустые/нет поля): {self.total_stats['skipped_empty']}
  ошибок: {self.total_stats['failed']}
""")

    def ensure_audio_field_for_model(self, model_name: str, audio_field: str, create_if_missing: bool) -> bool:
        """Проверяет наличие аудио поля у модели, добавляет если нужно"""
        cache_key = f"{model_name}|{audio_field}"

        if cache_key in self.processed_models:
            return True

        try:
            field_names = self.anki.model_field_names(model_name)
            if audio_field in field_names:
                print(f"  поле '{audio_field}' уже есть в модели '{model_name}'")
                self.processed_models.add(cache_key)
                return True

            if not create_if_missing:
                raise RuntimeError(f"Поле '{audio_field}' отсутствует в модели '{model_name}'")

            print(f"  добавляю поле '{audio_field}' в модель '{model_name}'")
            self.anki.model_field_add(model_name, audio_field)
            self.processed_models.add(cache_key)
            return True

        except Exception as e:
            print(f"  ошибка при работе с полем '{audio_field}': {e}")
            return False

    def extract_text_from_field(self, fields: Dict, field_name: str) -> Tuple[str, str]:
        """Извлекает и очищает текст из поля заметки"""
        raw_html = fields.get(field_name, {}).get("value", "")
        text = re.sub(r'<[^>]+>', '', raw_html).strip()
        return text, raw_html

    def has_audio_already(self, field_value: str) -> bool:
        """Проверяет, есть ли уже аудио в поле"""
        return "[sound:" in field_value

    def generate_and_save_audio(self, text: str, note: Dict, audio_field: str) -> None:
        """Генерирует аудио и обновляет заметку"""
        print(f"  TTS: генерирую озвучку для '{text[:50]}...'")
        audio = tts_bytes(text, self.lang, self.tts_slow)
        print(f"  TTS: готово, байт: {len(audio)}")

        filename = generate_audio_filename(text)
        save_media(self.anki, filename, audio)

        sound_tag = f"[sound:{filename}]"

        print(f"  обновляю поле '{audio_field}' тегом {sound_tag}")
        self.anki.update_note_fields(note["noteId"], {audio_field: sound_tag})

    def process_source_for_note(self, note: Dict, source: Dict[str, Any], index: int, total: int) -> Dict[str, int]:
        """Обрабатывает один источник для одной заметки"""
        stats = {"added": 0, "skipped_exist": 0, "skipped_empty": 0, "failed": 0}

        source_field = source["source_field"]
        audio_field = source["audio_field"]
        create_if_missing = source.get("create_field_if_missing", True)

        model = note["modelName"]
        fields = note["fields"]

        # Извлекаем текст для озвучки
        text, _ = self.extract_text_from_field(fields, source_field)

        if not text:
            print(f"    источник {source_field} → {audio_field}: текст пуст")
            stats["skipped_empty"] += 1
            return stats

        # Проверяем, есть ли уже аудио
        current_audio_val = fields.get(audio_field, {}).get("value", "")
        if self.has_audio_already(current_audio_val):
            print(f"    источник {source_field} → {audio_field}: аудио уже есть")
            stats["skipped_exist"] += 1
            return stats

        # Проверяем и создаем поле если нужно
        if not self.ensure_audio_field_for_model(model, audio_field, create_if_missing):
            stats["failed"] += 1
            return stats

        # Генерируем и сохраняем аудио
        try:
            self.generate_and_save_audio(text, note, audio_field)
            stats["added"] += 1
            time.sleep(self.sleep_sec)
        except Exception as e:
            stats["failed"] += 1
            print(f"    ошибка: {e}")

        return stats

    def process_single_note(self, note: Dict, note_index: int, total_notes: int) -> None:
        """Обрабатывает одну заметку для всех источников"""
        nid = note.get("noteId")
        print(f"\n[{note_index}/{total_notes}] noteId={nid}")

        for source_index, source in enumerate(self.sources, 1):
            print(f"  источник {source_index}/{len(self.sources)}:")
            stats = self.process_source_for_note(note, source, source_index, len(self.sources))

            # Обновляем общую статистику
            for key in self.total_stats:
                self.total_stats[key] += stats[key]

    def run(self) -> None:
        """Запускает обработку колоды"""
        self.print_header()

        # Находим все заметки колоды
        print("Ищу заметки в колоде...")
        note_ids = self.anki.find_notes(query=f'deck:"{self.deck_name}"')
        if not note_ids:
            print("Заметок не найдено. Пропускаем колоду.")
            return

        print(f"Найдено заметок: {len(note_ids)}")
        print("Загружаю информацию о заметках...")
        notes = self.anki.notes_info(note_ids)

        # Обрабатываем каждую заметку
        total = len(notes)
        for i, note in enumerate(notes, 1):
            self.process_single_note(note, i, total)

        self.print_stats()