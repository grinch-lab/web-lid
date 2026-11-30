/**
 * Обратный прокси на Cloudflare Workers для сайта на Render.
 *
 * Зачем: IP-диапазон Render (216.24.57.x) на порту 443 режется у части
 * российских провайдеров, поэтому https://*.onrender.com не открывается
 * без VPN. Cloudflare Worker отдаёт сайт со своего адреса
 * (https://<имя>.<аккаунт>.workers.dev), а запросы к Render делает уже
 * из сети Cloudflare — там блокировки нет.
 *
 * Если адрес сайта на Render изменится — поменяйте ORIGIN ниже.
 */

const ORIGIN = "https://intensive-rvxp.onrender.com";

// Заголовки, которые нельзя пробрасывать как есть.
const STRIP_REQUEST = [
  "host",
  "cf-connecting-ip",
  "cf-ipcountry",
  "cf-ray",
  "cf-visitor",
  "cdn-loop",
  "x-forwarded-for",
  "x-forwarded-host",
  "x-forwarded-proto",
  "x-real-ip",
];

// Hop-by-hop + заголовки сжатия: fetch в Workers сам распаковывает ответ.
const STRIP_RESPONSE = [
  "connection",
  "keep-alive",
  "proxy-authenticate",
  "proxy-authorization",
  "te",
  "trailer",
  "transfer-encoding",
  "upgrade",
  "content-encoding",
  "content-length",
];

export default {
  async fetch(request) {
    const incoming = new URL(request.url);
    const target = new URL(ORIGIN);
    const url = new URL(incoming.pathname + incoming.search, target.origin);

    const headers = new Headers();
    for (const [key, value] of request.headers) {
      if (!STRIP_REQUEST.includes(key.toLowerCase())) headers.set(key, value);
    }
    headers.set("X-Forwarded-Host", incoming.host);
    headers.set("X-Forwarded-Proto", "https");
    const ip = request.headers.get("CF-Connecting-IP");
    if (ip) headers.set("X-Forwarded-For", ip);

    const noBody = request.method === "GET" || request.method === "HEAD";
    const upstream = await fetch(url.toString(), {
      method: request.method,
      headers,
      body: noBody ? undefined : request.body,
      redirect: "manual",
    });

    const outHeaders = new Headers(upstream.headers);
    for (const name of STRIP_RESPONSE) outHeaders.delete(name);

    // Абсолютные редиректы Render → на адрес прокси.
    const location = outHeaders.get("Location");
    if (location) {
      outHeaders.set(
        "Location",
        location.split(target.origin).join(incoming.origin),
      );
    }

    // На всякий случай убираем Domain из cookie: иначе браузер
    // откажется сохранять cookie для адреса workers.dev.
    const setCookies =
      typeof outHeaders.getSetCookie === "function"
        ? outHeaders.getSetCookie()
        : [];
    if (setCookies.length) {
      outHeaders.delete("Set-Cookie");
      for (const cookie of setCookies) {
        outHeaders.append(
          "Set-Cookie",
          cookie.replace(/;\s*Domain=[^;]+/i, ""),
        );
      }
    }

    return new Response(upstream.body, {
      status: upstream.status,
      statusText: upstream.statusText,
      headers: outHeaders,
    });
  },
};
