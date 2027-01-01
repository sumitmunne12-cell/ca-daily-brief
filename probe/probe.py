import re, requests, sys, json
from concurrent.futures import ThreadPoolExecutor
UA={"User-Agent":"Mozilla/5.0 (compatible; CA-Daily-Brief/2.1; +https://github.com/sumitmunne12-cell/ca-daily-brief)","Accept":"text/html,application/xhtml+xml;q=0.9,*/*;q=0.8"}
def get(u,**k):
    try: return requests.get(u,headers=UA,timeout=20,**k)
    except Exception as e: return f"{type(e).__name__} {str(e)[:100]}"
sq=lambda s:re.sub(r"\s+"," ",s)
txt=lambda s:sq(re.sub(r"<[^>]+>"," ",re.sub(r"<(script|style).*?</\1>","",s,flags=re.S))).strip()
def links(t,pat=None,n=25,mn=3):
    out=[]
    for a,b in re.findall(r"<a[^>]+href=[\"']([^\"']+)[\"'][^>]*>(.*?)</a>",t,re.S|re.I):
        b=txt(b)
        if len(b)>=mn and (not pat or re.search(pat,a+" "+b,re.I)): out.append(f"   - {b[:110]} -> {a[:150]}")
    return list(dict.fromkeys(out))[:n]
def snip(t,key,before=300,after=900,nth=0):
    ps=[m.start() for m in re.finditer(key,t)]
    return sq(t[max(0,ps[nth]-before):ps[nth]+after]) if len(ps)>nth else f"no match {key}"
def job(f):
    try: return f()
    except Exception as e: return f"{f.__name__} EXC {type(e).__name__} {e}"
J=[]
def j(f): J.append(f); return f
def head(n,u,r): return f"=== {n} {u}\n   "+(r if isinstance(r,str) else f"{r.status_code} {len(r.content)}b {r.url[:120]}")
@j
def rbi_home():
    r=get("https://www.rbi.org.in/"); o=[head("rbi_home","",r)]
    if not isinstance(r,str): o+=links(r.text,r"press|notif|circular|speech|master|weekly|bulletin|statist|rss|feed",70); o.append("RAW "+snip(r.text,r"press-release",200,1500,3))
    return "\n".join(o)
for p in ["press-releases","notifications","web/rbi/press-releases","web/rbi/notifications","speeches","rss","web/rbi/rss","publications/weekly-statistical-supplement","publications/weekly"]:
    def f(p=p):
        u="https://www.rbi.org.in/"+p; r=get(u); o=[head("rbi",u,r)]
        if not isinstance(r,str) and r.status_code==200:
            o+=links(r.text,r"prid|press-release|notification|speech|/20\d\d|weekly|rss",25,20)[:14]
            o.append("RAW "+snip(r.text,r"(Dec|Jan|December|January) ?\d{0,2},? 202[67]",500,1100))
        return "\n".join(o)
    j(f)
for u in ["https://www.pib.gov.in/allRel.aspx?reg=3&lang=1","https://www.pib.gov.in/RssMain.aspx?ModId=6&Lang=1&reg=3","https://pib.gov.in/RssMain.aspx?ModId=6&reg=3&lang=1","https://www.pib.gov.in/PMContents/PMContents.aspx?menuid=3&Lang=1&RegionId=3&reg=3","https://www.pib.gov.in/AllReleasem.aspx?MenuId=3&reg=3&lang=1"]:
    def f(u=u):
        r=get(u); o=[head("pib",u,r)]
        if not isinstance(r,str): o+=links(r.text,r"PRID",12,20) or ["   "+sq(r.text[:900])]; o.append("RAW "+snip(r.text,"PRID=",500,500))
        return "\n".join(o)
    j(f)
for n,u in {"circ":"https://www.sebi.gov.in/sebiweb/home/HomeAction.do?doListing=yes&sid=1&ssid=7&smid=0","press":"https://www.sebi.gov.in/sebiweb/home/HomeAction.do?doListing=yes&sid=6&ssid=23&smid=0","consult":"https://www.sebi.gov.in/sebiweb/home/HomeAction.do?doListing=yes&sid=4&ssid=38&smid=35"}.items():
    def f(n=n,u=u):
        r=get(u); o=[head("sebi "+n,u,r)]
        if not isinstance(r,str):
            i=r.text.find("dec-2026/"); o.append("RAW "+sq(r.text[max(0,i-700):i+900]))
        return "\n".join(o)
    j(f)
@j
def sebi_body():
    u="https://www.sebi.gov.in/legal/circulars/dec-2026/advertisement-code-for-online-bond-platform-providers-obpps-_106527.html"; r=get(u)
    return head("sebi_body",u,r)+("" if isinstance(r,str) else "\n   "+txt(r.text)[:500]+"\n   "+str(re.findall(r"<iframe[^>]+>",r.text)[:2]))
@j
def nfra():
    r=get("https://nfra.gov.in/"); return head("nfra","",r)+("" if isinstance(r,str) else "\nRAW "+snip(r.text,"External Confirmations",900,500))
@j
def iasplus():
    r=get("https://www.iasplus.com/en/rss"); return head("iasplus","",r)+("" if isinstance(r,str) else "\n"+"\n".join(links(r.text,r"rss",12)))
@j
def ifrs():
    r=get("https://www.ifrs.org/news-and-events/news/"); return head("ifrs","",r)+("" if isinstance(r,str) else "\n"+"\n".join(links(r.text,r"/news/20|updates/|/20\d\d/",15)))
for u in ["https://tradingeconomics.com/india/calendar","https://tradingeconomics.com/calendar"]:
    def f(u=u):
        r=get(u); o=[head("tecal",u,r)]
        if not isinstance(r,str):
            i=r.text.find("data-event"); o.append("RAW "+sq(r.text[max(0,i-900):i+2500])[:2600])
            for row in re.findall(r"<tr[^>]*data-country=.india.[^>]*>.*?(?=<tr[^>]*data-country|</tbody>)",r.text,re.S|re.I)[:30]: o.append("   ROW "+txt(row)[:170])
        return "\n".join(o)
    j(f)
@j
def te_ind():
    r=get("https://tradingeconomics.com/india/indicators"); return head("te_ind","",r)+("" if isinstance(r,str) else f"\n   rows={len(re.findall('<tr',r.text))} "+snip(r.text,"Industrial Production",200,700))
for s in ["india/2-year-note-yield","india/inflation-cpi","india/construction-output"]:
    def f(s=s):
        r=get("https://tradingeconomics.com/"+s); return head("te",s,r)+("" if isinstance(r,str) else "\n   "+" ## ".join(sq(x)[:600] for x in re.findall(r'<meta (?:id="metaDesc" )?name="description" content="([^"]+)',r.text)[:1])+"\n   H2 "+" | ".join(txt(x)[:400] for x in re.findall(r'id="description"[^>]*>(.*?)</',r.text,re.S)[:2]))
    j(f)
for h in ["nsearchives.nseindia.com/content/indices","archives.nseindia.com/content/indices","www.niftyindices.com/Daily_Snapshot"]:
    for d in ["31122026","31122025","29122023"]:
        def f(h=h,d=d):
            u=f"https://{h}/ind_close_all_{d}.csv"; r=get(u); return head("nse",u,r)+("" if isinstance(r,str) else "\n   "+"\n   ".join(x[:170] for x in r.text.splitlines() if re.match(r"(Nifty 50|Nifty Bank|Nifty IT|NIFTY Midcap 100|Nifty Midcap 150),",x,re.I)))
        j(f)
@j
def nselist():
    r=get("https://nsearchives.nseindia.com/content/indices/ind_close_all_31122026.csv"); return "names "+", ".join(x.split(",")[0] for x in r.text.splitlines()[1:60])
@j
def fred():
    u="https://fred.stlouisfed.org/graph/fredgraph.csv?id=BAMLH0A0HYM2&cosd=2026-12-15"
    try: r=requests.get(u,timeout=20); return f"=== fred {r.status_code} {r.text[:300]}"
    except Exception as e: return f"=== fred {type(e).__name__}"
@j
def ust27():
    r=get("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/2027/all?type=daily_treasury_yield_curve&field_tdr_date_value=2027&page&_format=csv"); return head("ust27","",r)+("" if isinstance(r,str) else "\n   "+r.text[:200])
with ThreadPoolExecutor(10) as ex:
    for s in ex.map(job,J): print(s,flush=True)
