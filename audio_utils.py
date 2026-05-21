"""
Утилиты для работы с аудио
"""

import io
import re
import hashlib
from gtts import gTTS
from anki_connect import AnkiConnect


def tts_bytes(text: str, lang: str, slow: bool) -> bytes:
    """Генерирует TTS аудио в байты"""
    buf = io.BytesIO()
    gTTS(text=text, lang=lang, slow=slow).write_to_fp(buf)
    return buf.getvalue()


def save_media(anki: AnkiConnect, filename: str, data: bytes) -> None:
    """Сохраняет медиафайл в коллекцию Anki"""
    print(f"  сохраняю медиа: {filename}")
    anki.store_media_file(filename, data)


def sanitize_filename(s: str) -> str:
    """Очищает имя файла от недопустимых символов"""
    s = re.sub(r'<[^>]+>', '', s).strip()
    s = re.sub(r'[\\/*?:"<>|]', '_', s)
    if not s:
        s = "audio"
    return s[:16]


def generate_audio_filename(text: str) -> str:
    """Генерирует уникальное имя файла для аудио"""
    base = sanitize_filename(text)
    h = hashlib.md5(text.encode("utf-8")).hexdigest()[:8]
    return f"{base}_{h}.mp3"