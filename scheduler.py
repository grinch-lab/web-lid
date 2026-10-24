# -*- coding: utf-8 -*-
"""
Отложенные посты.

Пост можно запланировать на определённое время: до наступления срока он лежит
в файле scheduled.json, а фоновый поток раз в ~20 секунд проверяет, не пора ли
его опубликовать — на сайт (AI-дайджест) и в Telegram-канал.

ВАЖНО: публикация по расписанию работает, пока запущен сервер (python app.py).
"""

import json
import os
import threading
import time
import uuid
from datetime import datetime

import posts_store
import telegram

# Путь к файлу с отложенными постами (лежит в папке проекта)
SCHEDULED_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "scheduled.json")

# Путь к файлу с постами, которые не удалось отправить в Telegram (повтор)
TELEGRAM_PENDING_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "telegram_pending.json")

# Как часто проверяем расписание и повторяем отправку в Telegram (секунды)
CHECK_INTERVAL = 10

# Формат даты в файле: "2026-10-24 18:30"
DATE_FORMAT = "%Y-%m-%d %H:%M"


def load_scheduled():
    """Читает список отложенных постов (новые сверху)."""
    if not os.path.exists(SCHEDULED_FILE):
        return []

    try:
        with open(SCHEDULED_FILE, "r", encoding="utf-8") as file:
            posts = json.load(file)
    except (ValueError, OSError):
        return []

    return posts if isinstance(posts, list) else []


def save_scheduled(posts):
    """Сохраняет список отложенных постов в JSON-файл."""
    with open(SCHEDULED_FILE, "w", encoding="utf-8") as file:
        json.dump(posts, file, ensure_ascii=False, indent=2)


def add_scheduled(post, publish_at):
    """Ставит пост в очередь на публикацию в указанное время."""
    posts = load_scheduled()

    entry = dict(post)
    entry["id"] = uuid.uuid4().hex[:8]
    entry["publish_at"] = publish_at.strftime(DATE_FORMAT)
    entry["created_at"] = datetime.now().strftime("%d.%m.%Y %H:%M")

    posts.insert(0, entry)
    save_scheduled(posts)
    return entry


def remove_scheduled(post_id):
    """Убирает пост из очереди. Возвращает True, если он был в списке."""
    posts = load_scheduled()
    remaining = [p for p in posts if p.get("id") != post_id]
    changed = len(remaining) != len(posts)
    save_scheduled(remaining)
    return changed


# --------------------------------------------------------------------------
# Очередь «отправить в Telegram позже»
# --------------------------------------------------------------------------
# Если в момент публикации Telegram был недоступен (нет ключей или прокси
# выключен), пост кладётся сюда, а фоновый поток повторяет отправку, пока
# она не пройдёт.

def load_pending_tg():
    """Читает список постов, ожидающих отправки в Telegram."""
    if not os.path.exists(TELEGRAM_PENDING_FILE):
        return []

    try:
        with open(TELEGRAM_PENDING_FILE, "r", encoding="utf-8") as file:
            posts = json.load(file)
    except (ValueError, OSError):
        return []

    return posts if isinstance(posts, list) else []


def save_pending_tg(posts):
    """Сохраняет очередь постов для Telegram."""
    with open(TELEGRAM_PENDING_FILE, "w", encoding="utf-8") as file:
        json.dump(posts, file, ensure_ascii=False, indent=2)


def add_pending_tg(post):
    """Ставит пост в очередь на повторную отправку в Telegram."""
    posts = load_pending_tg()

    entry = dict(post)
    entry["id"] = uuid.uuid4().hex[:8]
    entry["queued_at"] = datetime.now().strftime("%d.%m.%Y %H:%M")

    posts.append(entry)
    save_pending_tg(posts)
    return entry


def retry_pending_tg():
    """Пытается отправить в Telegram всё, что не ушло раньше.

    Возвращает (отправлено, осталось в очереди).
    """
    if not telegram.is_configured():
        return 0, len(load_pending_tg())

    remaining = []
    sent = 0
    for post in load_pending_tg():
        try:
            telegram.publish_post(post)
            sent += 1
        except Exception:
            remaining.append(post)

    save_pending_tg(remaining)
    return sent, len(remaining)


def _split_due(posts, now):
    """Делит посты на «пора публиковать» и «ещё ждут»."""
    due, future = [], []
    for post in posts:
        try:
            publish_at = datetime.strptime(post.get("publish_at", ""), DATE_FORMAT)
        except ValueError:
            continue
        if publish_at <= now:
            due.append(post)
        else:
            future.append(post)
    return due, future


def publish_due():
    """Публикует все созревшие посты (на сайт и в Telegram).

    Возвращает кортеж (опубликовано, ошибок).
    """
    now = datetime.now()
    due, future = _split_due(load_scheduled(), now)

    published = 0
    failed = 0

    for post in due:
        # Откладываем в сторону служебные поля очереди — у поста на сайте
        # будет свой id и своя дата публикации.
        clean = {
            key: value
            for key, value in post.items()
            if key not in ("id", "publish_at", "created_at")
        }

        ok_site = True
        ok_telegram = True

        try:
            posts_store.add_post(clean)
        except Exception:
            ok_site = False

        try:
            telegram.publish_post(clean)
        except Exception as error:
            print("Telegram недоступен — пост в очередь на повтор:", error)
            ok_telegram = False
            add_pending_tg(clean)

        if ok_site and ok_telegram:
            published += 1
        else:
            failed += 1

    # Убираем из очереди всё, что пытались опубликовать
    save_scheduled(future)
    return published, failed


def run_forever():
    """Бесконечный цикл планировщика. Блокирует текущий поток.

    Для локального запуска есть start_scheduler() (фоновый поток),
    для продакшна — отдельный процесс worker.py (см. DEPLOY-LINUX.md).
    """
    while True:
        try:
            published, failed = publish_due()
            if published or failed:
                print("Отложенные посты: опубликовано %d, ошибок %d" % (published, failed), flush=True)

            sent, left = retry_pending_tg()
            if sent:
                print("Telegram: отправлено из очереди %d (осталось %d)" % (sent, left), flush=True)
        except Exception as error:
            print("Ошибка планировщика постов:", error, flush=True)
        time.sleep(CHECK_INTERVAL)


def start_scheduler():
    """Запускает фоновый поток планировщика (для локального запуска)."""
    thread = threading.Thread(target=run_forever, name="post-scheduler", daemon=True)
    thread.start()
