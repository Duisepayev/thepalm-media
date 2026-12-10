#!/usr/bin/env python3
"""Статическая копия royalmaxspa.com (WordPress -> чистый HTML) для Cloudflare Pages.
Usage: python3 build.py <raw_dir>   (raw_dir содержит _pages/ и _files/)
Результат: ./public
"""
import re, sys, os, shutil, json, glob
from datetime import date

RAW = sys.argv[1]
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'public')
SITE = 'https://royalmaxspa.com'
PHONE = '+7 778 580 58 32'
PHONE_E164 = '+77785805832'
WA = '77785805832'

DROP = {'body-massage', 'body-massage-almaty', 'spa-massage-almaty', 'massage-almaty-body',
        'go-to-body-massage', 'about-hotel', 'refund_returns-2', 'shop'}

# SEO: уникальные title/description (только факты со страниц; цены не в описаниях)
SEO = {
 '': ('Массаж в Алматы — Royal Max Spa: массаж и спа-программы',
      'Royal Max Spa в Алматы: классический, стоун, вакуумный и висцеральный массаж, массаж в 4 руки и для двоих, спа-программы. Опытные мастера. Запись: +7 778 580 58 32.'),
 'programmy': ('Программы массажа и спа в Алматы — цены | Royal Max Spa',
      'Программы Royal Max Spa: экспресс-массаж, массаж в 4 руки, для двоих, висцеральный, ароматерапия и спа-программы. Актуальные цены и длительность. Запись: +7 778 580 58 32.'),
 'elementor-6259': ('Мастера массажа в Алматы | Royal Max Spa',
      'Мастера Royal Max Spa в Алматы (Коктем и Горный гигант): сертифицированные специалисты по массажу и спа. Выберите мастера и запишитесь.'),
 'contact': ('Контакты Royal Max Spa — Луганского 1, Алматы',
      'Royal Max Spa: адрес Луганского 1, Алматы. Телефон и WhatsApp +7 778 580 58 32, e-mail info@armonia.kz. Напишите нам, чтобы записаться на массаж.'),
 'blog': ('Блог о массаже: польза, мифы, советы | Royal Max Spa',
      'Статьи о массаже от Royal Max Spa: дренажный и лимфодренажный массаж, тайский массаж, массаж для похудения, мифы и правда, восстановление после травм.'),
 'massage-almaty': ('Massage in Almaty — Royal Max Spa | Massage & Spa Programs',
      'Royal Max Spa in Almaty: relaxing, stone, vacuum and visceral massage, four-hands and couples massage, spa programs. Call or WhatsApp +7 778 580 58 32.'),
 'product/nirvana': ('Программа «Нирвана» — массаж и спа в Алматы | Royal Max Spa',
      None),
}
TITLE_SUFFIX_FIX = {  # слабые заголовки продуктов -> понятнее
 'product/garmoniya': None, 'product/probuzhdenie': None, 'product/ekspress': None, 'product/gossip-girl': None,
}
H1_FALLBACK = {  # на страницах без <h1> добавляем видимый-для-роботов h1 (sr-only)
 '': 'Массаж и спа в Алматы — Royal Max Spa',
 'programmy': 'Программы массажа и спа в Алматы',
 'elementor-6259': 'Мастера массажа Royal Max Spa',
 'contact': 'Контакты Royal Max Spa в Алматы',
 'blog': 'Блог о массаже',
 'massage-almaty': 'Massage in Almaty — Royal Max Spa',
}
HREFLANG = {'': 'massage-almaty', 'massage-almaty': ''}

def url_of(slug): return SITE + '/' + (slug + '/' if slug else '')

def clean(html, slug):
    h = html
    # служебное WP
    h = re.sub(r'<link[^>]+rel=["\'](?:pingback|shortlink|EditURI|https://api\.w\.org/)["\'][^>]*>\s*', '', h)
    h = re.sub(r'<link[^>]+(?:oembed|wp-json|/feed/)[^>]*>\s*', '', h)
    h = re.sub(r'<link[^>]+rel=["\']alternate["\'][^>]+type=["\']application/(?:rss|json)[^>]*>\s*', '', h)
    h = re.sub(r'<meta\s+name=["\']generator["\'][^>]*>\s*', '', h)
    h = re.sub(r'<meta[^>]+maxroyal\.kz[^>]*>\s*', '', h)
    h = re.sub(r'<script[^>]*>\s*window\._wpemojiSettings.*?</script>\s*', '', h, flags=re.S)
    h = re.sub(r'<script[^>]+wp-emoji[^>]*></script>\s*', '', h)
    h = re.sub(r'<script[^>]+wp-embed[^>]*></script>\s*', '', h)
    h = re.sub(r'\?(?:nc=1)(?=["\'#])', '', h)
    h = h.replace('&#038;nc=1', '')
    # локальные ассеты -> корневые пути (в т.ч. JSON-экранированные)
    h = re.sub(r'https?:(?:\\?/){2}royalmaxspa\.com(\\?/)(wp-content|wp-includes)', lambda m: m.group(1) + m.group(2), h)
    # внутренние ссылки в <a> -> относительные
    def a_fix(m):
        t = m.group(0)
        t = t.replace('href="https://royalmaxspa.com/', 'href="/').replace("href='https://royalmaxspa.com/", "href='/")
        return t
    h = re.sub(r'<a\s[^>]*>', a_fix, h)
    h = re.sub(r'<link[^>]+wlwmanifest[^>]*>\s*', '', h)
    h = h.replace('https://maxroyal.kz/wp-content/uploads/2023/08/cropped-m_icon1-1.png', SITE + '/wp-content/uploads/2023/08/cropped-m_icon1-192x192.png')
    h = re.sub(r'href=(["\'])(/[^"\']*?)\s+\1', r'href=\1\2\1', h)
    h = re.sub(r'href=(["\'])/author/[^"\']*\1', r'href=\1/blog/\1', h)
    h = re.sub(r'href=(["\'])/product-category/[^"\']*\1', r'href=\1/programmy/\1', h)
    for a, b in [('2024/08/stoun.jpg', '2024/09/rajskoe-naslazhdenie.png'), ('2024/08/aromamaslo.jpg', '2024/09/balijskij-massazh.png'),
                 ('2024/08/perkussiya.jpg', '2024/09/perkussiya.jpg'), ('2024/08/goryachee-maslo.jpg', '2024/09/goryachee-maslo.jpg'),
                 ('2024/08/vak-masazh.jpg', '2024/09/vak-masazh.jpg')]:
        h = h.replace(a, b)
    # ссылки на удалённые страницы -> главная
    for d in DROP:
        h = re.sub(r'href=(["\'])/%s/?\1' % re.escape(d), r'href=\1/\1', h)
    return h

def set_title_desc(h, slug, t, d):
    if t:
        h = re.sub(r'<title>.*?</title>', '<title>%s</title>' % t, h, count=1, flags=re.S)
        h = re.sub(r'(<meta property="og:title" content=")[^"]*(")', r'\g<1>%s\2' % t, h)
    if d:
        h = re.sub(r'<meta name="description"[^>]*>\s*', '', h)
        h = re.sub(r'<meta property="og:description"[^>]*>\s*', '', h)
        add = '<meta name="description" content="%s" />\n<meta property="og:description" content="%s" />\n' % (d, d)
        h = h.replace('<link rel="canonical"', add + '<link rel="canonical"', 1)
    return h

def ldjson(slug, html):
    org = {
      "@context": "https://schema.org", "@type": "HealthAndBeautyBusiness", "@id": SITE + "/#business",
      "name": "Royal Max Spa", "url": SITE + "/", "telephone": PHONE_E164, "email": "info@armonia.kz",
      "image": SITE + "/wp-content/uploads/2024/06/section-elementor-section-2.png",
      "address": {"@type": "PostalAddress", "streetAddress": "Луганского 1", "addressLocality": "Алматы", "addressCountry": "KZ"},
      "sameAs": [], "priceRange": "₸",
    }
    return '<script type="application/ld+json">%s</script>\n' % json.dumps(org, ensure_ascii=False)

SR = '<style>.sr-only{position:absolute;width:1px;height:1px;padding:0;margin:-1px;overflow:hidden;clip:rect(0,0,0,0);white-space:nowrap;border:0}</style>'
FORM_JS = '''<script>
document.addEventListener('submit',function(e){var f=e.target;if(!f.classList||!f.classList.contains('wpcf7-form'))return;e.preventDefault();
var v=function(n){var i=f.querySelector('[name="'+n+'"]');return i&&i.value?i.value.trim():''};
var parts=['Здравствуйте, пишу с сайта royalmaxspa.com.'];var nm=(v('first-name')+' '+v('last-name')).trim();if(nm)parts.push('Имя: '+nm);
if(v('phone'))parts.push('Телефон: '+v('phone'));if(v('your-email'))parts.push('Email: '+v('your-email'));
var m=f.querySelector('textarea');if(m&&m.value)parts.push(m.value.trim());
window.location.href='https://wa.me/%s?text='+encodeURIComponent(parts.join('\\n'));},true);
</script>''' % WA

def remove_testimonials(h):
    from bs4 import BeautifulSoup
    s = BeautifulSoup(h, 'lxml')
    for sec in s.select('section.ova-testimonial'):
        w = sec.find_parent(class_='elementor-element') or sec
        w.decompose()
    out = str(s)
    return out if out.lstrip().lower().startswith('<!doctype') else '<!DOCTYPE html>\n' + out

def drop_empty_heading_sections(h, texts=('Гости нас любят',)):
    if not any(t in h for t in texts): return h
    from bs4 import BeautifulSoup
    s = BeautifulSoup(h, 'lxml')
    for sec in s.select('section.elementor-top-section'):
        if sec.get_text(' ', strip=True) in texts: sec.decompose()
    out = str(s)
    return out if out.lstrip().lower().startswith('<!doctype') else '<!DOCTYPE html>\n' + out

def process(slug, raw):
    h = clean(raw, slug)
    t, d = SEO.get(slug, (None, None))
    if slug in SEO or True:
        h = set_title_desc(h, slug, t, d)
    # hreflang
    if slug in HREFLANG:
        other = HREFLANG[slug]
        ru, en = ('', 'massage-almaty')
        tags = ('<link rel="alternate" hreflang="ru" href="%s" />\n<link rel="alternate" hreflang="en" href="%s" />\n'
                '<link rel="alternate" hreflang="x-default" href="%s" />\n') % (url_of(ru), url_of(en), url_of(ru))
        h = h.replace('<link rel="canonical"', tags + '<link rel="canonical"', 1)
        h = re.sub(r'<html lang="[^"]*"', '<html lang="%s"' % ('en' if slug == 'massage-almaty' else 'ru'), h, count=1)
    if slug == 'massage-almaty':  # шаблонные демо-отзывы (фото с demo.ovatheme.com) — убираем
        h = remove_testimonials(h)
    h = drop_empty_heading_sections(h)
    if slug == 'blog':
        h = re.sub(r'<link[^>]+rel=["\']next["\'][^>]*>\s*', '', h)
        h = re.sub(r'<a[^>]+href=["\']/blog/page/2/["\'][^>]*>.*?</a>', '', h, flags=re.S)
        more = ('<section style="max-width:900px;margin:40px auto;padding:0 16px"><h2>Ещё статьи</h2><ul>'
                '<li><a href="/drenazhnyj-massazh-polnoe-rukovodstvo/">Дренажный массаж: полное руководство</a></li>'
                '<li><a href="/pohudeniye/">Массаж для похудения и коррекции: мифы и правда</a></li>'
                '<li><a href="/tabu-v-massazhe-mify-i-pravda/">Табу в массаже: мифы и правда</a></li></ul></section>')
        h = h.replace('</body>', more + '</body>', 1)
    # h1 для страниц без h1
    if slug in H1_FALLBACK and '<h1' not in h:
        h = h.replace('</head>', SR + '</head>', 1)
        h = re.sub(r'(<body[^>]*>)', r'\1<h1 class="sr-only">%s</h1>' % H1_FALLBACK[slug], h, count=1)
    if slug in ('', 'contact', 'massage-almaty'):
        h = h.replace('</head>', ldjson(slug, h) + '</head>', 1)
    if slug == 'contact':
        h = h.replace('</body>', FORM_JS + '</body>', 1)
    # проверка: старые номера
    return h

def main():
    if os.path.exists(OUT): shutil.rmtree(OUT)
    os.makedirs(OUT)
    # файлы
    for root, _, files in os.walk(os.path.join(RAW, '_files')):
        for f in files:
            src = os.path.join(root, f)
            rel = os.path.relpath(src, os.path.join(RAW, '_files'))
            dst = os.path.join(OUT, rel); os.makedirs(os.path.dirname(dst), exist_ok=True); shutil.copy2(src, dst)
            if f.endswith(('.css', '.js')) and 'bundle' not in f:
                try:
                    t = open(dst, encoding='utf8').read()
                    t2 = re.sub(r'https?:(\\?/){2}royalmaxspa\.com(\\?/)(wp-content|wp-includes)', lambda m: m.group(2) + m.group(3), t)
                    if t2 != t: open(dst, 'w', encoding='utf8').write(t2)
                except UnicodeDecodeError: pass
    pages = []
    for src in glob.glob(os.path.join(RAW, '_pages', '**', 'index.html'), recursive=True):
        slug = os.path.relpath(os.path.dirname(src), os.path.join(RAW, '_pages')).strip('.')
        slug = '' if slug in ('', '.') else slug
        if slug in DROP: continue
        raw = open(src, encoding='utf8').read()
        h = process(slug, raw)
        dst = os.path.join(OUT, slug, 'index.html'); os.makedirs(os.path.dirname(dst), exist_ok=True)
        open(dst, 'w', encoding='utf8').write(h)
        m = re.search(r'article:modified_time" content="(\d{4}-\d\d-\d\d)', raw)
        pages.append((slug, m.group(1) if m else date.today().isoformat()))
    # sitemap/robots/redirects/headers/404
    prio = lambda s: '1.0' if s == '' else ('0.9' if s in ('programmy', 'massage-almaty', 'elementor-6259', 'contact') else '0.7')
    sm = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for s, lm in sorted(pages):
        sm.append('<url><loc>%s</loc><lastmod>%s</lastmod><priority>%s</priority></url>' % (url_of(s), lm, prio(s)))
    sm.append('</urlset>')
    open(os.path.join(OUT, 'sitemap.xml'), 'w').write('\n'.join(sm) + '\n')
    open(os.path.join(OUT, 'robots.txt'), 'w').write('User-agent: *\nAllow: /\n\nSitemap: %s/sitemap.xml\n' % SITE)
    red = ['/body-massage/ / 301', '/body-massage-almaty/ / 301', '/spa-massage-almaty/ / 301', '/massage-almaty-body/ / 301',
           '/go-to-body-massage/ / 301', '/about-hotel/ / 301', '/refund_returns-2/ / 301', '/shop/ /programmy/ 301',
           '/cart/ /programmy/ 301', '/checkout/ /programmy/ 301', '/my-account/ / 301',
           '/category/uncategorized/ /blog/ 301', '/author/* /blog/ 301', '/feed/ /blog/ 301', '/comments/feed/ /blog/ 301',
           '/product-category/* /programmy/ 301', '/index.php / 301']
    open(os.path.join(OUT, '_redirects'), 'w').write('\n'.join(red) + '\n')
    open(os.path.join(OUT, '_headers'), 'w').write(
        '/wp-content/*\n  Cache-Control: public, max-age=31536000, immutable\n/wp-includes/*\n  Cache-Control: public, max-age=31536000, immutable\n'
        '/*\n  X-Content-Type-Options: nosniff\n  Referrer-Policy: strict-origin-when-cross-origin\n')
    open(os.path.join(OUT, '404.html'), 'w', encoding='utf8').write(
        '<!doctype html><html lang="ru"><head><meta charset="utf-8"><meta name="robots" content="noindex"><title>Страница не найдена — Royal Max Spa</title>'
        '<meta name="viewport" content="width=device-width,initial-scale=1"></head><body style="font-family:sans-serif;text-align:center;padding:15vh 1rem">'
        '<h1>Страница не найдена</h1><p><a href="/">На главную</a> · <a href="/programmy/">Программы</a></p></body></html>')
    print('pages', len(pages))

main()
