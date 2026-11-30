import webview
import threading
import time
import sys
import os
import uvicorn

# Добавляем путь к backend
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'backend'))

from main import app


def run_server():
    """Запуск FastAPI-сервера в отдельном потоке."""
    config = uvicorn.Config(app, host="127.0.0.1", port=8000, log_level="error")
    server = uvicorn.Server(config)
    server.run()


def on_loaded():
    """Вызывается после загрузки окна."""
    print("Настольное приложение запущено")


def main():
    # Запускаем сервер в отдельном потоке
    server_thread = threading.Thread(target=run_server, daemon=True)
    server_thread.start()

    # Ждём, пока сервер поднимется
    time.sleep(1.5)

    # Создаём нативное окно с веб-интерфейсом
    window = webview.create_window(
        title="Прокат спортивного инвентаря",
        url="http://127.0.0.1:8000",
        width=1280,
        height=800,
        resizable=True,
        text_select=True,
    )

    # Запускаем цикл окна (блокирующий)
    webview.start(func=on_loaded, debug=False)


if __name__ == "__main__":
    main()