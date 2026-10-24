# -*- coding: utf-8 -*-
"""
Хранилище опубликованных постов.

База данных проекту не нужна: посты лежат в обычном JSON-файле `posts.json`
рядом с app.py. Так код остаётся простым, а посты не пропадают после
перезапуска сервера.

Если файла ещё нет — он создастся сам при первой публикации.
"""

import json
import os
import uuid
from datetime import datetime

# Путь к файлу с постами (лежит в папке проекта)
POSTS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "posts.json")


def load_posts():
    """Читает все посты из файла. Новые посты идут первыми."""
    if not os.path.exists(POSTS_FILE):
        return []

    try:
        with open(POSTS_FILE, "r", encoding="utf-8") as file:
            posts = json.load(file)
    except (ValueError, OSError):
        # Файл повреждён или недоступен — показываем пустой список, сайт не падает
        return []

    return posts if isinstance(posts, list) else []


def save_posts(posts):
    """Сохраняет список постов в JSON-файл."""
    with open(POSTS_FILE, "w", encoding="utf-8") as file:
        json.dump(posts, file, ensure_ascii=False, indent=2)


def add_post(post):
    """Добавляет пост в начало списка и сохраняет файл.

    Посту выдаётся короткий id (нужен для адреса /post/<id>)
    и дата публикации.
    """
    posts = load_posts()

    post = dict(post)  # копия, чтобы не менять исходный словарь
    post["id"] = uuid.uuid4().hex[:8]
    post["created_at"] = datetime.now().strftime("%d.%m.%Y %H:%M")

    posts.insert(0, post)  # новые посты — сверху
    save_posts(posts)
    return post


def get_post(post_id):
    """Находит пост по id. Если такого нет — возвращает None."""
    for post in load_posts():
        if post.get("id") == post_id:
            return post
    return None


def delete_post(post_id):
    """Удаляет пост по id. Возвращает True, если пост был удалён."""
    posts = load_posts()
    remaining = [p for p in posts if p.get("id") != post_id]
    changed = len(remaining) != len(posts)
    save_posts(remaining)
    return changed
