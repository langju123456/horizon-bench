"""Accounting identity in boundary.md, only for interpretation after scoring."""
import sys,csv,collections,statistics
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import world as W
def rows(n):
    with (W.ROOT/'results'/(n+'.csv')).open() as f:return list(csv.DictReader(f))
def report():
    W.lock()
    trace=W.read('results/traces.json')
    table=rows('by_case')
    by={(x['key'],x['method'],x['endpoint']):x for x in table}
    result=[]
    for d in W.DOMAINS:
        test=[x for x in trace if x['split']=='test' and x['domain']==d]
        def ok(x,j):return x[str(j)]['ok']
        ceil=sum(max(ok(x,0),ok(x,1)) for x in test)
        state=collections.Counter((ok(x,0),ok(x,1)) for x in test)
        rule=sum(ok(x,x['target']) for x in test)
        exceptions=[x['key'] for x in test if ok(x,x['target'])<max(ok(x,0),ok(x,1))]
        assert ceil-rule==len(exceptions)
        entry=dict(domain=d,n=len(test),ceiling=ceil,semantic=rule,exceptions=exceptions,
                   both_fail=state[0,0],both_work=state[1,1],write_only=state[0,1],other_only=state[1,0],
                   reached=sum(bool(x['scores']) for x in test),methods={})
        def log(x,m):
            a=by[x['key'],m,'calibrated']
            p=float(a['starts'])
            y0=ok(x,0);y1=ok(x,1)
            regret=max(y0,y1)-float(a['success'])
            assert abs(regret-((1-p)*max(0,y1-y0)+p*max(0,y0-y1)))<1e-7
            return regret
        for m in ['base','matched','scope','literal','table','nearest','local','global']:
            regret=sum(log(x,m) for x in test)
            entry['methods'][m]=dict(regret=regret,correct=ceil-regret)
        result.append(entry)
    return result
if __name__=='__main__':
    if len(sys.argv)==2 and sys.argv[1]=='save':W.dump('results/ceiling.json',report())
    else:assert W.read('results/ceiling.json')==report()
    for e in report():print(e['domain'],e['ceiling'],e['semantic'],len(e['exceptions']),e['methods']['matched'])
