import sys, os, re, time, requests, feedparser; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from concurrent.futures import ThreadPoolExecutor
import generate_brief as g
def t(name,u,h=g.HTTP_HEADERS):
    a=time.time()
    try:
        r=requests.get(u,headers=h,timeout=20); n=len(feedparser.parse(r.content).entries) if "listing" not in name else ""
        return f"{name} {r.status_code} {len(r.content)}b entries={n} {time.time()-a:.1f}s srv={r.headers.get('server')} {r.headers.get('retry-after')}",r
    except Exception as e: return f"{name} {type(e).__name__} {time.time()-a:.1f}s",None
A={**g.HTTP_HEADERS,"Accept":"*/*"}; B={**g.HTTP_HEADERS,"Accept":"application/rss+xml,application/xml;q=0.9,text/html;q=0.8","Accept-Language":"en-IN,en;q=0.9"}
for i in range(3):
    for n,u in(("taxguru","https://taxguru.in/feed/"),("ibclaw","https://ibclaw.in/feed/")):
        for hn,h in(("orig",g.HTTP_HEADERS),("any",A),("lang",B)): print(i,t(n+" "+hn,u,h)[0],flush=True)
    time.sleep(3)
q="(CBDT+OR+%22Income+Tax%22+OR+TDS)+India"
print(t("gnews",f"https://news.google.com/rss/search?q={q}+when:3d&hl=en-IN&gl=IN&ceid=IN:en")[0])
m,r=t("bing",f"https://www.bing.com/news/search?q={q}&format=rss&setmkt=en-IN&qft=interval%3d%227%22"); print(m)
if r is not None:
    for e in feedparser.parse(r.content).entries[:8]: print("  ",e.get("published"),"|",e.title[:90],"|",e.link[:200],"|",e.get("news_source"),"|",len(e.get("summary","")))
for n in("press-releases","notifications/standalone-circulars","notifications/amendment-directions","notifications/draft-notifications","speech-and-media/speeches"):
    m,r=t("listing "+n,"https://www.rbi.org.in/"+n); print("==",m)
    if r is None: continue
    for e in g.parse_listing(r.text,r.url,r"/(press-releases|notifications|speeches|draft-notifications)/[\w-]{20,}$")[:7]: print("  ",e["published_parsed"][:3],e["title"][:110],e["link"][-60:])
    i=r.text.find("Invisibles") if n=="press-releases" else -1
    if i<0:
        hit=re.search(r'href="/(?:notifications|speech-and-media/speeches)/(?:[\w-]+/)?[\w-]{35,}"',r.text); i=hit.start() if hit else 0
    print("   RAW",re.sub(r"\s+"," ",r.text[max(0,i-500):i+500]))
