# -*- coding: utf-8 -*-
"""
Ключевая ставка Банка России — берём её с официального сайта cbr.ru.

Зачем это нужно:
    калькулятор на сайте всегда должен считать по АКТУАЛЬНОЙ ключевой ставке,
    а не по «зашитому» в коде числу. Поэтому мы спрашиваем у сайта Банка России
    текущую ставку и запоминаем её на час.

Если интернет недоступен или сайт неожиданно изменился — подставляем запасное
значение из data.py (KEY_RATE), чтобы калькулятор всё равно работал.
"""

import re
import time
import urllib.request

from ai_client import urlopen

# Страница Банка России «Ключевая ставка»
CBR_URL = "https://www.cbr.ru/hd_base/KeyRate/"

# Как долго храним полученное значение (в секундах)
CACHE_SECONDS = 3600

# Если сеть не отвечает, пробуем ещё раз не раньше чем через 15 минут
ERROR_CACHE_SECONDS = 900

# Кэш: {"checked_at": время проверки, "result": {...}}
_cache = {}


def _parse_html(html):
    """Достаёт из HTML страницы ЦБ ставку и дату.

    На странице есть таблица с классом "data":
        <tr><th>Дата</th><th>Ставка</th></tr>
        <tr><td>21.10.2026</td><td>14,00</td></tr>
    Первая строка — самая свежая, то есть действующая ставка.
    """
    pattern = r'<table class="data">.*?<td>(\d{2}\.\d{2}\.\d{4})</td>\s*<td>([\d,\s]+)</td>'
    found = re.search(pattern, html, re.S)
    if not found:
        return None

    date_text = found.group(1)
    value = float(found.group(2).replace(" ", "").replace(",", "."))
    return value, date_text


def _format_date(date_text):
    """'21.10.2026' -> '21 октября 2026'."""
    months = [
        "января", "февраля", "марта", "апреля", "мая", "июня",
        "июля", "августа", "сентября", "октября", "ноября", "декабря",
    ]
    day, month, year = date_text.split(".")
    return "%s %s %s" % (int(day), months[int(month) - 1], year)


def get_key_rate(fallback_value):
    """Возвращает актуальную ключевую ставку.

    Возвращает словарь:
        value — сама ставка (число, например 14.0)
        date  — дата, с которой ставка действует ("21 октября 2026")
        live  — True, если данные взяты с сайта Банка России, иначе False
    """
    now = time.time()
    cached = _cache.get("result")

    # Кэш ещё свежий — отдаём его, не ходим в интернет
    if cached and now < _cache.get("expires_at", 0):
        return cached

    result = {
        "value": float(fallback_value),
        "date": "",
        "live": False,
    }

    try:
        request = urllib.request.Request(CBR_URL, headers={"User-Agent": "Mozilla/5.0"})
        raw = urlopen(request, timeout=5).read()
        # сайт Банка России отдаёт страницу в кодировке windows-1251
        html = raw.decode("cp1251", "ignore")

        parsed = _parse_html(html)
        if parsed:
            value, date_text = parsed
            result = {
                "value": value,
                "date": _format_date(date_text),
                "live": True,
            }
    except Exception:
        # Сеть недоступна или сайт изменился — остаёмся на запасном значении
        pass

    # Запоминаем результат: при успехе — на час, при ошибке — на 15 минут
    ttl = CACHE_SECONDS if result["live"] else ERROR_CACHE_SECONDS
    _cache["expires_at"] = now + ttl
    _cache["result"] = result
    return result
