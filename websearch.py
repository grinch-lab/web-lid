# -*- coding: utf-8 -*-
"""
Поиск актуальной информации в интернете через Tavily.

Языковая модель сама «гуглить» не умеет: чтобы пост опирался на свежие факты
и ссылки на первоисточники, мы сначала ищем по теме через Tavily, а результаты
подкладываем модели в промпт.

Ключ берётся из .env (переменная TAVILY_API_KEY). Если ключа нет или сеть
недоступна — возвращаем пустой список, и модель пишет без внешних данных
(без выдуманных цифр). Сайт при этом не падает.
"""

import json
import os
import re
import urllib.request
from urllib.parse import urlparse

from ai_client import load_env, urlopen

# Адрес API Tavily
TAVILY_URL = "https://api.tavily.com/search"

# Сколько секунд ждём ответ поиска
TIMEOUT = 20

# Сколько результатов подкладываем модели (меньше — дешевле и быстрее)
MAX_RESULTS = 5


def _dedup_results(results):
    """Убирает дубликаты источников: одинаковые домены и почти одинаковые заголовки.

    Поиск часто возвращает несколько ссылок на одну и ту же новость (разные СМИ
    или одна тема). Здесь оставляем только самые релевантные, без повторов.
    """
    unique = []
    seen_domains = set()
    seen_title_words = []

    for item in results:
        url = (item.get("url") or "").strip()
        domain = urlparse(url).netloc
        if domain and domain in seen_domains:
            continue

        title = (item.get("title") or "").lower()
        words = set(re.findall(r"[a-zа-яё0-9]+", title))
        duplicate = False
        for prev in seen_title_words:
            if not words or not prev:
                continue
            overlap = len(words & prev) / max(1, len(words | prev))
            if overlap > 0.6:
                duplicate = True
                break
        if duplicate:
            continue

        seen_domains.add(domain)
        seen_title_words.append(words)
        unique.append(item)

    return unique


def search(query, max_results=MAX_RESULTS):
    """Ищет в интернете и возвращает список словарей {title, url, content}.

    При ошибке (нет ключа, нет сети, сервис недоступен) возвращает пустой список.
    """
    load_env()
    key = os.environ.get("TAVILY_API_KEY", "").strip()
    if not key:
        return []

    payload = {
        "api_key": key,
        "query": query,
        "max_results": max_results,
        "search_depth": "basic",
        "include_answer": False,
    }

    request = urllib.request.Request(
        TAVILY_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urlopen(request, timeout=TIMEOUT) as response:
            data = json.loads(response.read().decode("utf-8"))
    except Exception:
        return []

    results = []
    for item in data.get("results", []):
        results.append({
            "title": item.get("title", ""),
            "url": item.get("url", ""),
            "content": item.get("content", ""),
        })

    return _dedup_results(results)
