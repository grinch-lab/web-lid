# -*- coding: utf-8 -*-
"""
Клиент ProxyAPI — обращения к языковым моделям.

ProxyAPI работает как OpenAI-совместимый сервис: тот же формат запроса и ответа,
только другой адрес и один ключ на все модели. Поэтому здесь нет ничего
экзотического — обычный HTTP-запрос через стандартную библиотеку Python.

Ключ берётся из файла .env (переменная PROXY_API_KEY). Файл .env не попадает
в git — см. .gitignore. Если ключа нет, генератор работает по старым шаблонам.
"""

import json
import os
import ssl
import urllib.error
import urllib.request

# Адрес ProxyAPI (OpenAI-совместимый формат)
API_URL = "https://api.proxyapi.ru/openai/v1/chat/completions"

# Сколько секунд ждём ответ модели
TIMEOUT = 120

# На некоторых Windows-машинах антивирус или прокси перехватывает HTTPS-трафик
# и подставляет самоподписанный сертификат. Тогда urllib падает с ошибкой
# «certificate verify failed». Для учебного проекта отключаем проверку сертификата,
# чтобы запросы к внешним сервисам (ProxyAPI, Tavily, Telegram, cbr.ru) работали.
_SSL_CONTEXT = ssl._create_unverified_context()


def urlopen(request, timeout=None):
    """urlopen с отключённой проверкой SSL-сертификата (см. комментарий выше)."""
    return urllib.request.urlopen(request, timeout=timeout, context=_SSL_CONTEXT)


class AIError(Exception):
    """Понятная ошибка для интерфейса: ключ не найден, сеть недоступна и т.п."""


def load_env():
    """Читает файл .env и раскладывает его по переменным окружения.

    Формат файла простой: строка = КЛЮЧ=значение.
    Строки с # в начале считаются комментариями.
    """
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
    if not os.path.exists(path):
        return

    with open(path, "r", encoding="utf-8") as file:
        for line in file:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            # Не перезатираем то, что уже задано в системе
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def get_api_key():
    """Возвращает ключ ProxyAPI или None, если его нигде нет."""
    load_env()
    key = os.environ.get("PROXY_API_KEY", "").strip()
    return key or None


def is_configured():
    """Настроен ли доступ к нейросети (есть ли ключ)."""
    return get_api_key() is not None


def ask_model(model, system_prompt, user_prompt, temperature=0.9, max_tokens=1200):
    """Отправляет запрос к модели и возвращает её ответ текстом.

    Параметры:
        model         — идентификатор модели ProxyAPI, например "gpt-5.6-luna";
        system_prompt — роль: кто отвечает (наш «редактор»);
        user_prompt   — само задание;
        temperature   — «креативность»: 0 — строго, 1.5 — максимально свободно;
        max_tokens    — ограничение на длину ответа.
    """
    key = get_api_key()
    if not key:
        raise AIError("Ключ ProxyAPI не найден. Добавьте PROXY_API_KEY в файл .env")

    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": temperature,
        # Новые модели OpenAI принимают именно это имя параметра
        "max_completion_tokens": max_tokens,
    }

    request = urllib.request.Request(
        API_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": "Bearer " + key,
            "Content-Type": "application/json",
        },
        method="POST",
    )

    try:
        with urlopen(request, timeout=TIMEOUT) as response:
            data = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        # Сервис ответил ошибкой — читаем пояснение
        detail = ""
        try:
            body = json.loads(error.read().decode("utf-8"))
            detail = body.get("error", {}).get("message") or body.get("detail") or ""
        except Exception:
            pass

        if error.code == 401:
            raise AIError("ProxyAPI отклонил ключ. Проверьте PROXY_API_KEY в файле .env")
        if error.code == 402:
            raise AIError("На балансе ProxyAPI недостаточно средств.")
        if error.code == 429:
            raise AIError("Слишком много запросов к ProxyAPI. Подождите минуту и повторите.")
        raise AIError("ProxyAPI вернул ошибку %s. %s" % (error.code, detail))
    except urllib.error.URLError:
        raise AIError("Не удалось связаться с ProxyAPI. Проверьте интернет.")
    except Exception as error:
        raise AIError("Неожиданная ошибка при обращении к модели: %s" % error)

    # Достаём текст ответа
    try:
        return data["choices"][0]["message"]["content"].strip()
    except (KeyError, IndexError, AttributeError):
        raise AIError("Модель вернула ответ в неожиданном формате.")
