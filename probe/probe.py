import sys,re
sys.path.insert(0,'.')
import requests, feedparser, generate_brief as g
from concurrent.futures import ThreadPoolExecutor
def page(u):
    try:
        r=requests.get(u,headers=g.ARTICLE_HEADERS,timeout=25); t=r.text
        a=re.findall(r'/notifications/[\w-]+-\d{5,}',t); b=g.parse_listing(t,r.url,r"/notifications/[\w-]+-\d{5,}$")
        return ('PAGE',u,r.status_code,len(t),r.url,'raw',len(set(a)),'dated',len(b),[(x['title'][:60],x['published_parsed'][:3]) for x in b[:3]],sorted(set(re.findall(r'href="(/[a-z-]*notif[^"]{0,80})"',t)))[:8])
    except Exception as e: return ('PAGE',u,repr(e)[:150])
def feed(u):
    try:
        r=requests.get(u,headers=g.HTTP_HEADERS,timeout=25); e=feedparser.parse(r.content).entries
        return ('FEED',u[-110:],r.status_code,len(e),[x.title[:110] for x in e[:14]])
    except Exception as e: return ('FEED',u,repr(e)[:150])
B='https://www.rbi.org.in/'
q='(CBDT+OR+CBIC+OR+MCA)+(amends+OR+notifies+OR+notification+OR+%22amendment+rules%22)+when:3d'
q2='(CBDT+OR+CBIC)+(amends+OR+notifies+OR+GAAR+OR+%22income-tax+rules%22)+when:3d'
with ThreadPoolExecutor(8) as p:
    for x in list(p.map(page,[B,B,B,B+'notifications',B+'notifications/',B+'en/notifications',B+'regulations/notifications','https://www.rbi.org.in/Scripts/NotificationUser.aspx','https://rbi.org.in/notifications_rss.xml'])) : print(*x)
    for x in p.map(feed,[f'https://news.google.com/rss/search?q={k}&hl=en-IN&gl=IN&ceid=IN:en' for k in(q,q2)]+[g.bing_news_url(f'https://news.google.com/rss/search?q={q2}&hl=en-IN')]+['https://rbi.org.in/notifications_rss.xml']): print(*x)
