# Сборка постов/каруселей 30.11–29.12 из plan_dec.py и запись в posts.json
import json, os, subprocess, sys
from plan_dec import POSTS, CAROUSELS, FOOT
from post import post
R = os.path.abspath('../..')
for p in POSTS:
    post(f"{R}/images/tips/src/{p['src']}.jpg", f"{R}/images/{p['file']}", p['name'], p['topic'], p['tips'], p['price'])
    print('post', p['file'])
cj = '/tmp/dec_carousels.json'
json.dump([{k: c[k] for k in ('slug', 'slides')} for c in CAROUSELS], open(cj, 'w'), ensure_ascii=False)
subprocess.run([sys.executable, f'{R}/tools/carousel/make.py', cj], check=True)
built = {c['slug']: c['images'] for c in json.load(open(cj))}
pj = f'{R}/posts.json'
q = json.load(open(pj, encoding='utf-8'))
have = {x['date'] for x in q}
new = [dict(date=p['date'], image=p['file'], title=f"Советы мастера: {p['topic']}, {p['name']}", caption=p['caption'] + FOOT + p['tags']) for p in POSTS]
new += [dict(date=c['date'], images=['carousels/' + f for f in built[c['slug']]], title=c['title'], caption=c['caption'] + FOOT + c['tags']) for c in CAROUSELS]
new = [n for n in new if n['date'] not in have]
q = sorted(q + new, key=lambda x: x['date'])
open(pj, 'w', encoding='utf-8').write(json.dumps(q, ensure_ascii=False, indent=1))
print('added', len(new))
