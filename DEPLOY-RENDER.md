# Деплой на Render (бесплатно)

Бесплатный деплой без карты. В отличие от VPS, здесь нет постоянного фонового
процесса, поэтому планировщик запускается по HTTP-запросу к `/cron`, который
дёргает внешний бесплатный сервис **cron-job.org** каждые 5 минут.

---

## 1. Загрузи проект на GitHub

Render деплоит из GitHub-репозитория. Заведи репозиторий и залей проект:

```powershell
cd C:\Users\Grinch\_LEARN\Intensive_website
git init
git add .
git commit -m "first commit"
git branch -M main
git remote add origin https://github.com/ТВОЙ_ЮЗЕР/имя-репо.git
git push -u origin main
```

> Нужен установленный Git for Windows. Если git в консоли нет — поставь с git-scm.com
> или используй **GitHub Desktop** (GUI): добавь папку, опубликуй репозиторий.

> `.gitignore` уже настроен: `.env`, посты и мусор в git не попадут (ключи заведём
> в Render отдельно).

---

## 2. Создай сервис на Render

1. Зайди на **render.com** → **Sign in with GitHub**.
2. **New → Web Service** → выбери свой репозиторий.

---

## 3. Настройки сервиса

| Поле | Значение |
|---|---|
| Name | `intensive` |
| Runtime | Python 3 |
| Build Command | `pip install -r requirements.txt` |
| Start Command | `gunicorn -w 1 -b 0.0.0.0:$PORT app:app` |
| Plan | **Free** |

---

## 4. Переменные окружения (ключи)

Вкладка **Environment → Add Environment Variable**. Добавь (значения возьми из своего
локального `.env`):

| Ключ | Что это |
|---|---|
| `PROXY_API_KEY` | ключ ProxyAPI |
| `TELEGRAM_BOT_TOKEN` | токен Telegram-бота |
| `TELEGRAM_CHAT_ID` | id канала (напр. `-100...`) |
| `TAVILY_API_KEY` | ключ Tavily |
| `SECRET_KEY` | любая случайная строка (сессии) |
| `CRON_TOKEN` | любая случайная строка (защита `/cron`) |
| `ADMIN_PASSWORD` | пароль администратора (защита генератора, удаления, отложенных постов) |

> `PYTHON_VERSION` Render ставит сам (3.11+), ничего менять не нужно.

---

## 5. Deploy

Нажми **Create Web Service**. Render соберёт и запустит проект — сайт будет на
`https://intensive.onrender.com` (или твоём поддомене).

Проверь лог на вкладке **Logs** — должна быть строка про запуск gunicorn без ошибок.

---

## 6. Настрой cron-job.org (планировщик)

1. Зайди на **cron-job.org**, зарегистрируйся (бесплатно).
2. **Create cronjob**:
   - **URL**: `https://intensive.onrender.com/cron?token=ТВОЙ_CRON_TOKEN`
   - **Schedule**: каждые **5 минут**
3. Сохрани.

Теперь каждые 5 минут endpoint `/cron` будет:
- публиковать отложенные посты (сайт + Telegram);
- повторять отправку в Telegram постов, которые не ушли сразу.

Это же не даёт бесплатному сервису Render «заснуть».

---

## Если сайт не открывается без VPN

У части российских провайдеров режется IP-диапазон Render (`216.24.57.x`,
порт 443), поэтому `https://*.onrender.com` не грузится без VPN. Это не
ошибка сайта. Бесплатное решение — поставить сайт за Cloudflare Worker:
см. [`deploy/CLOUDFLARE-PROXY.md`](deploy/CLOUDFLARE-PROXY.md).

После деплоя воркера сайт доступен и по зеркальному адресу
`https://factoring-showcase.<аккаунт>.workers.dev` — без VPN, из любой сети.
Оба адреса обслуживает один и тот же сервис на Render.

---

## Примечания

- **Задержка планировщика** — до 5 минут (пока придёт cron-пинг). Для демо нормально.
- **Холодный старт** — если сайтом не пользовались 15 минут, первый запрос может
  открываться ~30–60 сек. Пинг cron-job.org держит сервис «тёплым».
- Данные (посты, отложенные, очередь) хранятся в JSON-файлах — на Render бесплатном
  файловая система эфемерная (пересоздаётся при каждом деплое/рестарте). Для постоянного
  хранения данных нужен внешний диск/БД — для демо не критично.
