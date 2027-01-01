import sys
sys.path.insert(0,'.')
import macro, generate_brief as g, collections
from datetime import date,datetime
from concurrent.futures import ThreadPoolExecutor
now=datetime.now(g.IST)
t=macro.fetch_industry_tables(now.date()); print('TABLES\n'+macro.format_industry_block(t)+'\nEND')
secs,reg,h=g.fetch_rss_feeds(now,[])
for s in secs:
    if s.get('pillar') in('industry','markets','corporate_law') : 
        print('==',s['name'],s.get('group'))
        for it in s['items']: print('  ',g.headline_weight(it['title']),len(it.get('summary') or ''),it['published'],it['title'][:105])
for L in 'AB': print('LEN',L,len(g.format_feeds_block(secs,L)))
