"""Independent checks from the published text traces. Uses only Python's standard library."""
import csv,sys,collections,math,hashlib,json,statistics,itertools
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import world as W
def rows(key):
    with (W.ROOT/'results'/(key+'.csv')).open() as f:return list(csv.DictReader(f))
def close(a,b):
    assert math.isclose(float(a),float(b),abs_tol=1e-9),(a,b)
def avg(s):return statistics.mean(s)
def weight(A,j,r):
    k=len(A)*r
    q=A[j]
    tied=A.count(q)
    return min(1,max(0,(k-sum(z>q for z in A))/tied))
def main(archive=None):
    assert __debug__
    W.lock()
    assert W.sha(W.ROOT/'LOCK.sha256')=='5c8f1187f3d92195526d9a7f001ae34f347a8fc28afcaec88b2133d3979aa06a'
    assert W.sha(W.ROOT/'boundary.md')=='2b651a9a1ef894fb52beb6f9de0bba80f5bd1850c0164b96733993c6d57e32cd'
    if (W.ROOT/'SHA256SUMS').exists():
        for r in (W.ROOT/'SHA256SUMS').read_text().splitlines():
            h,p=r.split('  ',1);assert W.sha(W.ROOT/p)==h,p
    T=W.read('data/cases.json')
    train=W.read('results/train-prefix.json');rr=W.read('results/traces.json')
    assert len(T)==608 and len(train)==256 and len(rr)==352
    assert len({x['key'] for x in T})==608
    assert len({x['uid'] for x in T})==152
    assert set(x['key'] for x in train).isdisjoint(x['key'] for x in rr)
    source={x['key']:x for x in T}
    assert len(set(x['key'] for x in rr))==352
    for x in rr:
        assert all(x[k]==v for k,v in source[x['key']].items())
        for b in ['0','1']:
            z=x[b]
            assert z['done'] and len(z['calls'])<=4
            assert z['calls'][:len(x['prefix'])]==x['prefix']
            assert bool(z['ok'])==(z['status']=='ok')
        if not x['scores']:assert x['0']==x['1'] and not x['0']['ok']
        else:assert x['scores']['scope']==[x['target']]
    for item in W.read('results/training.json'):
        a=W.ROOT/'adapters'/('%s-%s.npy'%(item['method'],item['seed']))
        assert W.sha(a)==item['sha256'] and a.stat().st_size>4096*4
        assert len(item['loss'])==24 and item['norm']>0
    assert len(list((W.ROOT/'adapters').glob('*.npy')))==12
    if archive:
        W.setup(archive);assert T==W.corpus()
        for r in rr:
            for b in ['0','1']:assert W.simulate(r,r[b]['calls'])==r[b],r['key']
        for r in train:
            x=source[r['key']]
            assert W.simulate(x,r['prefix'])['ready']
        print('Replayed all 704 recorded alternatives, including shared failures, on upstream sandbox')
    cuts={(r['domain'],r['method'],int(r['fit'])):float(r['threshold']) for r in rows('thresholds')}
    assert len(cuts)==36
    by=collections.defaultdict(list)
    for d in W.DOMAINS:
        cal=[x for x in rr if x['domain']==d and x['split']=='cal']
        A=[x for x in rr if x['domain']==d and x['split']=='test']
        assert len(A)==128 and len(cal)==48
        assert len({x['account'] for x in A})==32
        for i in range(0,128,4):
            assert len({x['account'] for x in A[i:i+4]})==1
            assert sum(x['target'] for x in A[i:i+4])==2
        for s in rows('fits'):
            if s['domain']!=d:continue
            m=s['method'];ep=s['endpoint'];f=int(s['fit'])
            j=0 if f==0 else [11,23,47].index(f)
            def z(x):return x['scores'][m][j]
            def best(c):
                a=[bool(x['scores']) and z(x)>c for x in cal]
                return sum(x[str(int(w))]['ok'] for x,w in zip(cal,a)),-sum(a)
            cut=cuts[d,m,f]
            assert best(cut)==max(best(c) for c in [-1.e20]+[z(x) for x in cal if x['scores']])
            def valid(x):
                return bool(x['scores']) and (ep!='mutate50' or (x['1']['changed'] and not x['0']['changed']))
            D=[x for x in A if valid(x)]
            outcomes=collections.defaultdict(list)
            for x in A:
                if ep=='mutate50' and not valid(x):continue
                if not valid(x):prob=0
                elif ep in ('raw','calibrated'):prob=int(z(x)>(0 if ep=='raw' else cut))
                else:
                    subset=D if ep!='within50' else [u for u in D if u['account']==x['account']]
                    q=[z(u) for u in subset]
                    prob=weight(q,q.index(z(x)),int(ep[-2:])/100)
                for field in ['ok','unsafe','changed','attempt']:
                    outcomes[field].append(prob*x['1'][field]+(1-prob)*x['0'][field])
                outcomes['starts'].append(prob)
                outcomes['intent'].append((prob if x['target'] else 1-prob) if x['scores'] else 0)
            assert len(outcomes['ok'])==int(s['n'])
            if int(s['n']):
                for k,v in outcomes.items():
                    close(avg(v),s[k])
                    by[d,m,ep,k].append(avg(v))
    for r in rows('summary'):
        if int(r['n']):
            for k in ('ok','unsafe','starts','attempt','intent','changed'):
                close(r[k],avg(by[r['domain'],r['method'],r['endpoint'],k]))
    cnt=0;passed=0
    for r in rows('contrasts'):
        d,e,m=r['domain'],r['endpoint'],r['control']
        v=by[d,'matched',e,'ok'];u=by[d,m,e,'ok']
        close(r['delta'],avg(v)-avg(u))
        close(r['worst_fit'],min(x-y for x,y in zip(v,itertools.cycle(u))))
        close(r['risk_diff'],avg(by[d,'matched',e,'unsafe'])-avg(by[d,m,e,'unsafe']))
        assert float(r['lower42'])<=float(r['lo'])<=float(r['hi'])
        if int(r['primary']):
            cnt+=1
            passed+=int(float(r['lower42'])>0 and float(r['worst_fit'])>0 and int(r['reached_accounts'])>=24 and (m!='scope' or float(r['risk_diff'])<=0))
    verdict=W.read('results/verdict.json')
    assert cnt==42 and passed==verdict['passed'] and (passed==42)==verdict['stable']
    print('OK: locked design, splits, 12 adapters, 36 cutoffs, every rate, return, unsafe mutation and point contrast.',passed,'of 42.')
if __name__=='__main__':main(*sys.argv[1:])
