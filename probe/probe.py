import sys
sys.path.insert(0,'.')
import generate_brief as g, requests, feedparser, re
from datetime import datetime
now=datetime.now(g.IST)
for f in g.RSS_FEEDS:
    if f['name'] in ('Economic Times Autos','Economic Times Industrial Goods','Economic Times Energy','Economic Times Telecom'):
        r=requests.get(f['url'],headers=g.HTTP_HEADERS,timeout=20); e=feedparser.parse(r.content).entries
        print('ETX',f['name'],r.status_code,r.headers.get('content-type'),len(r.content),len(e),[ (x.get('published'),x.title[:60]) for x in e[:14]])
        res=g._fetch_single_feed(0,f); print('ETY',len(res['items']),res['error'])
    if f['name'].startswith('IBBI'):
        r=requests.get(f['url'],headers=g.ARTICLE_HEADERS,timeout=25); got=g.parse_listing(r.text,f['url'],f['listing']); print('IBBI',r.status_code,len(r.text),[(x['title'][:80],x['published_parsed'][:3],x['link'][-30:]) for x in got[:8]])
        res=g._fetch_single_feed(0,f); print('IBBIY',len(res['items']),res['error'])
