# pip install requests gTTS
# Запусти Anki, затем этот скрипт.

import base64
import hashlib
import io
import re
import time
from typing import Dict, Any

import requests
from gtts import gTTS

ANKI_URL = "http://127.0.0.1:8765"

# Настрой под себя
DECK_NAME = '[manga] I Decided to Fake a Marriage'     # имя колоды
SOURCE_FIELD = 'Японский'              # поле, из которого брать текст для озвучки
AUDIO_FIELD = 'Гугл'              # поле, куда писать [sound:...]
LANG = 'ja'                        # язык TTS, напр. 'ja', 'en', 'ru'
CREATE_FIELD_IF_MISSING = True     # пытаться добавить новое поле в тип заметки
SLEEP_SEC = 0.5                    # пауза между запросами, чтобы не спамить TTS

# Если хочешь официальное облачное TTS, замени функцию tts_bytes() на провайдера GCP/Azure/Polly.
def tts_bytes(text: str, lang: str) -> bytes:
    buf = io.BytesIO()
    gTTS(text=text, lang=lang).write_to_fp(buf)
    return buf.getvalue()

def ac(action: str, **params) -> Any:
    r = requests.post(ANKI_URL, json={"action": action, "version": 6, "params": params}, timeout=30)
    r.raise_for_status()
    j = r.json()
    if j.get("error"):
        raise RuntimeError(f"AnkiConnect error: {j['error']}")
    return j.get("result")

def sanitize_filename(s: str) -> str:
    s = re.sub(r'<[^>]+>', '', s).strip()
    s = re.sub(r'[\\/*?:"<>|]', '_', s)
    if not s:
        s = "audio"
    return s[:64]

def ensure_audio_field(model_name: str) -> None:
    """Проверяем, что у типа заметки есть AUDIO_FIELD, пытаемся добавить при необходимости."""
    field_names = ac("modelFieldNames", modelName=model_name)
    if AUDIO_FIELD in field_names:
        return
    if not CREATE_FIELD_IF_MISSING:
        raise RuntimeError(f"Поле '{AUDIO_FIELD}' отсутствует в модели '{model_name}'. Создай поле вручную.")
    # Пробуем добавить поле через API новых версий AnkiConnect.
    # В некоторых сборках метод называется modelFieldAdd.
    try:
        ac("modelFieldAdd", modelName=model_name, fieldName=AUDIO_FIELD)
    except Exception as e:
        raise RuntimeError(
            f"Не удалось автоматически добавить поле '{AUDIO_FIELD}' в модель '{model_name}'. "
            f"Добавь его в GUI или обнови AnkiConnect. Оригинальная ошибка: {e}"
        )

def save_media(filename: str, data: bytes) -> None:
    # AnkiConnect принимает base64 строку в 'data' и кладёт файл в collection.media
    ac("storeMediaFile", filename=filename, data=base64.b64encode(data).decode("ascii"))

def main():
    # Находим все заметки колоды
    note_ids = ac("findNotes", query=f'deck:"{DECK_NAME}"')
    if not note_ids:
        print("Заметок не найдено.")
        return

    notes = ac("notesInfo", notes=note_ids)
    processed_models = set()
    added_count = 0
    skipped_exist = 0
    skipped_empty = 0
    failed = 0

    for n in notes:
        model = n["modelName"]
        if model not in processed_models:
            try:
                ensure_audio_field(model)
                processed_models.add(model)
            except Exception as e:
                print(e)
                # Если не получилось добавить поле для этой модели, пропустим все её заметки
                continue

        fields: Dict[str, Dict[str, Any]] = n["fields"]
        raw_html = fields.get(SOURCE_FIELD, {}).get("value", "")
        text = re.sub(r'<[^>]+>', '', raw_html).strip()
        if not text:
            skipped_empty += 1
            continue

        current_audio_val = fields.get(AUDIO_FIELD, {}).get("value", "")
        if "[sound:" in current_audio_val:
            skipped_exist += 1
            continue

        try:
            audio = tts_bytes(text, LANG)
            # Имя файла: текст + md5, чтобы избежать коллизий
            base = sanitize_filename(text)
            h = hashlib.md5(text.encode("utf-8")).hexdigest()[:8]
            filename = f"{base}_{h}.mp3"

            save_media(filename, audio)

            sound_tag = f"[sound:{filename}]"
            new_val = (current_audio_val + " " + sound_tag).strip() if current_audio_val else sound_tag

            ac("updateNoteFields", note={"id": n["noteId"], "fields": {AUDIO_FIELD: new_val}})
            added_count += 1
            time.sleep(SLEEP_SEC)
        except Exception as e:
            failed += 1
            print(f"Ошибка для '{text}': {e}")

    print(f"Готово. Добавлено: {added_count}, пропущено (уже было): {skipped_exist}, "
          f"пустых: {skipped_empty}, ошибок: {failed}")

if __name__ == "__main__":
    main()
