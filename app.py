# -*- coding: utf-8 -*-
"""
Факторинговый сайт «Интенсив» — главный файл приложения.

Как запустить:
    pip install flask
    python app.py

После запуска откройте в браузере: http://127.0.0.1:5000

Демо-доступ в личный кабинет (вход по ИНН):
    Поставщик: 7701234567  (ООО «Северный Альянс»)
    Покупатель: 7807654321  (АО «Гранд Ритейл»)
"""

from flask import (
    Flask,
    abort,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

import os
import uuid
from datetime import datetime
from functools import wraps

from data import (
    COMPANY,
    COMPARISON_ROWS,
    DEFAULT_SPREAD,
    FACTORING_TYPES,
    KEY_RATE,
    MATERIALS,
    RATE_OPTIONS,
    SPREAD_MAX,
    USERS,
    STATUS_COLORS,
    get_categories,
    get_material,
    get_types,
    get_user,
)

# Модуль keyrate.py сам ходит на сайт Банка России и отдаёт актуальную ставку
from keyrate import get_key_rate

# Генератор постов: нейросеть через ProxyAPI, настроения и стиль текста
from postgen import (
    AUTHOR,
    DEFAULT_MODEL,
    MAX_POST_CHARS,
    MOODS,
    finalize_post,
    generate_post,
)

# Проверка, настроен ли ключ ProxyAPI (чтобы показать режим в интерфейсе)
from ai_client import is_configured, load_env

# Публикация постов в AI-дайджест (хранение в posts.json, без базы данных)
from posts_store import add_post, delete_post as remove_post, get_post, load_posts

# Публикация в Telegram-канал и отложенные посты
import telegram
import scheduler

# Создаём приложение Flask
app = Flask(__name__)

# Ключ нужен, чтобы работала сессия (вход в личный кабинет).
# В продакшене задавайте через переменную окружения SECRET_KEY.
app.secret_key = os.environ.get("SECRET_KEY", "intensive-demo-secret-key")

# Пароль администратора: защищает «хозяйские» страницы (генератор, удаление,
# отложенные посты). Если ADMIN_PASSWORD пустой — защита выключена (локальная
# разработка). Задаётся в переменной окружения (на Render) или в .env.
load_env()
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "").strip()


# --------------------------------------------------------------------------
# Черновик поста (серверное хранилище)
# --------------------------------------------------------------------------
# Готовый пост храним на сервере, а не в cookie-сессии: пост длинный (русский
# текст + источники) и может не влезть в лимит браузера на размер cookie (~4 КБ).
# В сессию кладём только короткий id, по которому находим пост в словаре ниже.
_drafts = {}


def _save_draft(post):
    """Кладёт пост в черновик и возвращает его (id переиспользуется, если есть)."""
    draft_id = session.get("draft_id") or uuid.uuid4().hex[:8]
    _drafts[draft_id] = post
    session["draft_id"] = draft_id
    return post


def _load_draft():
    """Возвращает пост из черновика или None, если его нет."""
    return _drafts.get(session.get("draft_id"))


def _clear_draft():
    """Убирает черновик из памяти и сессии."""
    _drafts.pop(session.get("draft_id"), None)
    session.pop("draft_id", None)


# --------------------------------------------------------------------------
# Вспомогательные функции
# --------------------------------------------------------------------------

def current_user():
    """Возвращает данные вошедшего пользователя или None, если он не вошёл."""
    inn = session.get("inn")
    if inn:
        return USERS.get(inn)
    return None


def is_admin():
    """Возвращает True, если текущая сессия — администратор."""
    return bool(session.get("admin"))


def admin_required(view):
    """Декоратор: пропускает только администратора.

    Если ADMIN_PASSWORD не задан — защита выключена (режим разработки),
    и страница открывается без пароля.
    """
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not ADMIN_PASSWORD or is_admin():
            return view(*args, **kwargs)
        return redirect(url_for("admin_login"))
    return wrapped


@app.context_processor
def inject_globals():
    """Добавляет общие переменные во все шаблоны (current_user, ставки)."""
    # Ключевая ставка — всегда актуальная (с сайта Банка России)
    key = get_key_rate(KEY_RATE)

    return {
        "current_user": current_user(),
        "is_admin": is_admin(),
        "STATUS_COLORS": STATUS_COLORS,
        "KEY_RATE": key["value"],       # сама ставка, например 14.0
        "KEY_RATE_DATE": key["date"],   # дата, с которой она действует
        "KEY_RATE_LIVE": key["live"],   # True — данные с сайта ЦБ РФ
        "RATE_OPTIONS": RATE_OPTIONS,   # быстрые тарифы (кнопки)
        "SPREAD_MAX": SPREAD_MAX,       # максимальная надбавка к ключу
        "DEFAULT_SPREAD": DEFAULT_SPREAD,
    }


# --------------------------------------------------------------------------
# Страницы сайта
# --------------------------------------------------------------------------

@app.route("/")
def index():
    """Главная страница."""
    # На главной показываем три свежих материала дайджеста
    featured = MATERIALS[:3]
    return render_template("index.html", featured=featured, types=FACTORING_TYPES[:3])


@app.route("/types")
def types():
    """Виды факторинга: описание, особенности и ограничения."""
    return render_template(
        "types.html",
        types=FACTORING_TYPES,
        comparison=COMPARISON_ROWS,
    )


@app.route("/company")
def company():
    """Информация о факторинговой компании."""
    return render_template(
        "company.html",
        company=COMPANY,
        types=FACTORING_TYPES,
    )


@app.route("/digest")
def digest():
    """AI-дайджест: все материалы с фильтрами по рубрикам."""
    return render_template(
        "digest.html",
        materials=MATERIALS,
        posts=load_posts(),          # посты, опубликованные через генератор
        categories=get_categories(),
    )


@app.route("/posts")
def posts():
    """Только посты владельца сайта, без материалов дайджеста."""
    return render_template("posts.html", posts=load_posts())


def _publish_to_telegram(post):
    """Отправляет пост в Telegram-канал. Возвращает сообщение для пользователя.

    Если Telegram недоступен (нет ключей или связи/прокси), пост ставится в
    очередь и будет отправлен автоматически, когда связь появится.
    """
    try:
        telegram.publish_post(post)
        return "Пост опубликован на сайте и отправлен в Telegram-канал."
    except telegram.TelegramError as error:
        scheduler.add_pending_tg(post)
        return ("Пост опубликован на сайте. Telegram сейчас недоступен (%s). "
                "Отправим в канал автоматически, когда связь появится." % error)


@app.route("/generator", methods=["GET", "POST"])
@admin_required
def generator():
    """Генератор постов: нейросеть ищет информацию и пишет пост, текст можно
    отредактировать, опубликовать сразу (сайт + Telegram) или отложить."""
    # Список настроений передаём в шаблон, чтобы кнопки рисовались из MOODS
    moods = [
        {"key": key, "title": mood["title"], "hint": mood["hint"], "emoji": mood["emoji"]}
        for key, mood in MOODS.items()
    ]

    # Значения формы по умолчанию. Тему оставляем пустой — пользователь вводит сам.
    form = {
        "topic": "",
        "mood": "business",
    }
    # Готовый пост лежит в серверном черновике (_drafts), в сессии — только его id
    post = _load_draft()

    if request.method == "POST":
        action = request.form.get("action", "generate")

        # --- Сформировать пост ---
        if action == "generate":
            form["topic"] = request.form.get("topic", "").strip()
            form["mood"] = request.form.get("mood", "business")

            if not form["topic"]:
                flash("Напишите тему поста — например, «кассовый разрыв из-за отсрочки».", "error")
                _clear_draft()
                return render_template(
                    "generator.html",
                    moods=moods,
                    form=form,
                    post=None,
                    max_chars=MAX_POST_CHARS,
                    ai_ready=is_configured(),
                    tg_ready=telegram.is_configured(),
                )

            # Ключевую ставку берём из контекста (она всегда актуальная, с сайта ЦБ РФ)
            key_rate = get_key_rate(KEY_RATE)["value"]

            post = generate_post(
                topic=form["topic"],
                mood_key=form["mood"],
                key_rate=key_rate,
            )
            _save_draft(post)

        # --- Сохранить правки (кнопка «Сохранить» в режиме редактирования) ---
        elif action == "save":
            if not post:
                flash("Сначала сформируйте пост, а потом сохраняйте.", "error")
            else:
                post = finalize_post(
                    post,
                    request.form.get("post_title", ""),
                    request.form.get("post_text", ""),
                )
                _save_draft(post)
                flash("Правки сохранены.", "success")

        # --- Опубликовать сразу или отложить ---
        elif action in ("publish", "schedule"):
            if not post:
                flash("Сначала сформируйте пост, а потом публикуйте.", "error")
            else:
                # Применяем правки из формы (заголовок и текст)
                post = finalize_post(
                    post,
                    request.form.get("post_title", ""),
                    request.form.get("post_text", ""),
                )
                _save_draft(post)

                if action == "publish":
                    add_post(post)  # сохраняем в posts.json
                    message = _publish_to_telegram(post)
                    _clear_draft()
                    if message:
                        category = "success" if "отправлен в Telegram" in message else "error"
                        flash(message, category)
                    return redirect(url_for("posts"))

                # --- Отложенная публикация ---
                schedule_at = request.form.get("schedule_at", "")
                publish_at = None
                if schedule_at:
                    try:
                        publish_at = datetime.strptime(schedule_at, "%Y-%m-%dT%H:%M")
                    except ValueError:
                        publish_at = None

                if not publish_at:
                    flash("Укажите дату и время отложенной публикации.", "error")
                elif publish_at <= datetime.now():
                    flash("Время публикации уже прошло — поставьте будущее время.", "error")
                else:
                    scheduler.add_scheduled(post, publish_at)
                    _clear_draft()
                    flash("Пост отложен на %s." % publish_at.strftime("%d.%m.%Y %H:%M"), "success")
                    return redirect(url_for("scheduled"))

        # --- Очистить готовый пост ---
        elif action == "clear":
            _clear_draft()
            return redirect(url_for("generator"))

    return render_template(
        "generator.html",
        moods=moods,
        form=form,
        post=post,
        max_chars=MAX_POST_CHARS,
        author=AUTHOR,
        ai_ready=is_configured(),
        tg_ready=telegram.is_configured(),
    )


@app.route("/scheduled", methods=["GET", "POST"])
@admin_required
def scheduled():
    """Отложенные посты: список и отмена публикации."""
    if request.method == "POST":
        post_id = request.form.get("post_id", "")
        if post_id and scheduler.remove_scheduled(post_id):
            flash("Отложенная публикация отменена.", "success")
        return redirect(url_for("scheduled"))
    return render_template("scheduled.html", posts=scheduler.load_scheduled())


@app.route("/cron")
def cron():
    """Запускает фоновые задачи по HTTP-запросу.

    Для бесплатного хостинга (Render), где нет постоянного фонового процесса:
    внешний сервис cron-job.org дёргает этот endpoint раз в несколько минут,
    чтобы публиковать отложенные посты и повторять отправку в Telegram.

    Необязательная защита токеном: задайте CRON_TOKEN в переменных окружения
    и вызывайте /cron?token=<значение>.
    """
    token = os.environ.get("CRON_TOKEN", "")
    if token and request.args.get("token") != token:
        return "forbidden", 403

    published, failed = scheduler.publish_due()
    sent, left = scheduler.retry_pending_tg()
    return ("ok: scheduled_published=%d scheduled_failed=%d "
            "telegram_sent=%d telegram_left=%d" % (published, failed, sent, left))


@app.route("/post/<post_id>")
def post(post_id):
    """Страница опубликованного поста."""
    item = get_post(post_id)
    if item is None:
        abort(404)  # такого поста нет — показываем страницу 404
    return render_template("post.html", item=item)


@app.route("/admin", methods=["GET", "POST"])
def admin_login():
    """Вход администратора по паролю (защита хозяйских страниц)."""
    if not ADMIN_PASSWORD:
        # Пароль не задан — защита выключена, сразу входим
        session["admin"] = True
        return redirect(url_for("generator"))

    error = None
    if request.method == "POST":
        if request.form.get("password", "") == ADMIN_PASSWORD:
            session["admin"] = True
            return redirect(url_for("generator"))
        error = "Неверный пароль."

    return render_template("admin_login.html", error=error)


@app.route("/admin/logout")
def admin_logout():
    """Выход администратора."""
    session.pop("admin", None)
    return redirect(url_for("index"))


@app.route("/post/<post_id>/delete", methods=["POST"])
@admin_required
def delete_post(post_id):
    """Удаляет пост из AI-дайджеста (доступно модератору сайта)."""
    if remove_post(post_id):
        flash("Пост удалён.", "success")
    else:
        flash("Пост не найден.", "error")
    return redirect(url_for("posts"))


@app.route("/material/<int:material_id>")
def material(material_id):
    """Страница одного материала."""
    item = get_material(material_id)
    if item is None:
        abort(404)  # материала нет — показываем страницу 404
    # Для блока «Читайте также» берём два других материала
    related = [m for m in MATERIALS if m["id"] != material_id][:2]
    return render_template("material.html", item=item, related=related)


@app.route("/login", methods=["GET", "POST"])
def login():
    """Вход в личный кабинет по ИНН компании."""
    error = None

    if request.method == "POST":
        inn = request.form.get("inn", "").strip()
        user = get_user(inn)

        if user is None:
            error = "Компания с таким ИНН не найдена. Проверьте номер или воспользуйтесь демо-доступом."
        else:
            session["inn"] = user["inn"]
            return redirect(url_for("cabinet"))

    return render_template("login.html", error=error)


@app.route("/logout")
def logout():
    """Выход из личного кабинета."""
    session.pop("inn", None)
    return redirect(url_for("index"))


@app.route("/cabinet")
def cabinet():
    """Личный кабинет. У поставщика и покупателя он разный."""
    user = current_user()
    if user is None:
        # Не вошёл — отправляем на страницу входа
        return redirect(url_for("login"))
    return render_template("cabinet.html", user=user)


# --------------------------------------------------------------------------
# Обработка ошибки 404
# --------------------------------------------------------------------------

@app.errorhandler(404)
def page_not_found(error):
    return render_template("404.html"), 404


# --------------------------------------------------------------------------
# Запуск сервера
# --------------------------------------------------------------------------

if __name__ == "__main__":
    debug = True
    # Планировщик отложенных постов запускаем один раз — в рабочем процессе
    # (при debug=True Werkzeug перезапускает сервер во «втором» процессе).
    if not debug or os.environ.get("WERKZEUG_RUN_MAIN") == "true":
        scheduler.start_scheduler()
    app.run(debug=debug)
