"""Export or verify a CPU-only reconstruction using frozen final-state features."""
from pathlib import Path
import sys,json,shutil,tempfile,hashlib
sys.path.insert(0,str(Path(__file__).resolve().parent))
import world as W
import fit as F
import evaluate as E
import numpy as np

def export(cache):
    W.lock()
    X={}
    for s in ['train','cal','test']:
        for case,r,v in F.matrices(cache,s):
            if v is not None:X[case['key']]=v
    np.savez_compressed(W.ROOT/'data/features.npz',**X)
    print('Saved',len(X),'hidden vectors')

def run():
    W.lock()
    root=W.ROOT
    train=W.read('results/train-prefix.json')
    hold=W.read('results/traces.json')
    traces={x['key']:x for x in train+hold}
    feats=np.load(root/'data/features.npz',allow_pickle=False)
    assert set(feats.files)=={k for k,x in traces.items() if x['b'] is not None}
    with tempfile.TemporaryDirectory() as tmp:
        a=Path(tmp)
        for d in ['results','adapters','data','cache']:(a/d).mkdir()
        for r in (root/'LOCK.sha256').read_text().splitlines()+['x  LOCK.sha256']:
            fn=r.split('  ',1)[1]
            shutil.copyfile(root/fn,a/fn)
        # Fit from training records alone. Original full vocabulary logits are unnecessary here.
        v=np.stack([feats[x['key']] for x in train])
        np.savez(a/'cache/train_00.npz',x=v,records=json.dumps(train),logits=np.empty((len(train),0)))
        W.ROOT=a
        try:
            F.main(a/'cache')
            for f in (root/'adapters').glob('*.npy'):
                p=np.load(f,allow_pickle=False);q=np.load(a/'adapters'/f.name,allow_pickle=False)
                assert np.array_equal(p,q),f.name
            rec=[]
            for x in sorted(W.read('data/cases.json'),key=lambda u:u['split']):
                if x['split']=='train':continue
                r=traces[x['key']]
                clean={k:v for k,v in r.items() if k not in x and k!='scores'}
                clean['key']=x['key']
                rec.append((x,clean,feats[x['key']] if r['b'] is not None else None))
            computed=E.scored(rec)
            assert computed==hold
            E.analyze(computed)
            names=['summary','fits','contrasts','thresholds','by_case']
            for n in names:
                f=Path('results')/(n+'.csv')
                assert W.sha(a/f)==W.sha(root/f),n
            print('Exact match: all 12 vectors, every case score, 5 CSV files including bootstrap results')
        finally:W.ROOT=root
if __name__=='__main__':
    if len(sys.argv)==3 and sys.argv[1]=='export':export(sys.argv[2])
    else:
        assert len(sys.argv)==1
        run()
