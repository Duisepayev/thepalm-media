"""Сборка plan_jan.py: картинки и записи в posts.json. python3 build_jan.py [ключ ...]"""
import json, os, subprocess, sys
from PIL import Image
from plan_jan import POSTS, CAROUSELS, FOOT
from post import post
R = os.path.abspath(os.path.join(os.path.dirname(__file__), '../..')); only = set(sys.argv[1:])
def src(p):
    n = f"{R}/images/tips/src/new-{p['key']}.jpg"
    return n if os.path.exists(n) else f"{R}/images/tips/src/{p['src']}.jpg"
for p in POSTS:
    if not only or p['key'] in only: post(src(p), f"{R}/images/{p['file']}", p['name'], p['topic'], p['tips'], p['price'])
cs = []
for c in CAROUSELS:
    cv = {k: v for k, v in c['slides'][0].items() if k not in ('src', 'key')}
    cv['photo'] = src(c['slides'][0])
    cs.append(dict(slug=c['slug'], slides=[cv] + c['slides'][1:], key=c['key']))
sel = [c['slug'] for c in cs if not only or c['key'] in only]
cj = '/tmp/jan_carousels.json'; json.dump(cs, open(cj, 'w'), ensure_ascii=False)
if sel: subprocess.run([sys.executable, f'{R}/tools/carousel/make.py', cj] + sel, check=True)
pj = f'{R}/posts.json'; q = json.load(open(pj, encoding='utf-8'))
new = [dict(date=p['date'], image=p['file'], title=f"Советы мастера: {p['topic']}, {p['name']}", caption=p['caption'] + FOOT + p['tags']) for p in POSTS]
new += [dict(date=c['date'], images=[f"carousels/{c['slug']}-{i:02d}.jpg" for i in range(1, len(c['slides']) + 1)], title=c['title'], caption=c['caption'] + FOOT + c['tags']) for c in CAROUSELS]
days = {n['date'] for n in new}; assert len(days) == len(new)
q = sorted([x for x in q if x['date'] not in days] + new, key=lambda x: x['date'])
open(pj, 'w', encoding='utf-8').write(json.dumps(q, ensure_ascii=False, indent=1))
print(len(new), new[0]['date'], min(days), max(days), 'макс. подпись', max(len(n['caption']) for n in new))
