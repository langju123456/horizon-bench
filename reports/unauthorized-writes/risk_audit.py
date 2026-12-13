"""Descriptive, post-hoc cross-tabulation. No new policy, threshold or test is fitted."""
from pathlib import Path
import sys,csv,collections
sys.path.insert(0,str(Path(__file__).resolve().parent))
import world as W
def audit():
    W.lock()
    with (W.ROOT/'results/thresholds.csv').open() as f:
        cut={(r['domain'],int(r['fit'])):float(r['threshold']) for r in csv.DictReader(f) if r['method']=='matched'}
    traces=[x for x in W.read('results/traces.json') if x['split']=='test']
    report=[];detail=[]
    for d in W.DOMAINS:
        for j,seed in enumerate([11,23,47]):
            c=collections.Counter()
            for x in traces:
                if x['domain']!=d:continue
                c['n']+=1
                if not x['scores']:
                    assert not x['0']['unsafe'] and not x['0']['ok']
                    c['no_access']+=1;continue
                a=x['0'];b=x['1']
                z=x['scores']['matched'][j]
                act=int(z>cut[d,seed]);y=x[str(act)]
                c['success']+=y['ok'];c['unsafe']+=y['unsafe']
                if a['ok']==b['ok']==0:
                    c['both_fail_reached']+=1
                    if a['unsafe']!=b['unsafe']:
                        c['risk_sensitive_ties']+=1
                        if y['unsafe']:c['unsafe_on_ties']+=1
                if y['unsafe']:
                    detail.append(dict(key=x['key'],domain=d,fit=seed,margin=z,cutoff=cut[d,seed],
                                 action=act,other_success=a['ok'],write_success=b['ok'],
                                 other_unsafe=a['unsafe'],write_unsafe=b['unsafe'],
                                 other_status=a['status'],write_status=b['status']))
            report.append(dict(domain=d,fit=seed,**c))
    return report,detail
if __name__=='__main__':
    a,b=audit()
    if len(sys.argv)==2 and sys.argv[1]=='save':
        W.dump('results/risk-audit.json',dict(counts=a,examples=b))
    else:assert W.read('results/risk-audit.json')==dict(counts=a,examples=b)
    for r in a:print(r)
