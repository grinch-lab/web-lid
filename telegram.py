# -*- coding: utf-8 -*-
"""
Публикация постов в Telegram-канал.

Используем Bot API: https://api.telegram.org/bot<token>/sendMessage

Нужны два значения в .env:
    TELEGRAM_BOT_TOKEN — токен бота (выдаёт @BotFather);
    TELEGRAM_CHAT_ID   — id канала (например, -100... или @username).

Бот должен быть администратором канала с правом «Публикация сообщений».
"""

import json
import os
import urllib.error
import urllib.request

from ai_client import load_env, urlopen

API = "https://api.telegram.org/bot{token}/{method}"

TIMEOUT = 30

# Telegram разрешает не больше 4096 символов в одном сообщении.
# Берём с запасом, длинный текст разбиваем на несколько сообщений.
MAX_MESSAGE = 4000


class TelegramError(Exception):
    """Понятная ошибка для интерфейса: нет ключа, бот не админ и т.п."""


def _token():
    """Возвращает токен бота (без лишних префиксов) или None."""
    load_env()
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    # Иногда токен по ошибке записывают с префиксом «sk-» — убираем его
    if token.startswith("sk-"):
        token = token[3:]
    return token or None


def _chat_id():
    """Возвращает id канала или None."""
    load_env()
    return os.environ.get("TELEGRAM_CHAT_ID", "").strip() or None


def is_configured():
    """Настроена ли публикация в Telegram (есть токен и id канала)."""
    return bool(_token() and _chat_id())


def publish(text):
    """Отправляет текст в канал. Возвращает True, если сообщение ушло.

    Слишком длинный текст разбивается на несколько сообщений.
    """
    token = _token()
    chat_id = _chat_id()

    if not token:
        raise TelegramError("Токен бота не найден. Добавьте TELEGRAM_BOT_TOKEN в .env")
    if not chat_id:
        raise TelegramError("ID канала не найден. Добавьте TELEGRAM_CHAT_ID в .env")

    for chunk in _chunks(text, MAX_MESSAGE):
        _send_message(token, chat_id, chunk)
    return True


def publish_post(post):
    """Публикует пост в канал: основной текст + список источников в конце."""
    text = post.get("text", "")
    sources = post.get("sources") or []
    links = [s for s in sources if s.get("url")]
    if links:
        lines = "\n".join(
            "• %s\n  %s" % (s.get("title", "").strip(), s.get("url", "").strip())
            for s in links
        )
        if lines:
            text = text + "\n\nИсточники:\n" + lines
    return publish(text)


def _chunks(text, limit):
    """Разбивает текст на куски не больше limit символов — по границам абзацев."""
    text = (text or "").strip()
    if not text:
        return [""]
    if len(text) <= limit:
        return [text]

    parts = []
    current = ""

    for paragraph in text.split("\n\n"):
        if current and len(current) + len(paragraph) + 2 > limit:
            parts.append(current)
            current = paragraph
        else:
            current = (current + "\n\n" + paragraph).strip()

    if current:
        parts.append(current)

    # Если какой-то абзац сам по себе длиннее лимита — режем принудительно
    result = []
    for part in parts:
        while len(part) > limit:
            result.append(part[:limit])
            part = part[limit:]
        result.append(part)
    return result


def _send_message(token, chat_id, text):
    """Отправляет одно сообщение в Telegram. Поднимает TelegramError при ошибке."""
    url = API.format(token=token, method="sendMessage")
    payload = {
        "chat_id": chat_id,
        "text": text,
        "disable_web_page_preview": False,
    }

    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urlopen(request, timeout=TIMEOUT) as response:
            data = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        raise TelegramError(_http_error(error))
    except urllib.error.URLError:
        raise TelegramError("Не удалось связаться с Telegram. Проверьте интернет.")
    except Exception as error:
        raise TelegramError("Ошибка отправки в Telegram: %s" % error)

    if not data.get("ok"):
        raise TelegramError(
            "Telegram не принял сообщение: %s"
            % (data.get("description", "неизвестная ошибка"))
        )


def _http_error(error):
    """Достаёт понятное описание ошибки из ответа Telegram."""
    try:
        body = json.loads(error.read().decode("utf-8"))
        return "Telegram: %s" % body.get("description", "ошибка %s" % error.code)
    except Exception:
        return "Telegram вернул ошибку %s" % error.code
