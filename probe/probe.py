import sys,re,html,io,csv
sys.path.insert(0,'.')
import requests,feedparser
from concurrent.futures import ThreadPoolExecutor
import generate_brief as g, macro
from datetime import date,timedelta
H=g.ARTICLE_HEADERS
def get(u):
    try:
        r=requests.get(u,headers=H,timeout=25); return r.status_code,r.text
    except Exception as e: return type(e).__name__,''
ET='https://economictimes.indiatimes.com/'
F={'ET Industry':ET+'industry/rssfeeds/13352306.cms','ET Auto':ET+'industry/auto/rssfeeds/13359412.cms','ET Banking':ET+'industry/banking/finance/rssfeeds/13358259.cms','ET Energy':ET+'industry/energy/rssfeeds/13358350.cms','ET Goods':ET+'industry/indl-goods/svs/rssfeeds/13357688.cms','ET Health':ET+'industry/healthcare/biotech/rssfeeds/13358050.cms','ET Telecom':ET+'industry/telecom/rssfeeds/13354103.cms','ET Cons':ET+'industry/cons-products/rssfeeds/13358759.cms','ET Tech':ET+'tech/rssfeeds/13357270.cms','ET Earnings':ET+'markets/stocks/earnings/rssfeeds/10163664.cms','ET Stocks news':ET+'markets/stocks/news/rssfeeds/2146843.cms','ET Commodities':ET+'markets/commodities/rssfeeds/1808152121.cms',
'Mint Industry':'https://www.livemint.com/rss/industry','Mint Markets':'https://www.livemint.com/rss/markets','BL Companies':'https://www.thehindubusinessline.com/companies/feeder/default.rss','BL Commodities':'https://www.thehindubusinessline.com/markets/commodities/feeder/default.rss','BL Logistics':'https://www.thehindubusinessline.com/economy/logistics/feeder/default.rss','BL Agri':'https://www.thehindubusinessline.com/economy/agri-business/feeder/default.rss','BL Policy':'https://www.thehindubusinessline.com/economy/policy/feeder/default.rss','Hindu Industry':'https://www.thehindu.com/business/Industry/feeder/default.rss',
'ETCFO':'https://cfo.economictimes.indiatimes.com/rss/topstories','IFRS':'https://www.ifrs.org/content/ifrs/home/news-and-events/news.rss.xml','IASPlus':'https://www.iasplus.com/en/news/rss','FASB':'https://www.fasb.org/rss','WorldSteel':'https://worldsteel.org/feed/','EIA':'https://www.eia.gov/rss/todayinenergy.xml','SCObserver':'https://www.scobserver.in/feed/','Taxsutra':'https://www.taxsutra.com/rss.xml','ITATOnline':'https://itatonline.org/archives/feed/','ETRealty':'https://realty.economictimes.indiatimes.com/rss/topstories','ETAuto B2B':'https://auto.economictimes.indiatimes.com/rss/topstories','ETEnergy B2B':'https://energy.economictimes.indiatimes.com/rss/topstories','ETHealth B2B':'https://health.economictimes.indiatimes.com/rss/topstories'}
def feed(k):
    s,t=get(F[k]); e=feedparser.parse(t).entries if t else []
    return f"FEED {k} {s} n={len(e)} | "+(e[0].get('published','')+' | '+' || '.join(x.title[:75] for x in e[:5]) if e else '')+(' SUM '+str(len(g.strip_html(e[0].get('summary','')))) if e else '')
P=['https://ibbi.gov.in/en/legal-framework/circulars','https://ibbi.gov.in/','https://www.icai.org/category/announcements','https://www.icai.org/','https://cbic-gst.gov.in/','https://www.cbic.gov.in/','https://taxinformation.cbic.gov.in/','https://gstcouncil.gov.in/','https://www.mca.gov.in/','https://www.dgft.gov.in/CP/','https://www.dgtr.gov.in/','https://incometaxindia.gov.in/Pages/communications/circulars.aspx','https://www.incometax.gov.in/iec/foportal/latest-news','https://dea.gov.in/','https://www.ifrs.org/news-and-events/news/','https://ppac.gov.in/','https://www.mospi.gov.in/','https://itat.gov.in/','https://www.sci.gov.in/','https://www.nseindia.com/','https://tradingeconomics.com/commodities','https://tradingeconomics.com/commodity/steel','https://www.siam.in/','https://www.trai.gov.in/','https://cercind.gov.in/','https://www.nppaindia.nic.in/','https://dpiit.gov.in/','https://www.cci.gov.in/','https://cci.gov.in/media-gallery/press-release']
def page(u):
    s,t=get(u); links=re.findall(r'<a\b[^>]*href=["\']([^"\']+)["\'][^>]*>(.*?)</a>',t,re.S)
    d=re.findall(r'\d{1,2}[-/ .](?:\d{1,2}|[A-Z][a-z]{2,8})[-/ ,.]+20\d\d|[A-Z][a-z]{2,8} \d{1,2}, 20\d\d',t)
    l=[(h[:110],g.strip_html(x)[:80]) for h,x in links if len(g.strip_html(x))>45][:6]
    return f"PAGE {u} {s} len={len(t)} links={len(links)} dates={d[:4]} {l}"
with ThreadPoolExecutor(12) as p:
    a=list(p.map(feed,F)); b=list(p.map(page,P))
print('\n'.join(a)); print('\n'.join(b))
for back in range(0,5):
    d=date.today()-timedelta(days=back); s,t=get(macro.NSE_CLOSE_URL.format(d)); print('NSE',d,s,len(t))
    if s==200:
        print(t[:200]); [print(l) for l in t.splitlines() if re.match(r'Nifty (Bank|IT|Auto|Pharma|Metal|Energy|FMCG|Realty|PSU|Private|Healthcare|Oil|Media|Infra|Financial|Consumer|Midcap 150|Smallcap 250|Commodities|India Def|CPSE|India Tour|Capital)',l,re.I)]; break
s,t=get('https://tradingeconomics.com/commodities')
for r in re.findall(r'<tr[^>]*>(.*?)</tr>',t,re.S)[:110]:
    c=[re.sub(r'\s+',' ',html.unescape(re.sub(r'<[^>]+>','',x))).strip() for x in re.findall(r'<t[dh][^>]*>(.*?)</t[dh]>',r,re.S)]
    if c: print('TE',c)
