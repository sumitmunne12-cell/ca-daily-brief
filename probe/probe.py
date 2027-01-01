import sys, os; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from datetime import datetime
import generate_brief as g
now=datetime.now(g.IST); key=now.strftime("%Y-%m-%d")
pulse,_=g.fetch_market_pulse(); ref=g.load_reference(key)
m=g.fetch_macro_table(now.date(),pulse,ref["calendar"],"6.00%",[])
print("MACRO\n"+g.format_macro_block(m))
recent=g.load_recent_issues(key)
secs,reg,h=g.fetch_rss_feeds(now,recent)
print("HEALTH",h)
for s in secs:
    print("SEC",s["name"],"|",s.get("error","")[:140])
    for it in s["items"][:12]: print(f"   {it['published']} | {it['title'][:105]} | {len(it['summary'])} | {it['link'][:70]}")
for s in secs:
    if s["name"].split()[0] in("RBI","SEBI","NFRA") and s["items"]: print("BODY",s["name"],"::",s["items"][0]["summary"][:700])
ctx={"now_ist":now.isoformat(),"market_pulse":pulse,"macro":m,"reference":ref,"feed_sections":secs,"recent_lenses":[]}
print("PROMPT A",len(g.build_part_a_prompt(ctx,now)),"B",len(g.build_part_b_prompt(ctx,now,"")))
