"""Train additive rank-one LM head updates on the frozen decoder's normalized states."""
import sys,hashlib,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import world as W
import numpy as np
SEEDS=(11,23,47)
METHODS=('local','global','matched','sham')
def matrices(folder,split,callback=None):
    data={}
    for f in sorted(Path(folder).glob(split+'_*.npz')):
        with np.load(f,allow_pickle=False) as buf:
            rec=json.loads(buf['records'].item())
            idx=0
            X=buf['x'];Z=buf['logits']
            for r in rec:
                key=r['key'];assert key not in data
                v=None
                if r['b'] is not None:
                    v=X[idx]
                    assert np.isclose(np.linalg.norm(v),1,atol=1e-5)
                    if callback:callback(r,v,Z[idx])
                    idx+=1
                data[key]=r,v
            assert idx==len(X)==len(Z)
    rows=[r for r in W.read('data/cases.json') if r['split']==split]
    assert set(data)=={x['key'] for x in rows}
    return [(x,*data[x['key']]) for x in rows]
def train(X,B,T,seed,method):
    import torch
    import torch.nn.functional as F
    torch.set_num_threads(1)
    torch.manual_seed(seed)
    g=torch.Generator().manual_seed(seed)
    pg=torch.Generator().manual_seed(seed+107)
    X,B,Y=map(lambda v:torch.tensor(v,dtype=torch.float32),(X,B,T))
    if method=='sham':
        sg=torch.Generator().manual_seed(seed+50)
        Y=torch.stack([y[torch.randperm(4,generator=sg)] for y in Y])
    w=torch.nn.Parameter(torch.zeros(4096))
    optimizer=torch.optim.AdamW([w],lr=0.1,weight_decay=0.01)
    log=[]
    for ep in range(24):
        losses=[]
        for ix in torch.randperm(len(Y),generator=g).split(8):
            z=B[ix]+X[ix]@w
            y=Y[ix].bool()
            pos=z[y].view(-1,2)
            neg=z[~y].view(-1,2)
            if method=='global':
                # Pair each positive with two globally drawn negatives from the same minibatch.
                shuffle=torch.stack([neg.flatten()[torch.randperm(neg.numel(),generator=pg)] for k in range(2)],dim=1)
                diff=pos.flatten()[:,None]-shuffle
            else:
                diff=pos[:,:,None]-neg[:,None,:]
            loc=F.softplus(-(2*Y[ix]-1)*z).mean()
            rank=F.softplus(-diff).mean()
            loss=loc if method=='local' else (loc+rank)/2
            optimizer.zero_grad()
            loss.backward();optimizer.step()
            losses.append(float(loss.detach()))
        log.append(sum(losses)/len(losses))
    return w.detach().numpy(),log
def main(folder):
    W.lock()
    rows=matrices(folder,'train')
    X=np.stack([v for x,r,v in rows])
    B=np.array([r['b'] for x,r,v in rows])
    T=np.array([x['target'] for x,r,v in rows])
    assert X.shape==(256,4096) and np.all(T.reshape(-1,4).sum(1)==2)
    assert all(len({x['account'] for x,r,v in rows[i:i+4]})==1 for i in range(0,256,4))
    W.dump('results/train-prefix.json',[r for _,r,_ in rows])
    record=[]
    for method in METHODS:
        for seed in SEEDS:
            w,curve=train(X.reshape(64,4,-1),B.reshape(64,4),T.reshape(64,4),seed,method)
            assert np.isfinite(w).all() and np.linalg.norm(w)>0
            dest=W.ROOT/'adapters'/f'{method}-{seed}.npy'
            np.save(dest,w,allow_pickle=False)
            record.append(dict(method=method,seed=seed,loss=curve,sha256=W.sha(dest),norm=float(np.linalg.norm(w))))
    W.dump('results/training.json',record)
    (Path(folder)/'training.sha').write_text(W.sha(W.ROOT/'results/training.json'))
    print('12 training runs, 4096 real updated parameters per run, 192 updates each')
if __name__=='__main__':main(sys.argv[1])
