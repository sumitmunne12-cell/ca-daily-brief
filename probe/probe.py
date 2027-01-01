import sys,re
sys.path.insert(0,'.')
import requests, generate_brief as g
from concurrent.futures import ThreadPoolExecutor
def page(u):
    try:
        r=requests.get(u,headers=g.ARTICLE_HEADERS,timeout=25); b=g.parse_listing(r.text,r.url,r"/notifications/[\w-]+-\d{4,}$")
        return ('PAGE',u,r.status_code,len(r.text),'dated',len(b),[(x['title'][:80],x['published_parsed'][:3]) for x in b[:6]])
    except Exception as e: return ('PAGE',u,repr(e)[:150])
B='https://www.rbi.org.in/notifications/'
with ThreadPoolExecutor(8) as p:
    for x in p.map(page,[B+k for k in('standalone-circulars','master-directions','master-circulars','index-to-rbi-circulars','amendment-directions')]): print(*x)
f=next(f for f in g.RSS_FEEDS if f['name'].startswith('News: Tax & Company'))
for i in g._fetch_single_feed(0,f)['items']: print('ITEM',g.headline_weight(i['title']),bool(g.MUST_COVER_PAT.search(i['title'])),i['published'],i['title'][:150])
