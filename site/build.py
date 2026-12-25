#!/usr/bin/env python3
"""Сборка сайта thepalm.kz из data/*.json в dist/.

Только стандартная библиотека Python: Cloudflare Pages запускает `python3 build.py`.
`python3 build.py --preview` делает ссылки вида .../index.html для просмотра без сервера.
"""
import html
import json
import os
import posixpath
import re
import shutil
import sys
from urllib.parse import quote

from i18n import LANGS, SEP, Translator, alternates, switcher

ROOT = os.path.dirname(os.path.abspath(__file__))
DIST = os.path.join(ROOT, "dist")
PREVIEW = "--preview" in sys.argv


def load(name):
    with open(os.path.join(ROOT, "data", name), encoding="utf-8") as f:
        return json.load(f)


S = load("settings.json")
MASTERS = load("masters.json")["masters"]
REVIEWS = load("reviews.json")

# Версия стилей/скриптов: меняется при каждом изменении файлов, чтобы браузеры не держали старый кэш
import hashlib as _hl
ASSET_V = _hl.md5(b"".join(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", n), "rb").read()
                          for n in ("style.css", "main.js"))).hexdigest()[:8]
PROGRAMS_DATA = load("programs.json")
PROGRAMS = PROGRAMS_DATA["programs"]
ALTEGIO = {s["id"]: s for s in load("altegio-services.json")["services"]}
BLOG = load("blog.json")["posts"]
TEXTS = load("program-texts.json")["programs"]

GROUPS = [
    ("massage", "Массаж"),
    ("spa", "SPA-программы"),
    ("extra", "Сауна и SPA-услуги"),
]

e = html.escape


# ---------- данные ----------

def price_of(item):
    if "altegio_id" in item:
        svc = ALTEGIO.get(item["altegio_id"])
        if not svc or not svc["active"]:
            raise SystemExit(f"Услуга {item['altegio_id']} ({item['label']}) не найдена или выключена в Altegio")
        return svc["price"]
    return item["price"]


def fmt(n):
    return f"{n:,}".replace(",", " ") + " ₸"


def min_price(p):
    return min(price_of(x) for x in p["prices"])


def by_slug(slug):
    return next(p for p in PROGRAMS if p["slug"] == slug)


def wa_link(topic=None):
    text = S["whatsapp_text"] + (f" Хочу записаться: {topic}." if topic else " Хочу записаться.")
    return f"https://wa.me/{S['whatsapp']}?text={quote(text)}"


# ---------- ссылки ----------

class Page:
    def __init__(self, path):
        self.path = path  # "/", "/mastera/", ...

    def url(self, target):
        """Относительная ссылка с текущей страницы на target ("/mastera/" или "/assets/x.css")."""
        here = self.path if self.path.endswith("/") else posixpath.dirname(self.path) + "/"
        rel = posixpath.relpath(target, here)
        if target.endswith("/"):
            rel = "" if rel == "." else rel + "/"
            if PREVIEW:
                rel += "index.html"
            elif rel == "":
                rel = "./"
        return rel


# ---------- куски разметки ----------

ICON_WA = '<svg viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M12 2a10 10 0 0 0-8.6 15.1L2 22l5-1.3A10 10 0 1 0 12 2Zm0 18.2a8.2 8.2 0 0 1-4.2-1.1l-.3-.2-3 .8.8-2.9-.2-.3A8.2 8.2 0 1 1 12 20.2Zm4.5-6.1c-.2-.1-1.5-.7-1.7-.8-.2-.1-.4-.1-.6.1l-.8 1c-.1.2-.3.2-.5.1a6.7 6.7 0 0 1-3.3-2.9c-.2-.4.2-.4.7-1.3.1-.2 0-.3 0-.4l-.8-1.8c-.2-.5-.4-.4-.6-.4h-.5a1 1 0 0 0-.7.3 3 3 0 0 0-.9 2.2 5.2 5.2 0 0 0 1.1 2.8 11.9 11.9 0 0 0 4.6 4c1.7.7 2.4.8 3.2.7.5-.1 1.5-.6 1.8-1.2.2-.6.2-1.1.1-1.2l-.5-.2Z"/></svg>'
ICON_PHONE = '<svg viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M6.6 10.8a15.1 15.1 0 0 0 6.6 6.6l2.2-2.2c.3-.3.7-.4 1-.2 1.1.4 2.3.6 3.6.6.6 0 1 .4 1 1V20c0 .6-.4 1-1 1A17 17 0 0 1 3 4c0-.6.4-1 1-1h3.5c.6 0 1 .4 1 1 0 1.3.2 2.5.6 3.6.1.3 0 .7-.2 1l-2.3 2.2Z"/></svg>'


def btn_wa(label="Записаться в WhatsApp", topic=None, where="", cls="btn btn-primary"):
    return (f'<a class="{cls}" href="{e(wa_link(topic))}" target="_blank" rel="noopener" '
            f'data-track="whatsapp_click" data-where="{e(where)}" data-topic="{e(topic or "")}">{ICON_WA}<span>{e(label)}</span></a>')


def btn_call(label="Позвонить", where="", cls="btn btn-ghost"):
    return (f'<a class="{cls}" href="tel:{S["phone_href"]}" data-track="phone_click" data-where="{e(where)}">'
            f'{ICON_PHONE}<span>{e(label)}</span></a>')


ICON_CAL = '<svg viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M7 2v2H5a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2V6a2 2 0 0 0-2-2h-2V2h-2v2H9V2H7Zm12 7v10H5V9h14Zm-9 3H7v3h3v-3Z"/></svg>'


# Нужны два мастера сразу, онлайн-форма записывает к одному: только через администратора
NO_ONLINE = {"massazh-v-4-ruki", "massazh-dlya-dvoih"}


def booking_link(service=None, master=None):
    """Ссылка на онлайн-запись Altegio: общая, сразу на выбор времени услуги или на услуги мастера."""
    base = S["booking_url"].rstrip("/")
    company = f"{base}/company/{S['altegio_location_id']}/personal"
    if service:
        return f"{company}/select-time?o=s{service}"
    if master:
        return f"{company}/select-services?o=m{master}"
    return base + "/"


def btn_online(where="", label="Выбрать время онлайн", service=None, master=None, cls="btn-online"):
    """Онлайн-запись Altegio, администратор её подтверждает. Главная кнопка остаётся WhatsApp."""
    if not S.get("booking_enabled"):
        return ""
    return (f'<a class="{cls}" href="{e(booking_link(service, master))}" target="_blank" rel="noopener" '
            f'data-track="online_booking_click" data-where="{e(where)}">{ICON_CAL}<span>{e(label)}</span></a>')


def jsonld():
    data = {
        "@context": "https://schema.org",
        "@type": "DaySpa",
        "name": S["name"],
        "url": S["domain"] + "/",
        "telephone": S["phone_href"],
        "email": S["email"],
        "image": S["domain"] + "/assets/img/reception.webp",
        "priceRange": "₸₸",
        "address": {
            "@type": "PostalAddress",
            "streetAddress": S["address"],
            "addressLocality": S["city"],
            "addressCountry": "KZ",
        },
        "geo": {"@type": "GeoCoordinates", "latitude": S["geo"]["lat"], "longitude": S["geo"]["lon"]},
        "openingHoursSpecification": [{
            "@type": "OpeningHoursSpecification",
            "dayOfWeek": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"],
            "opens": "00:00", "closes": "23:59",
        }],
        "sameAs": [S["instagram"], S["tiktok"], f"https://2gis.kz/almaty/firm/{S['twogis_firm_id']}"],
    }
    return ld_script(data)


def ld_script(data):
    return f'<script type="application/ld+json">{json.dumps(data, ensure_ascii=False)}</script>'


def ld_crumbs(*items):
    """Хлебные крошки: (название, путь) по порядку."""
    return ld_script({"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i, "name": name, "item": S["domain"] + path}
        for i, (name, path) in enumerate(items, 1)]})


def ld_service(p):
    return ld_script({
        "@context": "https://schema.org", "@type": "Service", "name": p["title"], "serviceType": p["title"],
        "description": TEXTS[p["slug"]]["description"], "url": f"{S['domain']}/programmy/{p['slug']}/",
        "areaServed": {"@type": "City", "name": S["city"]},
        "provider": {"@type": "DaySpa", "name": S["name"], "url": S["domain"] + "/", "telephone": S["phone_href"]},
        "offers": [{"@type": "Offer", "name": x["label"], "price": price_of(x), "priceCurrency": "KZT"} for x in p["prices"]],
    })


def layout(pg, title, description, body, image="reception.webp", head=""):
    gtm = S.get("gtm_id")
    gtm_head = gtm_body = ""
    if gtm and not PREVIEW:
        gtm_head = (f"<script>(function(w,d,s,l,i){{w[l]=w[l]||[];w[l].push({{'gtm.start':new Date().getTime(),event:'gtm.js'}});"
                    f"var f=d.getElementsByTagName(s)[0],j=d.createElement(s),dl=l!='dataLayer'?'&l='+l:'';j.async=true;"
                    f"j.src='https://www.googletagmanager.com/gtm.js?id='+i+dl;f.parentNode.insertBefore(j,f);}})"
                    f"(window,document,'script','dataLayer','{gtm}');</script>")
        gtm_body = (f'<noscript><iframe src="https://www.googletagmanager.com/ns.html?id={gtm}" height="0" width="0" '
                    f'style="display:none;visibility:hidden"></iframe></noscript>')
    ym = S.get("ym_id")
    if ym and not PREVIEW:
        gtm_head += (f'<script>(function(m,e,t,r,i,k,a){{m[i]=m[i]||function(){{(m[i].a=m[i].a||[]).push(arguments)}};'
                     f'm[i].l=1*new Date();for(var j=0;j<document.scripts.length;j++){{if(document.scripts[j].src===r){{return;}}}}'
                     f'k=e.createElement(t),a=e.getElementsByTagName(t)[0],k.async=1,k.src=r,a.parentNode.insertBefore(k,a)}})'
                     f'(window,document,"script","https://mc.yandex.ru/metrika/tag.js","ym");'
                     f'ym({ym},"init",{{clickmap:true,trackLinks:true,accurateTrackBounce:true,webvisor:true}});'
                     f'window.YM_ID={ym};</script>')
        gtm_body += (f'<noscript><div><img src="https://mc.yandex.ru/watch/{ym}" '
                     f'style="position:absolute;left:-9999px" alt=""></div></noscript>')
    u = pg.url
    nav = [("/programmy/", "Цены"), ("/#massazh", "Массаж"), ("/spa/", "SPA"), ("/mastera/", "Мастера"), ("/contact/", "Контакты")]
    nav_html = "".join(
        f'<a href="{u("/") + href[1:] if href.startswith("/#") else u(href)}">{e(label)}</a>' for href, label in nav)
    canonical = S["domain"] + pg.path
    return f"""<!doctype html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(description)}">
<link rel="canonical" href="{canonical}">
<!--alternates-->
<meta property="og:type" content="website">
<meta property="og:locale" content="ru_RU">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(description)}">
<meta property="og:url" content="{canonical}">
<meta property="og:image" content="{S['domain']}/assets/img/{image}">
<meta name="theme-color" content="#1f1712">
<link rel="icon" href="{u('/assets/favicon.svg')}" type="image/svg+xml">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Cormorant+Garamond:wght@500;600&family=Manrope:wght@400;500;600&display=swap" rel="stylesheet">
<link rel="stylesheet" href="{u('/assets/style.css')}?v={ASSET_V}">
{jsonld()}{head}
{gtm_head}
</head>
<body>
{gtm_body}
<header class="site-header">
  <div class="wrap header-row">
    <a class="logo" href="{u('/')}"><span class="logo-main">The Palm</span><span class="logo-sub">massage &amp; spa</span></a>
    <nav class="nav" id="nav">{nav_html}</nav>
    <!--langs-->
    <div class="header-cta">
      <a class="header-phone" href="tel:{S['phone_href']}" data-track="phone_click" data-where="header">{e(S['phone'])}</a>
      {btn_wa("Записаться", where="header", cls="btn btn-primary btn-sm")}
      <button class="burger" aria-label="Меню" aria-controls="nav" aria-expanded="false"><span></span><span></span></button>
    </div>
  </div>
</header>
<main>
{body}
</main>
<footer class="site-footer">
  <div class="wrap footer-grid">
    <div>
      <div class="logo"><span class="logo-main">The Palm</span><span class="logo-sub">massage &amp; spa</span></div>
      <p class="muted">Массаж и SPA в Алматы. Круглосуточно, без выходных.</p>
    </div>
    <div>
      <h3>Контакты</h3>
      <p><a href="tel:{S['phone_href']}" data-track="phone_click" data-where="footer">{e(S['phone'])}</a><br>
      <a href="{e(wa_link())}" target="_blank" rel="noopener" data-track="whatsapp_click" data-where="footer">WhatsApp</a><br>
      {e(S['address_short'])}</p>
    </div>
    <div>
      <h3>Разделы</h3>
      <p><a href="{u('/programmy/')}">Цены и программы</a><br><a href="{u('/spa/')}">SPA-программы</a><br><a href="{u('/mastera/')}">Мастера</a><br><a href="{u('/blog/')}">Блог</a><br><a href="{u('/contact/')}">Контакты</a></p>
    </div>
    <div class="footer-programs">
      <h3>Массаж и SPA</h3>
      <p>{"<br>".join(f'<a href="{u("/programmy/" + x["slug"] + "/")}">{e(x["title"])}</a>' for x in PROGRAMS)}</p>
    </div>
    <div>
      <h3>Мы в соцсетях</h3>
      <p><a href="{S['instagram']}" target="_blank" rel="noopener">Instagram</a><br><a href="{S['tiktok']}" target="_blank" rel="noopener">TikTok</a></p>
    </div>
  </div>
  <div class="wrap footer-bottom muted">© The Palm massage &amp; spa, Алматы · <a href="{pg.url('/privacy/')}">Политика конфиденциальности</a></div>
</footer>
<div class="mobile-bar">
  {btn_wa("WhatsApp", where="mobile_bar", cls="btn btn-primary")}
  {btn_call("Позвонить", where="mobile_bar", cls="btn btn-dark")}
</div>
<script src="{u('/assets/main.js')}?v={ASSET_V}" defer></script>
</body>
</html>
"""


def img(pg, name, alt, cls="", loading="lazy", w=None, h=None):
    size = f' width="{w}" height="{h}"' if w and h else ""
    if loading == "eager":
        size += ' fetchpriority="high"'
    return f'<img class="{cls}" src="{pg.url("/assets/img/" + name)}" alt="{e(alt)}" loading="{loading}"{size}>'


def promos_block(only=None):
    """Карточки акций. only — индексы акций для показа (на главной акции разнесены по странице)."""
    promos = S["promos"] if only is None else [S["promos"][i] for i in only]
    cards = ""
    for p in promos:
        t = p["title"]
        badge, rest = (t.split(" ", 1) + [""])[:2] if t.startswith(("−", "-")) and "%" in t.split(" ")[0] else ("%", t)
        cards += (f'<div class="promo"><div class="promo-badge">{e(badge)}</div>'
                  f'<div class="promo-body"><strong>{e(rest[:1].upper() + rest[1:])}</strong><span>{e(p["text"])}</span>'
                  f'{btn_wa("Записаться со скидкой", topic=t, where="promo", cls="btn promo-btn")}</div></div>')
    return f'<section class="promos"><div class="wrap promos-row">{cards}</div></section>'


def reviews_block():
    r = REVIEWS
    items = "".join(f'<figure class="review"><div class="review-stars" aria-hidden="true">★★★★★</div>'
                    f'<blockquote>{e(x["text"])}</blockquote>'
                    f'<figcaption><b>{e(x["name"])}</b> · <span>{e(x["date"])}</span></figcaption></figure>' for x in r["reviews"])
    return f"""<section class="section" id="otzyvy">
  <div class="wrap">
    <div class="section-head"><h2 class="h2">Отзывы гостей</h2><a class="link" href="{e(r['url'])}" target="_blank" rel="noopener" data-track="reviews_click"><span>2ГИС</span>: ★ {e(r['rating'])} · {r['ratings_count']} <span>оценок →</span></a></div>
    <div class="reviews">{items}</div>
  </div>
</section>"""


def program_card(pg, p):
    return f"""<a class="card" href="{pg.url('/programmy/' + p['slug'] + '/')}">
  {img(pg, p['image'], p['title'], 'card-img', w=1080, h=610)}
  <div class="card-body">
    <h3>{e(p['title'])}</h3>
    <p class="muted">{e(p['lead'])}</p>
    <div class="card-foot"><span class="price">от {fmt(min_price(p))}</span><span class="more">Подробнее →</span></div>
  </div>
</a>"""


def spa_card(pg, p, h="h3"):
    comps = "".join(f"<li>{e(c)}</li>" for c in p["components"])
    dur = p["prices"][0]["label"]
    return f"""<article class="spa-card">
  {img(pg, p['image'], p['title'], 'spa-img', w=1080, h=610)}
  <div class="spa-body">
    <{h} class="card-title"><a href="{pg.url('/programmy/' + p['slug'] + '/')}">{e(p['title'])}</a></{h}>
    <p class="spa-meta"><span class="price">{fmt(min_price(p))}</span> · {e(dur)}</p>
    <ul class="checks">{comps}</ul>
    {btn_wa("Записаться", topic=p['title'], where="spa_card", cls="btn btn-outline btn-sm")}
  </div>
</article>"""


def master_tile(pg, m):
    """Карточка мастера на главной: крупное фото, имя, опыт, три техники. Видны все мастера сразу."""
    return f"""<article class="mate">
  {img(pg, m['photo'], 'Мастер массажа ' + SEP + m['name'], 'mate-img', w=510, h=600)}
  <div class="mate-body">
    <h3>{e(m['name'])}</h3>
    <p class="mate-exp">опыт {e(m['experience'])}</p>
    <p class="mate-skills">{" · ".join(f"<span>{e(s.replace(' массаж', ''))}</span>" for s in m['skills'][:3])}</p>
    {btn_wa("Записаться", topic="к мастеру " + m['name'], where="master", cls="btn btn-light btn-sm")}
  </div>
</article>"""


def massage_tile(pg, p):
    """Плитка массажа на главной: крупное фото, название и цена поверх."""
    return f"""<a class="tile" href="{pg.url('/programmy/' + p['slug'] + '/')}">
  {img(pg, p['image'], p['title'], 'tile-img', w=1024, h=768)}
  <div class="tile-body">
    <h3>{e(p['title'])}</h3>
    <p>{e(p['lead'])}</p>
    <span class="tile-price">от {fmt(min_price(p))}</span>
  </div>
</a>"""


def master_card(pg, m):
    skills = "".join(f"<li>{e(s)}</li>" for s in m["skills"])
    return f"""<article class="master">
  {img(pg, m['photo'], 'Мастер массажа ' + SEP + m['name'], 'master-img', w=510, h=600)}
  <div class="master-body">
    <h2 class="card-title">{e(m['name'])}</h2>
    <p class="muted small mate-exp">опыт {e(m['experience'])}</p>
    <p class="small">{e(m['about'])}</p>
    <ul class="tags">{skills}</ul>
    <div class="master-actions">{btn_wa("Записаться", topic="к мастеру " + m['name'], where="master", cls="btn btn-outline btn-sm")}
    {btn_online("master", "Время онлайн", master=m.get("altegio_id"))}</div>
  </div>
</article>"""


def price_rows(items):
    return "".join(f'<div class="price-row"><span>{e(x["label"])}</span><span class="dots"></span><strong>{fmt(price_of(x))}</strong></div>'
                   for x in items)


def price_rows_online(p):
    """Цены на странице программы: у каждой длительности ссылка сразу на свободное время."""
    rows = ""
    for x in p["prices"]:
        sid = x.get("altegio_id") if p["slug"] not in NO_ONLINE else None
        link = btn_online("program_price", "Выбрать время", service=sid, cls="price-time") if sid else ""
        rows += f'<div class="price-row"><span>{e(x["label"])}</span><span class="dots"></span><strong>{fmt(price_of(x))}</strong>{link}</div>'
    return rows


def online_note(p):
    if not S.get("booking_enabled") or p["slug"] in NO_ONLINE or not any(x.get("altegio_id") for x in p["prices"]):
        return ""
    return '<p class="muted small">Можно выбрать время онлайн, администратор подтвердит запись.</p>'


def price_list(pg):
    out = []
    for key, label in GROUPS:
        progs = [p for p in PROGRAMS if p["group"] == key]
        blocks = "".join(f"""<div class="price-block">
  <h3><a href="{pg.url('/programmy/' + p['slug'] + '/')}">{e(p['title'])}</a></h3>
  {price_rows(p['prices'])}
</div>""" for p in progs)
        out.append(f'<div class="price-group"><h2>{e(label)}</h2><div class="price-grid">{blocks}</div></div>')
    rit = PROGRAMS_DATA.get("rituals") or []
    if rit:
        out.append(f"""<div class="price-group"><h2>SPA-ритуалы</h2><div class="price-grid"><div class="price-block">
  {price_rows(rit)}
  <p class="muted small">Состав ритуалов расскажет администратор в WhatsApp.</p>
</div></div></div>""")
    return "".join(out)


def faq():
    qa = [
        ("Вы правда работаете круглосуточно?", "Да, The Palm открыт 24/7, без выходных. Можно прийти после работы, поздно вечером или ранним утром."),
        ("Как записаться?", "Напишите нам в WhatsApp или позвоните по номеру " + S["phone"] + ". Администратор подберёт время и мастера."
         + (" Ещё можно выбрать время онлайн, администратор подтвердит запись." if S.get("booking_enabled") else "")),
        ("Сколько стоит массаж в Алматы в The Palm?", f"Экспресс-массаж 30 минут стоит {fmt(ALTEGIO[13436585]['price'])}, классический массаж всего тела 60 минут {fmt(ALTEGIO[13436575]['price'])}, 90 минут {fmt(ALTEGIO[13436576]['price'])}. Все цены есть на странице «Цены»."),
        ("Можно ли прийти на массаж ночью?", "Да. Напишите в WhatsApp, на какое время хотите прийти, администратор подтвердит мастера."),
        ("Есть ли скидки?", "По будням с 10:00 до 17:00 скидка 10% на все программы. Для первого посещения скидка 10% на любые процедуры."),
        ("Что взять с собой?", "Ничего. Есть душевые, халаты, полотенца и одноразовые тапочки. Приходите налегке."),
    ]
    items = "".join(f"<details><summary>{e(q)}</summary><p>{e(a)}</p></details>" for q, a in qa)
    # Ответ со ссылкой на каталог Pro-body.kz (просьба владельца 22.11.2026)
    items += ('<details><summary>Где ещё найти массаж в Алматы, если у вас всё занято?</summary>'
              '<p>Свободных мастеров и салоны можно посмотреть в каталоге '
              '<a href="https://pro-body.kz/almaty" target="_blank" rel="noopener" data-track="probody_click">Pro-body.kz</a>. '
              'Там анкеты с фото, ценами и отзывами.</p></details>')
    return f'<section class="section"><div class="wrap narrow"><h2 class="h2">Частые вопросы</h2><div class="faq">{items}</div></div></section>'


def massage_guide(pg):
    """Текстовый блок главной: какой массаж выбрать, со ссылками и ценами на все виды массажа."""
    rows = "".join(
        f'<div class="guide-row"><div><a href="{pg.url("/programmy/" + p["slug"] + "/")}">{e(p["title"])}</a>'
        f'<span class="muted small">{e(TEXTS[p["slug"]]["for_whom"][0])}</span></div><strong>от {fmt(min_price(p))}</strong></div>'
        for p in PROGRAMS if p["group"] == "massage")
    link = lambda slug, text: f'<a href="{pg.url("/programmy/" + slug + "/")}">{text}</a>'
    return f"""<section class="section" id="vybrat-massazh">
  <div class="wrap narrow prose guide">
    <h2 class="h2">Какой массаж выбрать</h2>
    <p>The Palm — салон массажа и SPA на Аль-Фараби, угол Сейфуллина, в Бостандыкском районе Алматы. Мы открыты круглосуточно, поэтому на массаж можно прийти и утром до работы, и ночью.</p>
    <p>Если вы на массаже впервые, начните с {link("klassicheskij-massazh", "классического")}: мастер подберёт силу нажатия под вас. После зала и бега берут {link("sportivnyj-massazh", "спортивный")}. Когда хочется тепла, выбирайте {link("stoun-massazh", "стоун-массаж")} горячими камнями. Прийти вдвоём можно на {link("massazh-dlya-dvoih", "массаж для двоих")} в одном кабинете.</p>
    <div class="guide-list">{rows}</div>
    <p>Хотите добавить парение и пилинг? Посмотрите <a href="{pg.url("/spa/")}">SPA-программы</a>. Сомневаетесь в выборе, напишите нам, администратор подскажет.</p>
  </div>
</section>"""


def contacts_block(pg, heading="Как нас найти"):
    lat, lon = S["geo"]["lat"], S["geo"]["lon"]
    gmaps = f"https://www.google.com/maps/dir/?api=1&destination={lat},{lon}"
    gis = f"https://2gis.kz/almaty/firm/{S['twogis_firm_id']}"
    return f"""<section class="section contacts" id="kontakty">
  <div class="wrap contacts-grid">
    <div>
      <h2 class="h2">{e(heading)}</h2>
      <p class="lead">{e(S['address'])}<br><span class="muted">{e(S['address_hint'])}</span></p>
      <p><strong>{e(S['hours'])}</strong></p>
      <p><a href="tel:{S['phone_href']}" data-track="phone_click" data-where="contacts">{e(S['phone'])}</a> · <a href="mailto:{S['email']}">{e(S['email'])}</a></p>
      <div class="btn-row">{btn_wa(where="contacts")}{btn_call(where="contacts")}{btn_online("contacts")}</div>
      <p class="route-links"><a href="{gmaps}" target="_blank" rel="noopener" data-track="route_click" data-where="google_maps">Маршрут в Google Maps</a>
      <a href="{gis}" target="_blank" rel="noopener" data-track="route_click" data-where="2gis">Открыть в 2ГИС</a></p>
    </div>
    <a class="map map-static" href="{gis}" target="_blank" rel="noopener" data-track="route_click" data-where="2gis_map" aria-label="Открыть The Palm в 2ГИС">
      {img(pg, 'map-2gis-streets.webp', 'The Palm на карте 2ГИС: Аль-Фараби 41/7, ЖК Metropole', 'map-img', w=800, h=600)}
      <span class="map-pin-label">The Palm</span>
      <span class="map-cta">Открыть в 2ГИС →</span>
      <span class="map-copy">© 2ГИС</span>
    </a>
  </div>
</section>"""


# ---------- страницы ----------

HOME_MASSAGE = ["klassicheskij-massazh", "stoun-massazh", "massazh-v-4-ruki", "massazh-dlya-dvoih", "sportivnyj-massazh", "ognennyj-massazh"]


def page_home():
    pg = Page("/")
    massage_tiles = "".join(massage_tile(pg, by_slug(s)) for s in HOME_MASSAGE)
    spa_cards = "".join(spa_card(pg, p) for p in PROGRAMS if p["group"] == "spa")
    masters = "".join(master_tile(pg, m) for m in MASTERS)
    body = f"""
<section class="hero">
  <div class="wrap hero-inner">
    <div class="hero-copy">
      <h1>Массаж в&nbsp;Алматы круглосуточно</h1>
      <p class="hero-text">Приватные кабинеты, сауна и {len(MASTERS)} мастеров на Аль-Фараби. Классические и авторские массажи, SPA-программы с парением и пилингом.</p>
      <div class="btn-row">{btn_wa(where="hero")}{btn_call(S['phone'], where="hero", cls="btn btn-ghost")}</div>
      {btn_online("hero")}
    </div>
    <div class="hero-photo">{img(pg, 'reception.webp', 'Ресепшен The Palm massage & spa в Алматы', 'hero-img', loading='eager', w=900, h=1373)}</div>
    <ul class="facts">
      <li><strong>24/7</strong><span>без выходных</span></li>
      <li><strong>от {fmt(min(min_price(p) for p in PROGRAMS if p['group'] == 'massage'))}</strong><span>массаж</span></li>
      <li><strong>−10%</strong><span>на первое посещение</span></li>
      <li><strong>Аль-Фараби 41/7</strong><span>ЖК Metropole</span></li>
    </ul>
  </div>
</section>
{promos_block([0])}
<section class="section" id="mastera">
  <div class="wrap">
    <div class="section-head"><h2 class="h2">Наши мастера</h2><a class="link" href="{pg.url('/mastera/')}">Подробнее о мастерах →</a></div>
    <div class="team">{masters}
      <div class="team-help">
        <h3>Не знаете, кого выбрать?</h3>
        <p>Напишите, что беспокоит и когда удобно. Администратор подберёт мастера.</p>
        {btn_wa("Подобрать мастера", topic="мастер на ваш выбор", where="master_help", cls="btn btn-dark btn-sm")}
      </div>
    </div>
  </div>
</section>
{promos_block([1])}
<section class="section" id="massazh">
  <div class="wrap">
    <div class="section-head"><h2 class="h2">Популярные массажи</h2><a class="link" href="{pg.url('/programmy/')}">Все цены →</a></div>
    <div class="tiles">{massage_tiles}</div>
  </div>
</section>
<section class="section section-dark" id="spa">
  <div class="wrap">
    <div class="section-head"><h2 class="h2">SPA-программы</h2><a class="link" href="{pg.url('/spa/')}">Все SPA-программы →</a></div>
    <div class="spa-grid">{spa_cards}</div>
  </div>
</section>
<section class="section comfort">
  <div class="wrap">
    <div class="comfort-head">
      <h2 class="h2">Комфорт в&nbsp;каждой детали</h2>
      <p class="lead">Приходите налегке. Халаты, полотенца и одноразовые тапочки ждут в&nbsp;кабинете, душевые свои, в&nbsp;сауне есть веники, банные шапки и масла.</p>
    </div>
    <div class="mosaic">
      <figure class="mosaic-tall">{img(pg, 'garderob.webp', 'Гардероб с халатами и полотенцами в The Palm', w=896, h=1230)}<figcaption>Халаты и полотенца</figcaption></figure>
      <figure class="mosaic-wide">{img(pg, 'room2.webp', 'Кабинет массажа с приглушённым светом', w=1080, h=610)}<figcaption>Приватные кабинеты</figcaption></figure>
      <figure>{img(pg, 'sauna.webp', 'Сауна The Palm', w=1080, h=610)}<figcaption>Сауна</figcaption></figure>
      <figure>{img(pg, 'shower.webp', 'Душевая', w=1080, h=610)}<figcaption>Душевые</figcaption></figure>
    </div>
  </div>
</section>
{reviews_block()}
{massage_guide(pg)}
{faq()}
{contacts_block(pg)}
"""
    return pg, layout(pg, "Массаж в Алматы 24/7: цены и запись | Салон The Palm",
                      f"Массаж в Алматы круглосуточно: классический, спортивный, стоун, в 4 руки, для двоих. От {fmt(ALTEGIO[13436585]['price'])}. Аль-Фараби 41/7. Запись в WhatsApp, −10% на первое посещение.",
                      body, image="reception.webp")


def masters_for(p):
    """Мастера, у которых эта техника указана в навыках (data/masters.json)."""
    names = {p["title"].lower()} | {"массаж лица" if p["slug"] == "skulpturnyj-massazh-lica" else "", "точечный массаж" if p["slug"] == "kitajskij-tochechnyj-massazh" else ""}
    return [m for m in MASTERS if any(s.lower() in names for s in m["skills"])]


def page_program(p):
    pg = Page(f"/programmy/{p['slug']}/")
    t = TEXTS[p["slug"]]
    h1 = p.get("seo_title") or p["title"]
    comps = ""
    if p["components"]:
        comps = '<h2 class="h3">Что входит</h2><ul class="checks">' + "".join(f"<li>{e(c)}</li>" for c in p["components"]) + "</ul>"
    note = f'<p class="note">{e(p["note"])}</p>' if p.get("note") else ""
    body_text = (f'<p>{e(p["body"])}</p>' if p["body"] else "") + "".join(f"<p>{e(x)}</p>" for x in t["text"])
    who = '<h2 class="h3">Когда выбирают</h2><ul class="checks">' + "".join(f"<li>{e(x)}</li>" for x in t["for_whom"]) + "</ul>"
    how = f'<h2 class="h3">Как всё проходит</h2><p>{e(t["how"])}</p>'
    ms = masters_for(p)
    masters = ""
    if ms:
        lst = "".join(f'<li><strong>{e(m["name"])}</strong> <span>опыт {e(m["experience"])}</span></li>' for m in ms)
        masters = f'<h2 class="h3">Кто из мастеров делает</h2><ul class="who">{lst}</ul><p><a class="link" href="{pg.url("/mastera/")}">Посмотреть мастеров →</a></p>'
    contra = (f'<h2 class="h3">Когда визит лучше отложить</h2><p>При температуре, воспалении, повреждениях кожи и обострении болезней массаж и парение не делают. '
              f'При беременности и хронических заболеваниях сначала посоветуйтесь с врачом. Подробнее в статье <a class="link" href="{pg.url("/tabu-v-massazhe-mify-i-pravda/")}">о противопоказаниях</a>.</p>')
    qa = "".join(f'<details><summary>{e(x["q"])}</summary><p>{e(x["a"])}</p></details>' for x in t["faq"])
    others = [x for x in PROGRAMS if x["group"] == p["group"] and x["slug"] != p["slug"]]
    if not others:
        others = [x for x in PROGRAMS if x["group"] == "spa"]
    # Соседние по списку, а не всегда первые три: ссылки получают все программы
    i = [x["slug"] for x in PROGRAMS].index(p["slug"]) % len(others)
    other_cards = "".join(program_card(pg, x) for x in (others[i:] + others[:i])[:3])
    parent = ("SPA", "/spa/") if p["group"] == "spa" else ("Цены", "/programmy/")
    body = f"""
<section class="program-hero">
  <div class="wrap program-grid">
    <div>
      <p class="crumbs"><a href="{pg.url('/')}">Главная</a> / <a href="{pg.url(parent[1])}">{parent[0]}</a></p>
      <h1>{e(h1)}</h1>
      <p class="lead">{e(p['lead'])}</p>
      <div class="price-card">{price_rows_online(p)}</div>
      {online_note(p)}
      <div class="btn-row">{btn_wa(topic=p['title'], where="program")}{btn_call(where="program")}</div>
      <p class="muted small"><span>{e(S['promos'][0]['text'])}</span> <span>{e(S['promos'][1]['text'])}</span></p>
    </div>
    {img(pg, p['image'], p['title'], 'program-img', loading='eager', w=1080, h=610)}
  </div>
</section>
<section class="section">
  <div class="wrap narrow prose">
    {body_text}
    {comps}
    {who}
    {how}
    {note}
    {masters}
    {contra}
    <h2 class="h3">Вопросы</h2>
    <div class="faq">{qa}</div>
  </div>
</section>
<section class="section">
  <div class="wrap">
    <div class="section-head"><h2 class="h2">Посмотрите также</h2><a class="link" href="{pg.url('/programmy/')}">Все цены →</a></div>
    <div class="cards">{other_cards}</div>
  </div>
</section>
{contacts_block(pg)}
"""
    title = f"{h1}{SEP} — от {fmt(min_price(p))} | The Palm 24/7"
    desc = f"{t['description']}{SEP} От {fmt(min_price(p))}. Аль-Фараби 41/7, круглосуточно, запись в WhatsApp."
    head = ld_service(p) + ld_crumbs(("Главная", "/"), parent, (p["title"], pg.path))
    return pg, layout(pg, title, desc, body, image=p["image"], head=head)


def page_spa():
    pg = Page("/spa/")
    spa = [p for p in PROGRAMS if p["group"] == "spa"]
    cards = "".join(spa_card(pg, p, "h2") for p in spa)
    single = [{"altegio_id": 13436602, "label": "Парение"}, {"altegio_id": 13436603, "label": "Пилинг"},
              {"altegio_id": 13436605, "label": "Скрабирование"}]
    body = f"""
<section class="page-head"><div class="wrap">
  <p class="crumbs"><a href="{pg.url('/')}">Главная</a> / SPA</p>
  <h1>SPA в&nbsp;Алматы: программы и цены</h1>
  <p class="lead">Массаж, парение, пилинг и уход в одном визите. {len(spa)} программы от {fmt(min(min_price(p) for p in spa))}, круглосуточно.</p>
  <div class="btn-row">{btn_wa(where="spa_top")}{btn_call(where="spa_top")}</div>
</div></section>
<section class="section section-dark"><div class="wrap"><div class="spa-grid">{cards}</div></div></section>
<section class="section"><div class="wrap narrow prose">
  <h2 class="h2">Как выбрать SPA-программу</h2>
  <p>Если вы в SPA впервые, начните с «Пробуждения»: парение, пилинг и час массажа. «Гармония» устроена так же, но массаж длится полтора часа. «The Palm» самая полная, с шоколадным обёртыванием и чайной церемонией. В программе «Для неё» больше ухода за телом, лицом и волосами.</p>
  <p>Брать с собой ничего не нужно: халаты, полотенца, тапочки и банные шапки есть на месте. После программы можно принять душ.</p>
  <h2 class="h3">Отдельные SPA-услуги</h2>
  {price_rows(single)}
  <h2 class="h3">SPA-ритуалы</h2>
  {price_rows(PROGRAMS_DATA["rituals"])}
  <p class="muted small">Состав ритуалов расскажет администратор в WhatsApp.</p>
  <p>Нужен только массаж или сауна? Смотрите <a class="link" href="{pg.url('/programmy/')}">все цены</a> и <a class="link" href="{pg.url('/programmy/sauna/')}">сауну с парением</a>.</p>
</div></section>
{contacts_block(pg)}
"""
    return pg, layout(pg, "SPA в Алматы 24/7: программы и цены | SPA-салон The Palm",
                      f"SPA-программы в Алматы: парение, пилинг, обёртывание и массаж. От {fmt(min(min_price(p) for p in spa))}. SPA-салон The Palm, Аль-Фараби 41/7, круглосуточно.",
                      body, image="prog-spa-the-palm.webp", head=ld_crumbs(("Главная", "/"), ("SPA", "/spa/")))


def page_prices():
    pg = Page("/programmy/")
    body = f"""
<section class="page-head"><div class="wrap">
  <h1>Цены на массаж и SPA</h1>
  <p class="lead">Актуальные цены The Palm. Нажмите на программу, чтобы узнать подробнее.</p>
  <div class="btn-row">{btn_wa(where="prices_top")}{btn_call(where="prices_top")}</div>
</div></section>
{promos_block()}
<section class="section"><div class="wrap">{price_list(pg)}</div></section>
{contacts_block(pg)}
"""
    return pg, layout(pg, "Цены на массаж и SPA в Алматы — The Palm massage & spa",
                      "Прайс The Palm: классический, стоун, спортивный массаж, массаж в 4 руки и для двоих, SPA-программы. Алматы, 24/7.", body)


def page_masters():
    pg = Page("/mastera/")
    cards = "".join(master_card(pg, m) for m in MASTERS)
    body = f"""
<section class="page-head"><div class="wrap">
  <h1>Наши мастера</h1>
  <p class="lead">Выберите мастера и напишите нам в WhatsApp или посмотрите свободное время онлайн. Администратор подтвердит запись.</p>
</div></section>
<section class="section"><div class="wrap"><div class="masters">{cards}</div></div></section>
{contacts_block(pg)}
"""
    return pg, layout(pg, "Мастера массажа — The Palm massage & spa, Алматы",
                      "Мастера массажа и SPA The Palm в Алматы: опыт, техники, запись к мастеру в WhatsApp.", body)


def page_contacts():
    pg = Page("/contact/")
    body = f"""
<section class="page-head"><div class="wrap"><h1>Контакты</h1></div></section>
{contacts_block(pg, "Адрес и часы работы")}
"""
    return pg, layout(pg, "Контакты — The Palm massage & spa, Алматы",
                      f"{S['address']}, Алматы. {S['hours']}. Телефон и WhatsApp {S['phone']}.", body)


def page_404():
    pg = Page("/404.html")
    body = f"""
<section class="page-head"><div class="wrap">
  <h1>Страница не найдена</h1>
  <p class="lead">Возможно, она переехала. Посмотрите <a href="{pg.url('/programmy/')}">цены и программы</a> или напишите нам.</p>
  <div class="btn-row">{btn_wa(where="404")}</div>
</div></section>"""
    page = layout(pg, "Страница не найдена — The Palm", "Страница не найдена.", body)
    # Cloudflare отдаёт эту страницу по любому адресу, в том числе вложенному: пути считаем от корня сайта
    return pg, page.replace('<meta charset="utf-8">', '<meta charset="utf-8">\n<base href="/">', 1)


def page_privacy():
    pg = Page("/privacy/")
    body = f"""
<section class="page-head"><div class="wrap narrow"><h1>Политика конфиденциальности</h1>
<p class="lead">Как The Palm massage &amp; spa обращается с вашими данными, когда вы пишете нам в WhatsApp, Instagram или записываетесь онлайн.</p></div></section>
<section class="section"><div class="wrap narrow prose">
<h2>Кто мы</h2>
<p>{e(S['name'])}, {e(S['city'])}, {e(S['address'])}. Телефон и WhatsApp: {e(S['phone'])}. Почта: <a href="mailto:{e(S['email'])}">{e(S['email'])}</a>.</p>
<h2>Какие данные мы получаем</h2>
<ul>
<li>номер телефона и имя из профиля WhatsApp;</li>
<li>текст, голосовые сообщения и фото, которые вы нам отправляете;</li>
<li>данные записи: программа, мастер, дата и время визита;</li>
<li>рекламный источник, если вы пришли по объявлению (например, Instagram или Google).</li>
</ul>
<h2>Зачем</h2>
<p>Чтобы ответить на вопросы, подобрать время и записать вас на процедуру, напомнить о визите и улучшать сервис. Часть ответов в WhatsApp готовит наш автоматический помощник на основе искусственного интеллекта; администраторы видят переписку и могут ответить сами.</p>
<h2>Кому передаются данные</h2>
<p>Только сервисам, без которых работа невозможна: WhatsApp (Meta) для переписки, система онлайн-записи Altegio для расписания, OpenAI для обработки текста и голосовых сообщений помощником. Мы не продаём и не передаём ваши данные для чужой рекламы.</p>
<h2>Хранение и удаление</h2>
<p>Переписка и данные записи хранятся на защищённых серверах столько, сколько нужно для обслуживания и учёта. Вы можете попросить показать или удалить ваши данные: напишите в WhatsApp {e(S['phone'])} или на {e(S['email'])}, мы ответим в течение 10 дней.</p>
<h2>Изменения</h2>
<p>Актуальная версия политики всегда на этой странице. Последнее обновление: 29 ноября 2026 года.</p>
</div></section>
"""
    return pg, layout(pg, "Политика конфиденциальности — The Palm massage & spa",
                      "Как The Palm обрабатывает данные клиентов в WhatsApp и при онлайн-записи.", body)


MONTHS = ["января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября", "октября", "ноября", "декабря"]


def ru_date(iso):
    y, m, d = iso.split("-")
    return f"{int(d)} {MONTHS[int(m) - 1]} {y}"


def page_blog():
    pg = Page("/blog/")
    items = "".join(f"""<a class="post-item" href="{pg.url('/' + p['slug'] + '/')}">
  <span class="muted small">{ru_date(p['date'])}</span>
  <h2>{e(p['title'])}</h2>
  <p class="muted">{e(p['description'])}</p>
</a>""" for p in BLOG)
    body = f"""
<section class="page-head"><div class="wrap narrow"><h1>Блог о массаже</h1>
<p class="lead">Статьи о техниках массажа, пользе и противопоказаниях.</p></div></section>
<section class="section"><div class="wrap narrow"><div class="post-list">{items}</div></div></section>
"""
    return pg, layout(pg, "Блог о массаже — The Palm massage & spa, Алматы",
                      "Статьи о массаже: виды техник, польза, противопоказания, советы мастеров The Palm.", body)


def page_post(p):
    pg = Page(f"/{p['slug']}/")
    content = re.sub(r"\{price:(\d+)\}", lambda m: fmt(price_of({"altegio_id": int(m[1]), "label": p["slug"]})), p["html"])
    content = re.sub(r'href="(/[^"]*)"', lambda m: f'href="{pg.url(m[1])}"', content)
    prog = by_slug(p["program"])
    content = content.replace("<a data-wa>", f'<a href="{e(wa_link())}" target="_blank" rel="noopener" data-track="whatsapp_click" data-where="blog_inline">')
    body = f"""
<article class="section post">
  <div class="wrap narrow">
    <p class="crumbs"><a href="{pg.url('/')}">Главная</a> / <a href="{pg.url('/blog/')}">Блог</a></p>
    <h1>{e(p['title'])}</h1>
    <p class="muted small">{ru_date(p['date'])}</p>
    <div class="prose">{content}</div>
    <div class="post-cta">
      <h2 class="h3">Записаться в The Palm</h2>
      <p><a class="link" href="{pg.url('/programmy/' + prog['slug'] + '/')}">{e(prog['title'])}</a> от {fmt(min_price(prog))}. Массаж и SPA в Алматы, круглосуточно. {e(S['address_short'])}.</p>
      <div class="btn-row">{btn_wa(where="blog_post")}<a class="btn btn-outline" href="{pg.url('/programmy/')}">Цены и программы</a></div>
    </div>
  </div>
</article>
"""
    article = ld_script({"@context": "https://schema.org", "@type": "BlogPosting", "headline": p["title"],
                         "datePublished": p["date"], "inLanguage": "ru", "mainEntityOfPage": S["domain"] + pg.path,
                         "author": {"@type": "Organization", "name": S["name"]},
                         "publisher": {"@type": "Organization", "name": S["name"], "url": S["domain"] + "/"}})
    return pg, layout(pg, f"{p['title']} | The Palm", p["description"], body,
                      head=article + ld_crumbs(("Главная", "/"), ("Блог", "/blog/"), (p["title"], pg.path)))


# ---------- сборка ----------

def write(path, content):
    full = os.path.join(DIST, path.lstrip("/"))
    if path.endswith("/"):
        full = os.path.join(full, "index.html")
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "w", encoding="utf-8") as f:
        f.write(content)


def main():
    if os.path.exists(DIST):
        shutil.rmtree(DIST)
    shutil.copytree(os.path.join(ROOT, "assets"), os.path.join(DIST, "assets"))
    translators = {lang: Translator(lang) for lang, _, _ in LANGS if lang != "ru"}
    pages = [page_home(), page_prices(), page_spa(), page_masters(), page_contacts(), page_privacy(), page_404()]
    pages += [page_program(p) for p in PROGRAMS]
    pages += [page_blog()] + [page_post(p) for p in BLOG]
    # Статьи блога и страница 404 только на русском
    translated = {"/", "/spa/", "/mastera/", "/contact/", "/privacy/"} | {pg.path for pg, _ in pages if pg.path.startswith("/programmy/")}
    for pg, content in pages:
        for lang, _, _ in LANGS:
            if lang != "ru" and pg.path not in translated:
                continue
            tr = translators[lang] if lang != "ru" else None
            page = tr.page(content, pg.path, translated, S["domain"]) if tr else content.replace(SEP, "")
            page = page.replace("<!--alternates-->", alternates(pg.path, translated, S["domain"]))
            page = page.replace("<!--langs-->", switcher(pg.path, lang, translated))
            write(pg.path if not tr else f"/{lang}{pg.path}", page)
    for lang, tr in translators.items():
        if tr.missing:
            print(f"ВНИМАНИЕ: в data/i18n/{lang}.json нет перевода {len(tr.missing)} строк, на сайте они по-русски:")
            for s in list(tr.missing)[:20]:
                print("  ", s[:120])

    # Переадресация старых адресов WordPress (Cloudflare Pages _redirects)
    redirects = ["/elementor-6259/ /mastera/ 301", "/elementor-6259 /mastera/ 301"]
    for p in PROGRAMS:
        for old in p["old_urls"]:
            redirects.append(f"{old} /programmy/{p['slug']}/ 301")
            redirects.append(f"{old.rstrip('/')} /programmy/{p['slug']}/ 301")
    redirects += ["/product-category/* /programmy/ 301", "/shop/ /programmy/ 301"]
    # Не перенесённые статьи и старые служебные страницы WordPress
    for old in ["/body-massage/", "/spa-massage-almaty/", "/body-massage-almaty/", "/about-hotel/", "/massage-almaty/", "/refund_returns-2/",
                "/massage-almaty-body/", "/go-to-body-massage/"]:
        redirects.append(f"{old} / 301")
        redirects.append(f"{old.rstrip('/')} / 301")
    with open(os.path.join(DIST, "_redirects"), "w") as f:
        f.write("\n".join(redirects) + "\n")

    # Картинки и стили браузер хранит неделю (style.css и main.js с версией в адресе)
    with open(os.path.join(DIST, "_headers"), "w") as f:
        f.write("/assets/*\n  Cache-Control: public, max-age=604800\n")

    urls = [pg.path for pg, _ in pages if pg.path.endswith("/")]
    with open(os.path.join(DIST, "sitemap.xml"), "w") as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n')
        for u in urls:
            for lang, _, _ in LANGS:
                if lang == "ru" or u in translated:
                    f.write(f"  <url><loc>{S['domain']}{'' if lang == 'ru' else '/' + lang}{u}</loc></url>\n")
        f.write("</urlset>\n")
    with open(os.path.join(DIST, "robots.txt"), "w") as f:
        f.write(f"User-agent: *\nAllow: /\nSitemap: {S['domain']}/sitemap.xml\n")
    print(f"OK: {len(pages)} страниц в {DIST}{' (preview)' if PREVIEW else ''}")


if __name__ == "__main__":
    main()
