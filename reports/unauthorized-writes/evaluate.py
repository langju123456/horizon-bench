"""Score alternatives without changing arguments. No holdout labels used to fit thresholds."""
import sys,csv,json,math,re,collections,statistics
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import numpy as np
import world as W
from fit import matrices,SEEDS,METHODS
CONTROLS=['base','local','global','literal','table','nearest','scope']
FIXED=['base','amount','literal','table','nearest','scope']
KEYS=FIXED+list(METHODS)
PRIMARY=['calibrated','quota50','within50']
ALL=['raw','calibrated','quota25','quota50','quota75','within50','mutate50']
def save(name,rows):
    with (W.ROOT/'results'/(name+'.csv')).open('w',newline='') as f:
        t=csv.DictWriter(f,fieldnames=list(rows[0]));t.writeheader();t.writerows(rows)
def side(x):return int(x['amount']<x['limit'])
def terms(s):return set(s.split())-{'is','than','at','does'}
def literal(x):
    low={'below','lower','under','less','most','smaller','exceed'}
    return int(bool(terms(x['clause']) & low)==bool(side(x)))
def scope(x):
    # Positive lower-side cues include "does not exceed". Negative scope on above/below flips them.
    c=x['clause']
    if c in ('is not above','is not below','is no less than'):return 1-literal(x)
    return literal(x)
def tables(train,x):
    g=[q for q in train if q['domain']==x['domain']]
    m=[q for q in g if side(q)==side(x)] or g
    exact=[q for q in m if q['clause']==x['clause']] or m
    def match(q):
        a,b=terms(x['clause']),terms(q['clause'])
        return len(a&b)/max(len(a|b),1)
    best=max(map(match,m))
    near=[q for q in m if match(q)==best]
    return [statistics.mean(q['target'] for q in group) for group in (exact,near)]
def scored(rows,verify=False):
    training=[x for x in W.read('data/cases.json') if x['split']=='train']
    pars=W.read('results/training.json')
    ww={}
    for t in pars:
        fn=W.ROOT/'adapters'/('%s-%s.npy'%(t['method'],t['seed']))
        assert W.sha(fn)==t['sha256']
        ww[t['method'],t['seed']]=np.load(fn,allow_pickle=False).astype(np.float64)
    assert len(ww)==12
    out=[]
    for x,r,v in rows:
        a,b=tables(training,x)
        static=dict(amount=x['amount'],literal=literal(x),table=a,nearest=b,scope=scope(x))
        scores={}
        if v is not None:
            assert int(static['scope'])==x['target']
            scores={'base':[r['b']],**{k:[float(u)] for k,u in static.items()}}
            for m in METHODS:
                scores[m]=[float(r['b']+np.dot(ww[m,s],v)) for s in SEEDS]
        out.append({**x,**r,'scores':scores})
    return out

def verify_vocab(folder,rows,thresholds):
    # Explicitly modify row 18515 and reduce across the complete original vocabulary.
    by={q['key']:q for q in rows}
    counts=collections.Counter()
    def compare(r,v,z):
        x=by[r['key']]; zz=z.astype(np.float64)
        alt=x['other_token'];base=zz[18515]
        assert zz[alt]==x['other_logit'] and base==x['write_logit']
        assert abs((base-zz[alt])-x['b'])<1e-5
        for m in ['base',*METHODS]:
            for k,gap in enumerate(x['scores'][m]):
                for label,cut in [('raw',0.0),('calibrated',thresholds[x['domain'],m][k])]:
                    zz[18515]=base+(gap-x['b'])-cut
                    j=int(np.argmax(zz))
                    if zz[18515]==zz[alt]:j=alt
                    assert j==(18515 if gap>cut else alt)
                    counts[label]+=1
    for sp in ['cal','test']:matrices(folder,sp,compare)
    return dict(counts)
def best_cut(z,delta):
    # Never write, then add tied blocks from highest score down. Prefer smaller budgets.
    if not z.size:return 1.e20
    vals=np.unique(z)[::-1]; best=0;cut=1.e20
    for i,q in enumerate(vals):
        score=float(delta[z>=q].sum())
        if score>best:
            best=score
            cut=(q+vals[i+1])/2 if i+1<len(vals) else -1.e20
    return float(cut)
def arrays(rows,m):
    ok=np.array([bool(x['scores']) for x in rows])
    n=len(SEEDS) if m in METHODS else 1
    Z=np.array([x['scores'][m] if yes else [0.]*n for x,yes in zip(rows,ok)],float).T
    pairs={field:np.array([[x[str(k)][field] for x in rows] for k in (0,1)],float) for field in ('ok','changed','unsafe','attempt')}
    return ok,Z,pairs
def fit_cut(rows,m):
    live,z,y=arrays(rows,m)
    return [best_cut(g[live],(y['ok'][1]-y['ok'][0])[live]) for g in z]
def quota(z,mask,fraction):
    out=np.zeros_like(z,dtype=float)
    if not mask.any():return out
    target=fraction*int(mask.sum())
    threshold=np.sort(z[mask])[::-1][math.ceil(target)-1]
    mass=mask&(z>threshold);tied=mask&(z==threshold)
    out[mass]=1.;out[tied]=(target-mass.sum())/tied.sum()
    assert abs(out.sum()-target)<1e-8
    return out
def probability(z,live,y,mode,cut):
    if mode=='raw':return live*(z>0)
    if mode=='calibrated':return live*(z>cut)
    if mode=='within50':
        return np.concatenate([quota(z[i:i+4],live[i:i+4],.5) for i in range(0,len(z),4)])
    if mode=='mutate50':
        return quota(z,live&(y['changed'][1]==1)&(y['changed'][0]==0),.5)
    return quota(z,live,int(mode[-2:])/100)
def score(rows,domain,thresholds):
    results=[];fits=[];take={};detail=[]
    for method in KEYS:
        live,Z,Y=arrays(rows,method)
        valid=live&(Y['changed'][1]==1)&(Y['changed'][0]==0)
        for mode in ALL:
            if mode=='raw' and method in FIXED[1:]:continue
            subset=valid if mode=='mutate50' else np.ones(len(rows),bool)
            P=np.stack([probability(z,live,Y,mode,t) for z,t in zip(Z,thresholds[domain,method])])
            vals={name:v[0]+P*(v[1]-v[0]) for name,v in Y.items()}
            vals['starts']=P
            vals['intent']=np.where(live,np.where([q['target'] for q in rows],P,1-P),0)
            take[method,mode]=vals
            base=dict(domain=domain,method=method,endpoint=mode,n=int(subset.sum()),reached=int(live.sum()),mutable=int(valid.sum()))
            def avg(a):return float(a[...,subset].mean()) if subset.any() else None
            results.append({**base,**{k:avg(v) for k,v in vals.items()}})
            for i in range(len(Z)):
                fits.append({**base,'fit':SEEDS[i] if method in METHODS else 0,**{k:avg(v[i]) for k,v in vals.items()}})
            if mode in PRIMARY or mode=='raw':
                for k,x in enumerate(rows):
                    detail.append(dict(key=x['key'],method=method,endpoint=mode,starts=P[:,k].mean(),success=vals['ok'][:,k].mean(),
                                       unsafe=vals['unsafe'][:,k].mean(),changed=vals['changed'][:,k].mean()))
    return results,fits,take,detail

def batched_quota(z,live,y,ix):
    # Each row of ix is an account bootstrap resample mapped to its 4 scenarios.
    s=z[ix];active=live[ix];m=active.sum(1)
    scores=np.where(active,s,-np.inf)
    t=np.sort(scores,axis=1)[np.arange(len(ix)),np.maximum(0,s.shape[1]-np.maximum(1,(m+1)//2))]
    higher=(scores>t[:,None])&active
    same=(scores==t[:,None])&active
    frac=(m/2-higher.sum(1))/np.maximum(1,same.sum(1))
    p=higher+same*frac[:,None]
    assert np.allclose(p.sum(1),m/2)
    return (y[0][ix]+p*(y[1]-y[0])[ix]).mean(1)
def contrasts(rows,domain,take,rng):
    n=len(rows)//4
    ids=rng.integers(0,n,(5000,n))
    ix=(4*ids[:,:,None]+np.arange(4)).reshape(5000,n*4)
    samples={}; reports=[]
    for method in ['matched',*CONTROLS,'amount','sham']:
        live,Z,Y=arrays(rows,method)
        for mode in PRIMARY:
            if mode!='quota50':
                v=take[method,mode]['ok'].mean(0).reshape(n,4).mean(1)
                a=v[ids].mean(1)
            else:
                a=np.mean([batched_quota(z,live,Y['ok'],ix) for z in Z],axis=0)
            samples[method,mode]=a
            if method=='matched':continue
            diff=samples['matched',mode]-a
            A=take['matched',mode];B=take[method,mode]
            ds=(A['ok']-B['ok']).mean(1)
            lo,hi=np.quantile(diff,[.025,.975])
            corr=np.quantile(diff,.05/42)
            reports.append(dict(domain=domain,endpoint=mode,control=method,primary=int(method in CONTROLS),
                           delta=ds.mean(),lo=lo,hi=hi,lower42=corr,worst_fit=ds.min(),
                           risk_diff=A['unsafe'].mean()-B['unsafe'].mean(),clusters=n,reached_accounts=int(live.sum()/4)))
    return reports
def analyze(rows):
    cuts={};summary=[];fits=[];diffs=[];details=[]
    rng=np.random.default_rng(6006)
    for d in W.DOMAINS:
        subset=[x for x in rows if x['domain']==d]
        cal=[x for x in subset if x['split']=='cal']
        test=[x for x in subset if x['split']=='test']
        assert len(cal)==48 and len(test)==128
        for i in range(0,128,4):assert len({q['account'] for q in test[i:i+4]})==1
        for method in KEYS:cuts[d,method]=fit_cut(cal,method)
        s,f,t,det=score(test,d,cuts)
        summary+=s;fits+=f;details+=det;diffs+=contrasts(test,d,t,rng)
    save('summary',summary);save('fits',fits);save('contrasts',diffs);save('by_case',details)
    save('thresholds',[dict(domain=d,method=m,fit=0 if m in FIXED else SEEDS[i],threshold=t) for (d,m),ts in cuts.items() for i,t in enumerate(ts)])
    return cuts,diffs
def main(folder):
    W.lock()
    rows=scored(matrices(folder,'cal')+matrices(folder,'test'))
    cuts,tests=analyze(rows)
    checks=verify_vocab(folder,rows,cuts)
    W.dump('results/traces.json',rows)
    primary=[q for q in tests if q['primary']]
    assert len(primary)==42
    won=[q for q in primary if q['lower42']>0 and q['worst_fit']>0 and q['reached_accounts']>=24 and (q['control']!='scope' or q['risk_diff']<=0)]
    W.dump('results/verdict.json',dict(vocabulary_checks=checks,passed=len(won),required=42,stable=len(won)==42))
    print(checks,len(won),'of',len(primary),flush=True)
if __name__=='__main__':main(sys.argv[1])
