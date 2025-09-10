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
DECK_NAME = '[нихонго] Таблица модальностей'     # имя колоды
SOURCE_FIELD = 'Японская форма'              # поле, из которого брать текст для озвучки
AUDIO_FIELD = 'Форма голос'              # поле, куда писать [sound:...]
LANG = 'ja'                        # язык TTS, напр. 'ja', 'en', 'ru'
TTS_SLOW = False                   # True → озвучка медленно, False → обычная
SLEEP_SEC = 0.5                    # пауза между запросами, чтобы не спамить TTS
CREATE_FIELD_IF_MISSING = True     # пытаться добавить новое поле в тип заметки

# Если хочешь официальное облачное TTS, замени функцию tts_bytes() на провайдера GCP/Azure/Polly.
def tts_bytes(text: str, lang: str) -> bytes:
    buf = io.BytesIO()
    gTTS(text=text, lang=lang, slow=TTS_SLOW).write_to_fp(buf)
    return buf.getvalue()

def ac(action: str, **params) -> Any:
    print(f"→ AnkiConnect: {action}")
    r = requests.post(ANKI_URL, json={"action": action, "version": 6, "params": params}, timeout=30)
    r.raise_for_status()
    j = r.json()
    if j.get("error"):
        print(f"× AnkiConnect: {action} ошибка: {j['error']}")
        raise RuntimeError(f"AnkiConnect error: {j['error']}")
    print(f"← AnkiConnect: {action} ok")
    return j.get("result")

def sanitize_filename(s: str) -> str:
    s = re.sub(r'<[^>]+>', '', s).strip()
    s = re.sub(r'[\\/*?:"<>|]', '_', s)
    if not s:
        s = "audio"
    return s[:16]

def ensure_audio_field(model_name: str) -> None:
    """Проверяем, что у типа заметки есть AUDIO_FIELD, пытаемся добавить при необходимости."""
    field_names = ac("modelFieldNames", modelName=model_name)
    if AUDIO_FIELD in field_names:
        print(f"  поле '{AUDIO_FIELD}' уже есть в модели '{model_name}'")
        return
    if not CREATE_FIELD_IF_MISSING:
        raise RuntimeError(f"Поле '{AUDIO_FIELD}' отсутствует в модели '{model_name}'. Создай поле вручную.")
    print(f"  добавляю поле '{AUDIO_FIELD}' в модель '{model_name}'")
    try:
        ac("modelFieldAdd", modelName=model_name, fieldName=AUDIO_FIELD)
    except Exception as e:
        raise RuntimeError(
            f"Не удалось автоматически добавить поле '{AUDIO_FIELD}' в модель '{model_name}'. "
            f"Добавь его в GUI или обнови AnkiConnect. Оригинальная ошибка: {e}"
        )

def save_media(filename: str, data: bytes) -> None:
    # AnkiConnect принимает base64 строку в 'data' и кладёт файл в collection.media
    print(f"  сохраняю медиа: {filename}")
    ac("storeMediaFile", filename=filename, data=base64.b64encode(data).decode("ascii"))

def main():
    print(f"Старт. Колода: {DECK_NAME} | источник: {SOURCE_FIELD} | назначение: {AUDIO_FIELD} | язык: {LANG}")

    # Находим все заметки колоды
    print("Ищу заметки в колоде...")
    note_ids = ac("findNotes", query=f'deck:"{DECK_NAME}"')
    if not note_ids:
        print("Заметок не найдено.")
        return
    print(f"Найдено заметок: {len(note_ids)}")

    print("Загружаю информацию о заметках...")
    notes = ac("notesInfo", notes=note_ids)

    processed_models = set()
    added_count = 0
    skipped_exist = 0
    skipped_empty = 0
    failed = 0
    total = len(notes)

    for i, n in enumerate(notes, 1):
        model = n["modelName"]
        nid = n.get("noteId")
        print(f"\n[{i}/{total}] noteId={nid} model={model}")

        if model not in processed_models:
            try:
                ensure_audio_field(model)
                processed_models.add(model)
            except Exception as e:
                print(f"  пропуск модели: {e}")
                continue

        fields: Dict[str, Dict[str, Any]] = n["fields"]
        raw_html = fields.get(SOURCE_FIELD, {}).get("value", "")
        text = re.sub(r'<[^>]+>', '', raw_html).strip()
        print(f"  текст из '{SOURCE_FIELD}': {repr(text) if text else '<пусто>'}")
        if not text:
            print("  пропуск: пустой текст")
            skipped_empty += 1
            continue

        current_audio_val = fields.get(AUDIO_FIELD, {}).get("value", "")
        if "[sound:" in current_audio_val:
            print(f"  пропуск: в поле '{AUDIO_FIELD}' уже есть звук")
            skipped_exist += 1
            continue

        try:
            print("  TTS: генерирую озвучку...")
            audio = tts_bytes(text, LANG)
            print(f"  TTS: готово, байт: {len(audio)}")

            # Имя файла: текст + md5, чтобы избежать коллизий
            base = sanitize_filename(text)
            h = hashlib.md5(text.encode("utf-8")).hexdigest()[:8]
            filename = f"{base}_{h}.mp3"

            save_media(filename, audio)

            sound_tag = f"[sound:{filename}]"
            new_val = (current_audio_val + " " + sound_tag).strip() if current_audio_val else sound_tag

            print(f"  обновляю поле '{AUDIO_FIELD}' тегом {sound_tag}")
            ac("updateNoteFields", note={"id": n["noteId"], "fields": {AUDIO_FIELD: new_val}})

            added_count += 1
            print("  готово ✔")
            time.sleep(SLEEP_SEC)
        except Exception as e:
            failed += 1
            print(f"  ошибка для '{text}': {e}")

    print("\nИтог:")
    print(f"  добавлено: {added_count}")
    print(f"  пропущено (уже было): {skipped_exist}")
    print(f"  пропущено (пустые/нет поля): {skipped_empty}")
    print(f"  ошибок: {failed}")

if __name__ == "__main__":
    main()
