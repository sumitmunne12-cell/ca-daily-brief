import sys,json
sys.path.insert(0,'.')
import generate_brief as g
from datetime import datetime,timedelta
now=datetime.now(g.IST)
orig=g.drop_stale_and_covered; log=[]
def spy(items,issues,n):
    r=orig(items,issues,n); ids={id(x) for x in r[0]}
    if not log:
        cut=n.timestamp()
        for it in items:
            if id(it) in ids: continue
            age=(cut-float(it.get('sort_ts') or 0))/86400
            lim=it.get('max_age_days') or (10 if it.get('is_official') else 4)
            if not it.get('sort_ts') or age<=lim: log.append((it['publisher'],it['title'][:120]))
    return r
g.drop_stale_and_covered=spy
issues=g.load_recent_issues('9999'); print('ISSUES',[i['date_key'] for i in issues])
secs,reg,h=g.fetch_rss_feeds(now+timedelta(hours=18),issues)
print('HEADLINES',len(g.recent_headlines_from(g.issues_within(issues,now.date(),7))),'KEPT',sum(len(s['items']) for s in secs),'COVERED',len(log))
for p,t in log: print('OUT',p,'|',t)
for s in secs:
    if s.get('pillar') in ('official','direct_tax','indirect_tax','corporate_law','accounting'):
        for it in s['items'][:7]: print('IN',s['name'][:28],'|',it['published'],'|',it['title'][:110])
