"""
Модуль для загрузки и работы с конфигурацией
"""

import json
from typing import Dict, Any, List, Optional, Tuple

CONFIG_FILE = "config-custom.json"


class ConfigError(Exception):
    """Исключение для ошибок конфигурации"""
    pass


def load_config(config_path: str = CONFIG_FILE) -> Dict[str, Any]:
    """Загружает конфигурацию из JSON файла"""
    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            config = json.load(f)
        print(f"✓ Конфигурация загружена из {config_path}")
        return config
    except FileNotFoundError:
        raise ConfigError(f"Файл конфигурации {config_path} не найден. Создайте его по шаблону.")
    except json.JSONDecodeError as e:
        raise ConfigError(f"Ошибка парсинга JSON в {config_path}: {e}")


def get_anki_path(config: Dict[str, Any]) -> Optional[str]:
    """Возвращает путь к Anki из конфигурации"""
    return config.get("anki_path")


def get_default_values() -> Dict[str, Any]:
    """Возвращает значения по умолчанию для опциональных полей"""
    return {
        "tts_slow": False,
        "sleep_sec": 0.5,
        "create_field_if_missing": True
    }


def validate_source_config(source: Dict[str, Any], deck_name: str, source_index: int) -> None:
    """Проверяет конфигурацию одного источника"""
    required_fields = ["source_field", "audio_field"]
    missing_fields = [field for field in required_fields if field not in source]

    if missing_fields:
        raise ConfigError(
            f"В колоде '{deck_name}' источник #{source_index + 1} "
            f"не содержит обязательные поля: {', '.join(missing_fields)}"
        )


def validate_deck_config(deck_config: Dict[str, Any]) -> None:
    """Проверяет, что у колоды есть все обязательные поля"""
    required_fields = ["name", "sources", "lang"]
    missing_fields = [field for field in required_fields if field not in deck_config]

    if missing_fields:
        raise ConfigError(
            f"В колоде '{deck_config.get('name', 'неизвестная колода')}' "
            f"отсутствуют обязательные поля: {', '.join(missing_fields)}"
        )

    # Проверяем каждый источник
    sources = deck_config["sources"]
    if not sources:
        raise ConfigError(f"В колоде '{deck_config['name']}' нет ни одного источника в 'sources'")

    for i, source in enumerate(sources):
        validate_source_config(source, deck_config['name'], i)


def merge_with_defaults(deck_config: Dict[str, Any]) -> Dict[str, Any]:
    """Объединяет конфигурацию колоды со значениями по умолчанию"""
    defaults = get_default_values()
    merged = {**defaults, **deck_config}

    # Для каждого источника тоже добавляем значения по умолчанию
    for source in merged["sources"]:
        source_defaults = {"create_field_if_missing": True}
        for key, value in source_defaults.items():
            if key not in source:
                source[key] = value

    return merged


def get_validated_decks(config_path: str = CONFIG_FILE) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Загружает конфигурацию, проверяет и возвращает список валидных колод с значениями по умолчанию"""
    config = load_config(config_path)

    decks = config.get("decks", [])
    if not decks:
        raise ConfigError("В конфигурации не указано ни одной колоды в секции 'decks'")

    validated_decks = []

    for deck_config in decks:
        try:
            # Проверяем обязательные поля
            validate_deck_config(deck_config)

            # Добавляем значения по умолчанию
            full_config = merge_with_defaults(deck_config)

            validated_decks.append(full_config)

        except ConfigError as e:
            print(f"⚠️ Предупреждение: {e}")
            continue

    if not validated_decks:
        raise ConfigError("Нет валидных колод для обработки")

    print(f"✓ Загружено валидных колод: {len(validated_decks)}")
    return config, validated_decks  # Возвращаем и конфиг целиком