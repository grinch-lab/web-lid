# Обход блокировки Render без VPN (Cloudflare Worker)

> **Статус на 30.11.2026: не задеплоено.** Регистрация на cloudflare.com не
> проходила, поэтому воркер не создан и зеркального адреса нет. Инструкция
> оставлена на будущее — код и настройки готовы, нужен только аккаунт.

## В чём проблема

Сайт на Render жив, но у ряда российских провайдеров режется IP-диапазон
Render (`216.24.57.x`, порт 443). Поэтому `https://*.onrender.com` не
открывается без VPN, хотя сам сайт работает.

Проверено с проблемной сети:

| Проверка | Результат |
|---|---|
| HTTP (порт 80) до IP Render | `301 → https://intensive-rvxp.onrender.com/` — сайт есть |
| HTTPS (443) до IP Render | обрыв TLS (`Connection reset`) |
| HTTPS до обычных IP Cloudflare (`corsproxy.io`, `workers.dev`) | `200 OK` |

Вывод: нужен посредник на «обычном» IP Cloudflare. Ниже — бесплатный
Cloudflare Worker, который отдаёт сайт со своего адреса, а к Render
обращается уже из сети Cloudflare.

Итоговый адрес будет вида `https://factoring-showcase.<ваш-аккаунт>.workers.dev`.

---

## Вариант 1. Через веб-панель (ничего устанавливать не нужно)

1. Зарегистрируйтесь на **cloudflare.com** (бесплатно, карта не нужна).
2. Слева: **Workers & Pages** → **Create** → **Worker**.
3. Имя: `factoring-showcase` → **Deploy** (создастся стандартный «Hello World»).
4. Нажмите **Edit code**, удалите всё содержимое и вставьте код из
   [`deploy/cloudflare-proxy/worker.js`](cloudflare-proxy/worker.js).
5. **Deploy**.
6. Вверху появится адрес вида
   `https://factoring-showcase.имя-аккаунта.workers.dev` — откройте его **без VPN**.

Проверьте: главная, калькулятор, вход в админку, генерация поста.
Сессии (cookie) прокси поддерживает.

---

## Вариант 2. Через CLI (wrangler)

```powershell
npm install -g wrangler
cd deploy\cloudflare-proxy
wrangler login
wrangler deploy
```

`wrangler` выведет готовый адрес `https://factoring-showcase.*.workers.dev`.

---

## Если адрес сайта на Render изменится

Откройте `deploy/cloudflare-proxy/worker.js` и поменяйте строку:

```js
const ORIGIN = "https://intensive-rvxp.onrender.com";
```

Затем **Deploy** ещё раз.

---

## Ограничения и важные моменты

- **Бесплатный тариф Workers** — 100 000 запросов в сутки, карта не нужна.
- **Render free засыпает** через ~15 минут простоя: первый заход после сна
  может занять 30–60 секунд. Прокси это не ускоряет — он просто ждёт ответ.
- **Данные по-прежнему эфемерны**: на free-плане Render JSON-файлы
  (`posts.json`, `scheduled.json`, `telegram_pending.json`) стираются при
  рестарте/деплое. Для постоянного хранения нужен диск/БД или другой хостинг.
- **Планировщик** (`/cron` от cron-job.org) продолжает работать как раньше,
  но лучше перевесить cron-job.org на адрес прокси — тогда пинг не будет
  зависеть от блокировки.
- Адрес `*.workers.dev` можно позже заменить на свой домен: в настройках
  Worker → **Settings → Domains & Routes → Add custom domain**
  (домен должен быть на Cloudflare).

---

## Альтернатива: перенос на VPS (надёжнее)

Прокси решает именно блокировку, но не решает сон free-плана и потерю
данных. Если сайт нужен стабильно и с сохранением постов, лучше перенести
его на VPS — инструкция уже есть в [`DEPLOY-LINUX.md`](../DEPLOY-LINUX.md),
systemd-юниты лежат в `deploy/`.

Подойдёт недорогой российский VPS (Timeweb, Beget, reg.ru и т.п.,
~200–400 ₽/мес): сайт будет открываться без VPN и без Cloudflare,
планировщик работает 24/7, данные не стираются.
