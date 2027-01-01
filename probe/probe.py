import sys,re,html
sys.path.insert(0,'.')
import requests, generate_brief as g
from concurrent.futures import ThreadPoolExecutor
def get(u):
    try: r=requests.get(u,headers=g.ARTICLE_HEADERS,timeout=25); return r.text
    except Exception as e: return str(e)
U=['https://tradingeconomics.com/commodities','https://ibbi.gov.in/','https://cbic-gst.gov.in/','https://cci.gov.in/media-gallery/press-release','https://gstcouncil.gov.in/','https://ppac.gov.in/','https://www.icai.org/','https://www.ifrs.org/news-and-events/news/','https://www.incometax.gov.in/iec/foportal/latest-news','https://www.trai.gov.in/notifications/press-release','https://cercind.gov.in/']
with ThreadPoolExecutor(11) as p: T=dict(zip(U,p.map(get,U)))
t=T[U[0]]; i=t.find('<table'); print('TEC',t.count('<tr'),t.count('<td'),re.sub(r'\s+',' ',t[i:i+3500]))
for r in re.findall(r'<tr[^>]*data-symbol[^>]*>(.*?)</tr>',t,re.S|re.I)[:95]:
    print('TER',[re.sub(r'\s+',' ',html.unescape(re.sub(r'<[^>]+>','',x))).strip() for x in re.findall(r'<td[^>]*>(.*?)</td>',r,re.S)], re.findall(r'href=["\'](/commodity/[^"\']+)',r)[:1])
def near(name,u,pat,n=5):
    t=T[u]
    for m in list(re.finditer(pat,t))[:n]: print(name,re.sub(r'\s+',' ',t[max(0,m.start()-350):m.end()+450])); print('--')
near('IBBI',U[1],r'uploads/whatsnew/',3); near('IBBIL',U[1],r'uploads/legalframwork/',3)
near('CBIC',U[2],r'\d\d\.\d\d\.2026',4); near('CCI',U[3],r'31/12/2026',2); near('GSTC',U[4],r'press_release_0\.pdf',1)
near('PPAC',U[5],r'(?i)indian basket',2); near('IFRS',U[7],r'(?i)december 2026|2026-12',3); near('ITD',U[8],r'01-Jan-2027',1); near('TRAI',U[9],r'press-release/',3); near('CERC',U[10],r'01\.01\.2027',1)
near('ICAI',U[6],r'(?i)\(\d\d-\d\d-202[67]\)|202[67]',4)
