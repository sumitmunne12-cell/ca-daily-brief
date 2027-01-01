"""Temporary: which public sources answer from a GitHub runner. Removed before merge."""
import re, sys, requests, feedparser
from concurrent.futures import ThreadPoolExecutor
UA={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36","Accept":"text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8","Accept-Language":"en-IN,en;q=0.9"}
FEEDS="""https://rbi.org.in/pressreleases_rss.xml
https://www.rbi.org.in/pressreleases_rss.xml
https://www.rbi.org.in/notifications_rss.xml
https://www.rbi.org.in/speeches_rss.xml
https://www.rbi.org.in/Publication_rss.xml
https://website.rbi.org.in/web/rbi/press-releases
https://www.sebi.gov.in/sebirss.xml
https://www.pib.gov.in/RssMain.aspx?ModId=6&Lang=1&Regid=3
https://pib.gov.in/RssMain.aspx?ModId=6&Lang=1&Regid=1
https://www.federalreserve.gov/feeds/speeches.xml
https://www.federalreserve.gov/feeds/press_monetary.xml
https://www.bis.org/doclist/cbspeeches.rss
https://www.bis.org/doclist/wppubls.rss
https://www.bis.org/doclist/all_pressrels.rss
https://www.ecb.europa.eu/rss/press.html
https://www.bankofengland.co.uk/rss/news
https://www.imf.org/en/Blogs/rss
https://www.imf.org/en/News/RSS?language=eng
https://www.nber.org/rss/new.xml
https://cepr.org/rss/vox-content
https://www.ideasforindia.in/rss
https://blogs.worldbank.org/en/rss.xml
https://libertystreeteconomics.newyorkfed.org/feed/
https://fredblog.stlouisfed.org/feed/
https://www.scconline.com/blog/feed/
https://www.livelaw.in/rss/top-stories
https://www.livelaw.in/google_feeds.xml
https://www.barandbench.com/feed
https://www.verdictum.in/feed
https://www.taxscan.in/feed
https://a2ztaxcorp.net/feed/
https://ibclaw.in/feed/
https://corporate.cyrilamarchandblogs.com/feed/
https://www.iasplus.com/en/rss
https://www.ifrs.org/rss
https://www.business-standard.com/rss/economy-102.rss
https://www.business-standard.com/rss/finance-103.rss
https://www.business-standard.com/rss/companies-101.rss
https://www.thehindubusinessline.com/economy/feeder/default.rss
https://www.thehindubusinessline.com/money-and-banking/feeder/default.rss
https://www.thehindubusinessline.com/companies/feeder/default.rss
https://www.thehindu.com/business/Economy/feeder/default.rss
https://www.financialexpress.com/economy/feed/
https://indianexpress.com/section/explained/explained-economics/feed/
https://www.livemint.com/rss/companies
https://www.livemint.com/rss/money
https://www.livemint.com/rss/opinion
https://economictimes.indiatimes.com/industry/banking/finance/rssfeeds/13358259.cms
https://economictimes.indiatimes.com/markets/bonds/rssfeeds/2146846.cms
https://economictimes.indiatimes.com/markets/stocks/earnings/rssfeeds/81765182.cms
https://economictimes.indiatimes.com/news/company/rssfeeds/2143429.cms
https://cfo.economictimes.indiatimes.com/rss/topstories""".split()
PAGES={
"te_in":"https://tradingeconomics.com/india/indicators",
"te_us":"https://tradingeconomics.com/united-states/indicators",
"rbi_pr":"https://www.rbi.org.in/Scripts/BS_PressReleaseDisplay.aspx",
"rbi_nt":"https://www.rbi.org.in/Scripts/NotificationUser.aspx",
"rbi_home":"https://www.rbi.org.in/",
"rbi_wss":"https://www.rbi.org.in/Scripts/WSSViewDetail.aspx?TYPE=Section&PARAM1=2",
"sebi_circ":"https://www.sebi.gov.in/sebiweb/home/HomeAction.do?doListing=yes&sid=1&ssid=7&smid=0",
"sebi_consult":"https://www.sebi.gov.in/sebiweb/home/HomeAction.do?doListing=yes&sid=4&ssid=38&smid=35",
"sebi_press":"https://www.sebi.gov.in/sebiweb/home/HomeAction.do?doListing=yes&sid=6&ssid=23&smid=0",
"pib_all":"https://www.pib.gov.in/allRel.aspx",
"mospi_api":"https://api.mospi.gov.in/",
"mospi":"https://www.mospi.gov.in/",
"cga":"https://cga.nic.in/",
"ccil":"https://www.ccilindia.com/",
"wgb_in":"https://www.worldgovernmentbonds.com/country/india/",
"wgb_curve":"https://www.worldgovernmentbonds.com/bond-historical-data/india/2-years/",
"fred":"https://fred.stlouisfed.org/graph/fredgraph.csv?id=DGS2,DGS10,BAMLC0A0CM,BAMLH0A0HYM2&cosd=2026-12-15",
"fred_cpi":"https://fred.stlouisfed.org/graph/fredgraph.csv?id=CPIAUCSL&cosd=2025-06-01",
"ust":"https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/2026/all?type=daily_treasury_yield_curve&field_tdr_date_value=2026&page&_format=csv",
"nse_pe":"https://nsearchives.nseindia.com/content/indices/ind_close_all_31122026.csv",
"nse_pe2":"https://archives.nseindia.com/content/indices/ind_close_all_31122026.csv",
"nifty_pe3":"https://www.niftyindices.com/Daily_Snapshot/ind_close_all_31122026.csv",
"te_2y":"https://tradingeconomics.com/india/2-year-note-yield",
"nfra":"https://nfra.gov.in/",
"ibbi":"https://ibbi.gov.in/en/whats-new",
"cbic":"https://www.cbic.gov.in/",
"itax":"https://incometaxindia.gov.in/Pages/communications/index.aspx",
"ifrs_news":"https://www.ifrs.org/news-and-events/news/",
"kanoon":"https://indiankanoon.org/search/?formInput=dividend+malaysia+doctypes:supremecourt&sortby=mostrecent",
}
def get(u):
    try:
        r=requests.get(u,headers=UA,timeout=25); return r,None
    except Exception as e: return None,f"{type(e).__name__}: {str(e)[:120]}"
def feed(u):
    r,e=get(u)
    if e: return f"FEED {u}\n   ERR {e}"
    p=feedparser.parse(r.content); o=[f"FEED {u}\n   {r.status_code} {len(r.content)}b entries={len(p.entries)}"]
    for x in p.entries[:5]:
        o.append(f"   - {x.get('published',x.get('updated','?'))[:31]} | {x.get('title','')[:120]} | {x.get('link','')[:110]} | sum={len(x.get('summary',''))}")
    return "\n".join(o)
WANT=re.compile(r"GDP|Inflation|PMI|Industrial Prod|Balance of Trade|Current Account|Budget|Foreign Exchange|Loan Growth|Interest Rate|Cash Reserve|Unemployment|Payroll|Fiscal|Money Supply|Infrastructure|Deposit|Producer",re.I)
def page(k):
    u=PAGES[k]; r,e=get(u)
    if e: return f"PAGE {k} {u}\n   ERR {e}"
    t=r.text; o=[f"PAGE {k} {u}\n   {r.status_code} {len(r.content)}b ct={r.headers.get('content-type')} final={r.url[:120]}"]
    if k.startswith("te_") and "indicators" in u:
        seen=set()
        for row in re.findall(r"<tr[^>]*>(.*?)</tr>",t,re.S):
            c=[re.sub(r"\s+"," ",re.sub(r"<[^>]+>","",x)).strip() for x in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>",row,re.S)]
            if c and WANT.search(c[0]) and tuple(c) not in seen: seen.add(tuple(c)); o.append("   "+" | ".join(c))
        m=re.search(r"<tr[^>]*>(?:(?!</tr>).)*GDP Annual Growth(?:(?!</tr>).)*</tr>",t,re.S); o.append("   RAW "+(re.sub(r"\s+"," ",m.group(0))[:900] if m else "none"))
    elif "csv" in (r.headers.get("content-type") or "") or "csv" in u:
        L=t.splitlines(); o+=["   "+x[:220] for x in L[:6]+["..."]+L[-4:]]
    else:
        links=[(re.sub(r"\s+"," ",re.sub(r"<[^>]+>","",b)).strip(),a) for a,b in re.findall(r"<a[^>]+href=[\"']([^\"']+)[\"'][^>]*>(.*?)</a>",t,re.S|re.I)]
        links=[l for l in links if len(l[0])>35][:12]
        o+=[f"   - {a[:130]} -> {b[:130]}" for a,b in links] or ["   "+re.sub(r"\s+"," ",re.sub(r"<[^>]+>"," ",re.sub(r"<(script|style).*?</\1>","",t,flags=re.S)))[:500]]
    return "\n".join(o)
with ThreadPoolExecutor(12) as ex:
    for s in ex.map(feed,FEEDS): print(s,flush=True)
    for s in ex.map(page,PAGES): print(s,flush=True)
