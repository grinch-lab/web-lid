# -*- coding: utf-8 -*-
"""
Отдельный процесс планировщика (для продакшна на Linux).

Запускает фоновые задачи:
    - публикация отложенных постов (сайт + Telegram);
    - повторная отправка в Telegram постов, которые не ушли сразу.

На сервере запускается как отдельная systemd-служба (см. DEPLOY-LINUX.md):

    venv/bin/python worker.py
"""

import scheduler

if __name__ == "__main__":
    print("Планировщик постов запущен (остановить — Ctrl+C).", flush=True)
    scheduler.run_forever()
