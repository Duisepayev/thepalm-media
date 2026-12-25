# royalmaxspa.com — статическая копия (Cloudflare Pages)

Чистый HTML/CSS/JS вместо WordPress. Готовый сайт — в `public/`.

## Cloudflare Pages
- Workers & Pages → Create → Pages → Connect to Git → репозиторий `thepalm-media`
- Project name: `royalmax-site`, Production branch: `main`
- Framework preset: None; Build command: пусто; **Build output directory: `royalmax-site/public`**
- Custom domains: `royalmaxspa.com` и `www.royalmaxspa.com` (после проверки на `*.pages.dev`)
- Редиректы — `public/_redirects`, кэш-заголовки — `public/_headers`

## Что изменено относительно WordPress
- Убраны служебные ссылки WP (xmlrpc, wp-json, feed, oembed, emoji), мусорные demo-блоки (отзывы-заглушки, пустой заголовок «Гости нас любят»).
- Не перенесены (301 на главную): body-massage, body-massage-almaty, spa-massage-almaty, massage-almaty-body, go-to-body-massage, about-hotel (шаблон отеля), refund_returns-2 (образец), shop/cart/checkout (→ /programmy/).
- SEO: уникальные title/description на основных страницах, h1 где его не было, hreflang ru/en, JSON-LD (HealthAndBeautyBusiness), canonical, sitemap.xml, robots.txt.
- Форма на «Контакты» открывает WhatsApp +7 778 580 58 32 с заполненным текстом (почтового бэкенда нет).
- Лента Instagram — снимок на 10.12.2026 (обновляться не будет).

`build.py <raw_dir>` пересобирает `public/` из исходной выгрузки (`_pages/`, `_files/`).
