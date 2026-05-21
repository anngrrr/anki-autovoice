import time
from anki_connect import AnkiConnect
from config_loader import get_validated_decks, get_anki_path, ConfigError
from deck_processor import DeckProcessor
from anki_launcher import AnkiLauncher

def main():
    try:
        # Загружаем и валидируем все колоды
        config, decks = get_validated_decks()

        # Получаем путь к Anki из конфига
        anki_path = get_anki_path(config)

        # Запускаем Anki если нужно
        launcher = AnkiLauncher(anki_path)
        if not launcher.ensure_anki_running(wait_time=10):
            print("❌ Не удалось запустить Anki. Проверь путь в config.json")
            return

        # Создаем клиент AnkiConnect
        anki = AnkiConnect()

        # Обрабатываем каждую колоду
        for deck_config in decks:
            try:
                processor = DeckProcessor(anki, deck_config)
                processor.run()
            except Exception as e:
                deck_name = deck_config.get("name", "неизвестная колода")
                print(f"\n❌ Ошибка при обработке колоды '{deck_name}': {e}")
                continue

        print("\n" + "=" * 60)
        print("Обработка всех колод завершена!")

    except ConfigError as e:
        print(f"❌ Ошибка: {e}")
        return


if __name__ == "__main__":
    main()