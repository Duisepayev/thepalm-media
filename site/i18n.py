"""Языковые версии сайта: /kk/, /en/, /zh/, /ar/.

Русская страница собирается в build.py, здесь её тексты заменяются переводом из data/i18n/<язык>.json
(ключ: русский текст). Цены в ключах заменены на {p}: они всегда берутся из Altegio.
Нет перевода: на странице остаётся русский текст, а сборка пишет, какой строки не хватает.
"""
import html
import json
import os
import posixpath
import re
from urllib.parse import quote, unquote

ROOT = os.path.dirname(os.path.abspath(__file__))
LANGS = [("ru", "ru", "Рус"), ("kk", "kk", "Қаз"), ("en", "en", "Eng"), ("zh", "zh-Hans", "中文"), ("ar", "ar", "عربي")]  # папка, hreflang, подпись
SEP = "\u2063"  # невидимая граница частей составной строки (title, description), в готовую страницу не попадает
CYR = re.compile("[А-Яа-яЁё]")
PRICE = re.compile("\\d{1,3}(?:[ \u00a0]\\d{3})+[ \u00a0]₸")
TOKEN = re.compile(r"(<script[\s\S]*?</script>|<!--[\s\S]*?-->|<[^>]+>)")
# Метку «пишу с сайта thepalm.kz» ищет WhatsApp-бот, по ней считаются заявки с сайта: в любом языке она остаётся русской
WA_MARK = "Здравствуйте, пишу с сайта thepalm.kz."
OG_LOCALE = {"kk": "kk_KZ", "en": "en_US", "zh": "zh_CN", "ar": "ar_AE"}
FONTS_URL = re.compile(r"https://fonts\.googleapis\.com/css2\?[^\"]*")
# В Manrope нет казахских букв Ә Ғ Қ Ң Ұ, в обоих фирменных шрифтах нет арабских
FONTS = {
    "kk": "family=Cormorant+Garamond:wght@500;600&amp;family=Golos+Text:wght@400;500;600",
    "ar": "family=Cormorant+Garamond:wght@600&amp;family=Manrope:wght@400;500;600"
          "&amp;family=IBM+Plex+Sans+Arabic:wght@400;500;600&amp;family=Noto+Naskh+Arabic:wght@600",
}
# Телефон и «−10%» в строке справа налево переворачиваются, поэтому обёрнуты в невидимые знаки «слева направо»
LTR = re.compile(r"\+7[\d ]{10,}\d|−\d+%")


class Translator:
    def __init__(self, lang):
        self.lang = lang
        path = os.path.join(ROOT, "data", "i18n", lang + ".json")
        self.table = json.load(open(path, encoding="utf-8")) if os.path.exists(path) else {}
        self.missing = {}

    def text(self, s):
        """Перевод обычного текста без разметки."""
        if SEP in s:
            return "".join(self.text(x) for x in s.split(SEP))
        core = s.strip()
        if not CYR.search(core):
            return s
        prices = PRICE.findall(core)
        key = PRICE.sub("{p}", core.replace("\u00a0", " "))
        if key not in self.table:
            self.missing[key] = 1
            return s
        out = self.table[key]
        for p in prices:
            out = out.replace("{p}", p, 1)
        lead, tail = s[:len(s) - len(s.lstrip())], s[len(s.rstrip()):]
        return lead + out + ("" if self.lang == "zh" and tail == " " else tail)

    def node(self, s):
        return self.isolate(html.escape(self.text(html.unescape(s)), quote=False))

    def isolate(self, s):
        return LTR.sub(lambda m: f"\u2066{m[0]}\u2069", s) if self.lang == "ar" else s

    def paragraph(self, inner):
        """Абзац со ссылками внутри переводится целиком: ссылки в ключе обозначены <1>…</1>."""
        tags = []

        def mark(m):
            tags.append(m[0])
            return f"<{len(tags)}>"
        flat = re.sub(r"<a\b[^>]*>", mark, inner)
        n = iter(range(1, len(tags) + 1))
        flat = re.sub(r"</a>", lambda m: f"</{next(n)}>", flat)
        out = self.isolate(self.text(html.unescape(flat)))
        out = re.sub(r"<(\d+)>", lambda m: tags[int(m[1]) - 1], out)
        return re.sub(r"</\d+>", "</a>", out)

    def whatsapp(self, url):
        base, text = url.split("?text=")
        text = unquote(html.unescape(text)).replace(WA_MARK, "").strip()
        topic = re.match(r"Хочу записаться: (.*)\.$", text)
        if topic:
            ask = self.text("Хочу записаться: {topic}.").replace("{topic}", self.text(topic[1]))
        else:
            ask = self.text("Хочу записаться.")
        return base + "?text=" + quote(f"{ask}\n\n({WA_MARK})")

    def jsonld(self, obj, translated, domain):
        if isinstance(obj, dict):
            return {k: self.jsonld(v, translated, domain) for k, v in obj.items()}
        if isinstance(obj, list):
            return [self.jsonld(v, translated, domain) for v in obj]
        if isinstance(obj, str):
            if obj.startswith(domain):
                path = obj[len(domain):]
                return f"{domain}/{self.lang}{path}" if path in translated else obj
            return self.text(obj)
        return obj

    def page(self, src, path, translated, domain):
        """HTML русской страницы path → HTML на языке self.lang для адреса /<язык><path>."""
        here = f"/{self.lang}{path}"

        def href(m):
            attr, url = m[1], m[2]
            if url.startswith("https://wa.me/"):
                return f'{attr}="{self.whatsapp(url)}"'
            if re.match(r"(https?:|tel:|mailto:|#|data:)", url):
                return m[0]
            clean, tail = re.match(r"([^?#]*)(.*)", url).groups()
            target = posixpath.normpath(posixpath.join(path, clean))
            target += "/" if clean.endswith("/") and target != "/" else ""
            if target in translated:
                return m[0]  # переведённые страницы лежат в тех же папках, ссылка не меняется
            rel = posixpath.relpath(target, here) + ("/" if target.endswith("/") else "")
            return f'{attr}="{rel}{tail}"'

        # абзацы, где вокруг ссылок есть текст
        def para(m):
            loose = re.sub(r"<a\b[\s\S]*?</a>", "", m[2])
            if "<a " in m[2] and CYR.search(re.sub("<[^>]+>", "", loose)) and not re.search(r"<(?!/?a\b)", m[2]):
                return m[1] + "\0" + self.paragraph(m[2]) + "\0</p>"
            return m[0]
        src = re.sub(r"(<p\b[^>]*>)([\s\S]*?)</p>", para, src)

        out, done = [], False
        for i, chunk in enumerate(re.split(r"\0", src)):
            if i % 2:  # уже переведённый абзац, осталось поправить ссылки
                out.append(re.sub(r'\b(href)="([^"]*)"', href, chunk))
                continue
            for t in TOKEN.split(chunk):
                if t.startswith("<script"):
                    if "ld+json" in t:
                        data = json.loads(re.search(r">([\s\S]*)</script>", t)[1])
                        t = '<script type="application/ld+json">' + json.dumps(
                            self.jsonld(data, translated, domain), ensure_ascii=False) + "</script>"
                    else:
                        t = re.sub(r'\b(src)="([^"]*)"', href, t, count=1)
                elif t.startswith("<!--"):
                    pass
                elif t.startswith("<"):
                    if t.startswith("<html"):
                        t = f'<html lang="{dict((a, b) for a, b, _ in LANGS)[self.lang]}"{' dir="rtl"' if self.lang == "ar" else ""}>'
                    elif self.lang in FONTS and FONTS_URL.search(t):
                        t = FONTS_URL.sub(f"https://fonts.googleapis.com/css2?{FONTS[self.lang]}&amp;display=swap", t)
                    elif 'rel="canonical"' in t or 'property="og:url"' in t:
                        t = t.replace(domain + path, domain + here)
                    elif 'property="og:locale"' in t:
                        t = t.replace("ru_RU", OG_LOCALE[self.lang])
                    else:
                        t = re.sub(r'\b(href|src)="([^"]*)"', href, t)
                        t = re.sub(r'\b(alt|aria-label|content)="([^"]*)"',
                                   lambda m: f'{m[1]}="{html.escape(self.text(html.unescape(m[2])))}"', t)
                else:
                    t = self.node(t)
                out.append(t)
        return "".join(out)


def switcher(path, lang, translated):
    """Переключатель языков: та же страница на другом языке, для непереведённых страниц — главная."""
    if path == "/404.html":
        return ""
    here = path if lang == "ru" else f"/{lang}{path}"
    links = []
    for code, hl, label in LANGS:
        target = (path if path in translated else "/") if code != "ru" else path
        url = target if code == "ru" else f"/{code}{target}"
        if code == lang:
            links.append(f'<span lang="{hl}" aria-current="true">{label}</span>')
        else:
            rel = posixpath.relpath(url, here)
            links.append(f'<a href="{"./" if rel == "." else rel + "/"}" lang="{hl}" hreflang="{hl}">{label}</a>')
    return '<div class="langs">' + "".join(links) + "</div>"


def alternates(path, translated, domain):
    if path not in translated:
        return ""
    tags = [f'<link rel="alternate" hreflang="{hl}" href="{domain}{"" if code == "ru" else "/" + code}{path}">' for code, hl, _ in LANGS]
    return "\n".join(tags + [f'<link rel="alternate" hreflang="x-default" href="{domain}{path}">'])
