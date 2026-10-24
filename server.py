# -*- coding: utf-8 -*-
"""
Продакшн-запуск сайта на Windows (через waitress).

Запуск:
    python server.py

Отличие от «python app.py»:
    - вместо dev-сервера Flask используется надёжный WSGI-сервер waitress;
    - запускается планировщик отложенных постов и очереди повторной отправки
      в Telegram (в dev-режиме он стартует только при «python app.py»).

Настройки через переменные окружения (необязательно):
    HOST — адрес, на котором слушать (по умолчанию 0.0.0.0);
    PORT — порт (по умолчанию 8000).
"""

import os

from waitress import serve

from app import app
import scheduler


def main():
    host = os.environ.get("HOST", "0.0.0.0")
    port = int(os.environ.get("PORT", "8000"))

    # Запускаем фоновый планировщик (отложенные посты + очередь в Telegram).
    # waitress работает в одном процессе, поэтому дублей потока не будет.
    scheduler.start_scheduler()

    print("=" * 52)
    print("  Интенсив — сервер запущен")
    print("  Адрес: http://%s:%s" % (host, port))
    print("  Остановить: Ctrl+C")
    print("=" * 52)

    serve(app, host=host, port=port, threads=8)


if __name__ == "__main__":
    main()
