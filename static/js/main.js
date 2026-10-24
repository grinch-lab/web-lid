/* ==========================================================================
   ИНТЕНСИВ — скрипты сайта
   Каждый блок подписан комментарием, чтобы было понятно, что он делает.
   ========================================================================== */

// Отмечаем, что JavaScript работает — CSS использует это для анимаций появления.
document.documentElement.classList.add("js");


/* --------------------------------------------------------------------------
   1. Мобильное меню (бургер)
   -------------------------------------------------------------------------- */
const burger = document.getElementById("burger");
const nav = document.getElementById("nav");

if (burger && nav) {
    burger.addEventListener("click", function () {
        burger.classList.toggle("is-open");
        nav.classList.toggle("is-open");
        burger.setAttribute("aria-expanded", burger.classList.contains("is-open"));
    });

    // Закрываем меню, если кликнули по ссылке
    nav.querySelectorAll("a").forEach(function (link) {
        link.addEventListener("click", function () {
            burger.classList.remove("is-open");
            nav.classList.remove("is-open");
            burger.setAttribute("aria-expanded", "false");
        });
    });
}


/* --------------------------------------------------------------------------
   2. Тень у шапки при прокрутке
   -------------------------------------------------------------------------- */
const header = document.getElementById("header");

if (header) {
    window.addEventListener("scroll", function () {
        header.classList.toggle("is-scrolled", window.scrollY > 12);
    });
}


/* --------------------------------------------------------------------------
   3. Появление блоков при прокрутке
   -------------------------------------------------------------------------- */
const revealBlocks = document.querySelectorAll(".reveal");

if ("IntersectionObserver" in window) {
    const revealObserver = new IntersectionObserver(function (entries) {
        entries.forEach(function (entry) {
            if (entry.isIntersecting) {
                entry.target.classList.add("is-visible");
                revealObserver.unobserve(entry.target);
            }
        });
    }, { threshold: 0.12 });

    revealBlocks.forEach(function (block) {
        revealObserver.observe(block);
    });
} else {
    // Если браузер не поддерживает IntersectionObserver — просто показываем всё
    revealBlocks.forEach(function (block) {
        block.classList.add("is-visible");
    });
}


/* --------------------------------------------------------------------------
   4. Счётчики, которые растут при появлении
   -------------------------------------------------------------------------- */
function animateCounter(element) {
    const target = parseFloat(element.dataset.target);
    const decimals = parseInt(element.dataset.decimals || "0", 10);
    const duration = 1400; // длительность анимации в миллисекундах
    const startTime = performance.now();

    function step(now) {
        const progress = Math.min((now - startTime) / duration, 1);
        // Плавное замедление к концу
        const eased = 1 - Math.pow(1 - progress, 3);
        const value = (target * eased).toFixed(decimals);
        element.textContent = value.replace(".", ",");
        if (progress < 1) {
            requestAnimationFrame(step);
        }
    }

    requestAnimationFrame(step);
}

const counters = document.querySelectorAll(".counter");

if ("IntersectionObserver" in window) {
    const counterObserver = new IntersectionObserver(function (entries) {
        entries.forEach(function (entry) {
            if (entry.isIntersecting) {
                animateCounter(entry.target);
                counterObserver.unobserve(entry.target);
            }
        });
    }, { threshold: 0.5 });

    counters.forEach(function (counter) {
        counterObserver.observe(counter);
    });
}


/* --------------------------------------------------------------------------
   5. Калькулятор стоимости факторинга
   --------------------------------------------------------------------------
   Ключевую ставку вшивает сервер: он берёт её с сайта Банка России.
   Мы её не меняем — только показываем. А вот надбавку к ключу (ставку
   факторинга) можно выбрать как угодно: ползунком или быстрыми тарифами.

   Считаем так:
     ставка    = ключевая ставка ЦБ + выбранная надбавка
     выплата   = сумма счёта × коэффициент финансирования
     комиссия  = сумма счёта × ставка × дни / 365
     к выплате = выплата − комиссия
   -------------------------------------------------------------------------- */
const sumRange = document.getElementById("sumRange");
const daysRange = document.getElementById("daysRange");
const kfRange = document.getElementById("kfRange");
const spreadRange = document.getElementById("spreadRange");
const keyBox = document.getElementById("keyRateBox");
const presetBox = document.getElementById("ratePresets");

// Актуальная ключевая ставка ЦБ РФ (её положил в страницу сервер)
const KEY_RATE = keyBox ? Number(keyBox.dataset.keyRate) : 0;

function formatMoney(number) {
    // 3000000 -> "3 000 000 ₽"
    return Math.round(number).toLocaleString("ru-RU") + " ₽";
}

function formatPercent(number) {
    // 18 -> "18,00 %"
    return number.toFixed(2).replace(".", ",") + " %";
}

function formatSpread(number) {
    // 4 -> "+4,0 п.п."
    return "+" + number.toFixed(1).replace(".", ",") + " п.п.";
}

function formatDate(days) {
    // Показываем дату, когда покупатель вернёт деньги
    const date = new Date();
    date.setDate(date.getDate() + Number(days));
    return date.toLocaleDateString("ru-RU", { day: "numeric", month: "long", year: "numeric" });
}

// Подставляем правильное окончание: 1 день, 2 дня, 5 дней
function plural(number, one, few, many) {
    const mod10 = number % 10;
    const mod100 = number % 100;
    if (mod10 === 1 && mod100 !== 11) return one;
    if (mod10 >= 2 && mod10 <= 4 && (mod100 < 12 || mod100 > 14)) return few;
    return many;
}

// Удобная запись значения в элемент с нужным id
function setText(id, value) {
    const element = document.getElementById(id);
    if (element) {
        element.textContent = value;
    }
}

// Подсвечиваем быстрый тариф, который совпадает с выбранной надбавкой.
// Если надбавка своя — показываем плашку «свой вариант».
function markActivePreset(spread) {
    if (!presetBox) {
        return;
    }

    let matched = false;
    presetBox.querySelectorAll(".calc__preset").forEach(function (button) {
        const isActive = Math.abs(Number(button.dataset.spread) - spread) < 0.001;
        if (isActive) {
            matched = true;
        }
        button.classList.toggle("is-active", isActive);
    });

    const custom = document.getElementById("presetCustom");
    if (custom) {
        custom.hidden = matched;
    }
}

function updateCalculator() {
    if (!sumRange || !daysRange || !kfRange || !spreadRange) {
        return;
    }

    const sum = Number(sumRange.value);
    const days = Number(daysRange.value);
    const key = KEY_RATE;                          // актуальная ключевая ставка ЦБ РФ
    const spread = Number(spreadRange.value) || 0; // надбавка к ключу
    const rate = key + spread;                      // ставка факторинга
    const kf = Number(kfRange.value) / 100;         // коэффициент финансирования

    const fee = sum * (rate / 100) * (days / 365);  // комиссия фактора
    const advance = sum * kf;                       // выплата по коэффициенту
    const rest = sum - advance;                     // удержится до оплаты покупателем
    let net = advance - fee;                        // получите на счёт

    // Предупреждаем, если комиссия больше выплаты
    const warn = document.getElementById("calcWarn");
    const warnBase = warn ? warn.textContent.trim() : "";
    let warnText = "";

    if (net < 0) {
        net = 0;
        warnText = "При таких условиях комиссия съедает всю выплату. " +
                   "Увеличьте коэффициент финансирования или сократите отсрочку.";
    }

    if (warn) {
        // Если сервер предупредил о запасном значении ключа — не затираем его текст
        warn.hidden = !warnText && !warnBase;
        warn.textContent = warnText || warnBase;
    }

    setText("sumOut", formatMoney(sum));
    setText("daysOut", days + " " + plural(days, "день", "дня", "дней"));
    setText("keyOut", formatPercent(key));
    setText("rateOut", formatPercent(rate));
    setText("spreadOut", formatSpread(spread));
    setText("kfOut", Math.round(kf * 100) + " %");
    setText("kfRowOut", Math.round(kf * 100) + " %");

    setText("grossOut", formatMoney(sum));
    setText("advanceOut", formatMoney(advance));
    setText("feeOut", formatMoney(fee));
    setText("keyRowOut", formatPercent(key));
    setText("rateRowOut", formatPercent(rate));
    setText("restOut", formatMoney(rest));
    setText("netOut", formatMoney(net));
    setText("dateOut", formatDate(days));

    setText(
        "rateNote",
        "Итоговая ставка: " + formatPercent(rate) + " годовых — это ключ " +
        formatPercent(key) + " " + formatSpread(spread)
    );

    markActivePreset(spread);
}

if (sumRange) {
    sumRange.addEventListener("input", updateCalculator);
    daysRange.addEventListener("input", updateCalculator);
    kfRange.addEventListener("input", updateCalculator);
    spreadRange.addEventListener("input", updateCalculator);

    // Быстрые тарифы: нажали кнопку — поставили нужную надбавку
    if (presetBox) {
        presetBox.querySelectorAll(".calc__preset").forEach(function (button) {
            button.addEventListener("click", function () {
                spreadRange.value = button.dataset.spread;
                updateCalculator();
            });
        });
    }

    updateCalculator();
}


/* --------------------------------------------------------------------------
   6. Фильтры и поиск в дайджесте
   -------------------------------------------------------------------------- */
const filtersBox = document.getElementById("filters");
const searchInput = document.getElementById("digestSearch");
const digestCards = document.querySelectorAll("#digestGrid .card");
const digestEmpty = document.getElementById("digestEmpty");
const digestCount = document.getElementById("digestCount");
const resetButton = document.getElementById("resetFilters");

let activeFilter = "Все";

function applyDigestFilters() {
    const query = (searchInput ? searchInput.value : "").trim().toLowerCase();
    let visible = 0;

    digestCards.forEach(function (card) {
        const cardCategory = card.dataset.category;
        const cardText = card.dataset.title || "";

        const matchesFilter = activeFilter === "Все" || cardCategory === activeFilter;
        const matchesSearch = query === "" || cardText.includes(query);

        if (matchesFilter && matchesSearch) {
            card.classList.remove("is-hidden");
            card.classList.add("is-visible");
            visible += 1;
        } else {
            card.classList.add("is-hidden");
        }
    });

    if (digestEmpty) {
        digestEmpty.hidden = visible !== 0;
    }

    if (digestCount) {
        digestCount.textContent = "Показано " + visible + " " + plural(visible, "материал", "материала", "материалов");
    }
}

if (filtersBox) {
    filtersBox.addEventListener("click", function (event) {
        const button = event.target.closest(".filter");
        if (!button) return;

        filtersBox.querySelectorAll(".filter").forEach(function (item) {
            item.classList.remove("is-active");
        });
        button.classList.add("is-active");
        activeFilter = button.dataset.filter;
        applyDigestFilters();
    });
}

if (searchInput) {
    searchInput.addEventListener("input", applyDigestFilters);
}

if (resetButton) {
    resetButton.addEventListener("click", function () {
        activeFilter = "Все";
        if (searchInput) searchInput.value = "";
        filtersBox.querySelectorAll(".filter").forEach(function (item, index) {
            item.classList.toggle("is-active", index === 0);
        });
        applyDigestFilters();
    });
}


/* --------------------------------------------------------------------------
   7. Вкладки в личном кабинете
   -------------------------------------------------------------------------- */
const tabsBox = document.getElementById("tabs");

if (tabsBox) {
    tabsBox.addEventListener("click", function (event) {
        const button = event.target.closest(".tab-btn");
        if (!button) return;

        // Убираем подсветку со всех кнопок
        tabsBox.querySelectorAll(".tab-btn").forEach(function (item) {
            item.classList.remove("is-active");
        });
        button.classList.add("is-active");

        // Показываем нужную панель
        document.querySelectorAll(".tab-panel").forEach(function (panel) {
            panel.classList.toggle("is-active", panel.id === button.dataset.tab);
        });
    });
}


/* --------------------------------------------------------------------------
   8. Проверка ИНН на странице входа
   -------------------------------------------------------------------------- */
const loginForm = document.getElementById("loginForm");
const innInput = document.getElementById("inn");
const innHint = document.getElementById("innHint");

if (loginForm && innInput) {
    // Оставляем только цифры
    innInput.addEventListener("input", function () {
        innInput.value = innInput.value.replace(/\D/g, "");
    });

    loginForm.addEventListener("submit", function (event) {
        const value = innInput.value;

        if (value.length !== 10 && value.length !== 12) {
            event.preventDefault();
            innInput.classList.add("is-error");
            if (innHint) {
                innHint.textContent = "ИНН должен содержать 10 или 12 цифр";
                innHint.style.color = "#C0261A";
            }
        } else {
            innInput.classList.remove("is-error");
        }
    });
}


/* --------------------------------------------------------------------------
   9. Генератор постов: копирование и очистка
   --------------------------------------------------------------------------
   Кнопка «Скопировать пост» берёт текст из блока #postText (на странице
   генератора) или из скрытого <textarea> (на странице поста) и кладёт его
   в буфер обмена. После этого показываем сообщение «Пост скопирован».
   -------------------------------------------------------------------------- */
const copyButton = document.getElementById("copyPost");

if (copyButton) {
    copyButton.addEventListener("click", function () {
        // Текст поста берём из блока по id, который указан в data-copy-target
        const targetId = copyButton.dataset.copyTarget || "postText";
        const target = document.getElementById(targetId);
        const text = target ? target.value || target.textContent : "";
        const message = copyButton.dataset.title || "Пост скопирован";

        if (!text.trim()) {
            showToast("Сначала сформируйте пост.");
            return;
        }

        // navigator.clipboard работает только на https и localhost,
        // поэтому есть запасной способ через временный textarea
        if (navigator.clipboard && window.isSecureContext) {
            navigator.clipboard.writeText(text).then(function () {
                showToast(message);
            }).catch(function () {
                copyOldWay(text, message);
            });
        } else {
            copyOldWay(text, message);
        }
    });
}

// Запасной способ копирования (для старых браузеров и не-secure контекста)
function copyOldWay(text, message) {
    const helper = document.createElement("textarea");
    helper.value = text;
    helper.setAttribute("readonly", "");
    helper.style.position = "fixed";
    helper.style.left = "-9999px";
    document.body.appendChild(helper);
    helper.select();

    try {
        document.execCommand("copy");
        showToast(message);
    } catch (error) {
        showToast("Не удалось скопировать — выделите текст вручную.");
    }

    document.body.removeChild(helper);
}

// Счётчик символов обновляется при редактировании текста поста
const postTextArea = document.getElementById("postText");
const charCountEl = document.getElementById("charCount");

if (postTextArea && charCountEl) {
    postTextArea.addEventListener("input", function () {
        charCountEl.textContent = postTextArea.value.length + " символов";
    });
}

// Подставляем удобное время для отложенной публикации (через час)
const scheduleAt = document.getElementById("scheduleAt");

if (scheduleAt) {
    const later = new Date(Date.now() + 60 * 60 * 1000);
    const pad = function (n) { return String(n).padStart(2, "0"); };
    scheduleAt.value = later.getFullYear() + "-" + pad(later.getMonth() + 1) + "-" + pad(later.getDate()) +
        "T" + pad(later.getHours()) + ":" + pad(later.getMinutes());
}


/* --------------------------------------------------------------------------
   9.2 Редактирование поста: переключение «просмотр» / «редактирование»
   -------------------------------------------------------------------------- */
const editPostBtn = document.getElementById("editPost");
const cancelEditBtn = document.getElementById("cancelEdit");
const postView = document.getElementById("postView");
const postEdit = document.getElementById("postEdit");
const viewActions = document.getElementById("viewActions");
const editActions = document.getElementById("editActions");
const postTitleView = document.getElementById("postTitleView");
const postTextView = document.getElementById("postTextView");
const postTitleInput = document.getElementById("post_title");

let savedTitle = "";
let savedText = "";

function syncViewFromInputs() {
    if (postTitleView) postTitleView.textContent = postTitleInput.value;
    if (postTextView) postTextView.textContent = postTextArea.value;
    if (charCountEl) charCountEl.textContent = postTextArea.value.length + " символов";
}

if (editPostBtn && postView && postEdit) {
    editPostBtn.addEventListener("click", function () {
        // Запоминаем сохранённое содержимое — для «Отмены»
        savedTitle = postTitleInput.value;
        savedText = postTextArea.value;
        postView.hidden = true;
        postEdit.hidden = false;
        viewActions.hidden = true;
        editActions.hidden = false;
    });
}

if (cancelEditBtn) {
    cancelEditBtn.addEventListener("click", function () {
        postTitleInput.value = savedTitle;
        postTextArea.value = savedText;
        syncViewFromInputs();
        postView.hidden = false;
        postEdit.hidden = true;
        viewActions.hidden = false;
        editActions.hidden = true;
    });
}


/* --------------------------------------------------------------------------
   10. Поиск по опубликованным постам
   -------------------------------------------------------------------------- */
const postsSearch = document.getElementById("postsSearch");
const postsCards = document.querySelectorAll("#postsGrid .card");
const postsEmpty = document.getElementById("postsEmpty");
const postsCount = document.getElementById("postsCount");
const postsReset = document.getElementById("postsReset");

function applyPostsSearch() {
    if (!postsSearch) return;

    const query = postsSearch.value.trim().toLowerCase();
    let visible = 0;

    postsCards.forEach(function (card) {
        const matches = query === "" || (card.dataset.title || "").includes(query);
        card.classList.toggle("is-hidden", !matches);
        if (matches) {
            card.classList.add("is-visible");
            visible += 1;
        }
    });

    if (postsEmpty) postsEmpty.hidden = visible !== 0;
    if (postsCount) {
        postsCount.textContent = "Опубликовано " + visible + " " + plural(visible, "пост", "поста", "постов");
    }
}

if (postsSearch) {
    postsSearch.addEventListener("input", applyPostsSearch);
}

if (postsReset) {
    postsReset.addEventListener("click", function () {
        postsSearch.value = "";
        applyPostsSearch();
    });
}


/* --------------------------------------------------------------------------
   11. Всплывающее сообщение для демо-режима
   -------------------------------------------------------------------------- */
const toast = document.getElementById("toast");
let toastTimer = null;

function showToast(message) {
    if (!toast) return;
    toast.textContent = message;
    toast.classList.add("is-visible");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () {
        toast.classList.remove("is-visible");
    }, 3200);
}

document.querySelectorAll(".js-demo").forEach(function (button) {
    button.addEventListener("click", function () {
        showToast("Демо-режим: заявка отправлена менеджеру. Напишите нам — и всё заработает по-настоящему.");
    });
});
