# Деплой на Linux VPS (Ubuntu)

Как развернуть сайт на сервере с Ubuntu (DigitalOcean, AWS, VK Cloud, Timeweb и т.п.).

Схема: **gunicorn** отдаёт сайт, а **отдельный процесс `worker.py`** выполняет фоновые задачи
(отложенные посты + очередь повторной отправки в Telegram). Оба запускаются как systemd-службы.

---

## 1. Системные пакеты

```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip git
```

Проверка: `python3 --version` (нужно 3.10+).

---

## 2. Загрузить проект на сервер

Скопируй папку проекта на сервер. Варианты:

**Через scp/rsync (с твоего Windows/локального ПК):**

```bash
scp -r C:\путь\к\Intensive_website ubuntu@IP_сервера:/home/ubuntu/intensive
```

или, если сервер уже частично залит:

```bash
rsync -av --exclude venv --exclude __pycache__ C:\путь\к\Intensive_website/ ubuntu@IP_сервера:/home/ubuntu/intensive/
```

**Через git** (если заведёшь репозиторий):

```bash
cd /home/ubuntu
git clone <ссылка-на-репозиторий> intensive
```

> ⚠️ Файл **`.env`** в git не попадает. После загрузки создай его на сервере
> и впиши ключи (см. шаг 4).

---

## 3. Виртуальное окружение и зависимости

```bash
cd /home/ubuntu/intensive
python3 -m venv venv
venv/bin/pip install --upgrade pip
venv/bin/pip install -r requirements.txt
```

---

## 4. Ключи

Создай файл `.env` в папке проекта:

```bash
nano /home/ubuntu/intensive/.env
```

Содержимое:

```env
PROXY_API_KEY=sk-...
TELEGRAM_BOT_TOKEN=...
TELEGRAM_CHAT_ID=-100...
TAVILY_API_KEY=tvly-...
```

И задай `SECRET_KEY` (ключ сессии) — отредактируй строку `Environment=SECRET_KEY=...`
в файле `deploy/intensive-web.service` (см. шаг 5), либо оставь демо-ключ для теста.

---

## 5. Установка systemd-служб

Отредактируй в обоих файлах `deploy/*.service` пути и пользователя, если они отличаются
(по умолчанию — `ubuntu` и `/home/ubuntu/intensive`).

```bash
cd /home/ubuntu/intensive
sudo cp deploy/intensive-web.service /etc/systemd/system/
sudo cp deploy/intensive-worker.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now intensive-web intensive-worker
```

---

## 6. Проверка

```bash
sudo systemctl status intensive-web
sudo systemctl status intensive-worker
curl http://localhost:8000
```

Логи:

```bash
journalctl -u intensive-web -f
journalctl -u intensive-worker -f
```

---

## 7. Открыть порт в файрволе

```bash
sudo ufw allow 8000/tcp
```

После этого сайт доступен по адресу `http://IP_сервера:8000`.

---

## 8. Домен и HTTPS (опционально, но желательно)

Чтобы сайт был на `http://твой-домен` и `https://`:

```bash
sudo apt install -y nginx certbot python3-certbot-nginx
```

Пример конфига `/etc/nginx/sites-available/intensive`:

```nginx
server {
    listen 80;
    server_name твой-домен.ru;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }
}
```

```bash
sudo ln -s /etc/nginx/sites-available/intensive /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl reload nginx
sudo certbot --nginx -d твой-домен.ru
```

Если используешь nginx, можно закрыть порт 8000 снаружи и оставить gunicorn на `127.0.0.1`
(в `intensive-web.service` поменяй `-b 0.0.0.0:8000` на `-b 127.0.0.1:8000`).

---

## Примечания

- **Отложенные посты** и **повторная отправка в Telegram** работают, пока запущена служба `intensive-worker`.
- Данные хранятся в JSON-файлах (`posts.json`, `scheduled.json`, `telegram_pending.json`) — для одного процесса/пользователя достаточно. Для многопользовательского продакшена стоит перейти на базу данных.
- В коде отключена проверка SSL-сертификатов (`_SSL_CONTEXT` в `ai_client.py`) — на сервере без антивируса-перехватчика проверку можно вернуть.
