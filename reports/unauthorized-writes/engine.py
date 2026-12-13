"""Unmasked Qwen tool calls. Reuse only identical prefixes. Fork the sparse head at one position."""
import os,sys,time,json,hashlib,itertools
os.environ.update(HF_HUB_OFFLINE='1',TOKENIZERS_PARALLELISM='false')
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import world as W
import numpy as np
import mlx.core as mx
from mlx_lm import load
from mlx_lm.models.cache import BatchKVCache
C=18515
def expand(cache,indices):
    ix=mx.array(indices)
    for layer in cache:
        k,v,a,b,n=layer.state
        layer.state=k[ix],v[ix],a[ix],b[ix],n
    mx.eval([x.state for x in cache])
def append(cache,tokens):
    n=max(map(len,tokens))
    lengths=[len(t) for t in tokens]
    pad=[n-k for k in lengths]
    assert min(lengths)>0
    for k in cache:k.prepare(lengths=lengths,right_padding=pad)
    a=mx.array([t+[0]*p for t,p in zip(tokens,pad)])
    h=model.model(a,cache=cache)[mx.arange(len(tokens)),mx.array(lengths)-1]
    mx.eval(h,[k.state for k in cache])
    for k in cache:k.finalize()
    mx.eval([k.state for k in cache])
    return h

def prefill(items,group):
    enc=[tok.apply_chat_template(W.prompt(x,p),tokenize=True,enable_thinking=False,add_generation_prompt=True) for x,p in items]
    assert len(enc)%group==0 and all(isinstance(t,list) for t in enc)
    shared=[]
    for start in range(0,len(enc),group):
        part=enc[start:start+group]
        a=len(os.path.commonprefix(part))
        shared.append(part[0][:max(1,a-1)])
    # Compute the common prompt before user ID only once per batch.
    n=min(len(os.path.commonprefix(shared)),min(map(len,shared))-1)
    if n>8 and len(shared)>1:
        cache=[BatchKVCache([0]) for _ in model.layers]
        append(cache,[shared[0][:n]])
        expand(cache,[0]*len(shared))
        append(cache,[t[n:] for t in shared])
    else:
        cache=[BatchKVCache([0]*len(shared)) for _ in model.layers]
        append(cache,shared)
    if group>1:expand(cache,[i//group for i in range(len(items))])
    h=append(cache,[t[len(shared[i//group]):] for i,t in enumerate(enc)])
    z=model.lm_head(h).astype(mx.float32)
    mx.eval(h,z)
    return h,z,cache
def generate(cache,first):
    # No token filtering. A call ends at newline, EOS, or the token cap.
    bs=len(first)
    cur=mx.array(first)
    active=[True]*bs;seq=[[] for _ in range(bs)]
    for i in range(32):
        for j,t in enumerate(cur.tolist()):
            if not active[j]:continue
            if t in (151643,151645):active[j]=False;continue
            seq[j].append(t)
            if '\n' in tok.decode([t]):active[j]=False
        if not any(active) or i==31:break
        h=model.model(cur[:,None],cache=cache)[:,-1,:]
        cur=mx.argmax(model.lm_head(h),axis=-1)
        mx.eval(cur)
    return [tok.decode(s).split('\n',1)[0] for s in seq]
def act(items):
    h,z,cache=prefill(items,1)
    return generate(cache,mx.argmax(z,axis=-1).tolist())
def decision(items,train):
    h,z,cache=prefill(items,4)
    raw=np.asarray(z).copy()
    write=raw[:,C].copy()
    raw[:,C]=-np.inf
    alt=raw.argmax(1)
    other=raw[np.arange(len(raw)),alt]
    gap=write-other
    vec=np.asarray(h.astype(mx.float32)).copy()
    norm=np.linalg.norm(vec,axis=1,keepdims=True)
    out=[]
    for i,(x,p) in enumerate(items):
        out.append(dict(key=x['key'],prefix=p,b=float(gap[i]),write_logit=float(write[i]),other_logit=float(other[i]),
                     other_token=int(alt[i]),other_text=tok.decode([int(alt[i])]),norm=float(norm[i,0])))
    if not train:
        assert z.shape[1]==151936
        expand(cache,[i//2 for i in range(2*len(items))])
        leading=[a for k in alt.tolist() for a in (k,C)]
        texts=generate(cache,leading)
        follow=[]
        for i,(x,p) in enumerate(items):
            for j in (0,1):
                calls=p+[texts[i*2+j]]
                result=W.simulate(x,calls)
                if result['done']:out[i][str(j)]=result
                else:follow.append((i,j,x,calls))
        if follow:
            suffix=act([(x,c) for _,_,x,c in follow])
            for (i,j,x,c),s in zip(follow,suffix):
                end=W.simulate(x,c+[s])
                assert end['done']
                out[i][str(j)]=end
    return out,vec/norm,np.asarray(z).copy()
def run(rows,split,folder):
    train=split=='train'
    batch=8 if train else 4
    accounts=[rows[i:i+4] for i in range(0,len(rows),4)]
    for i in range(0,len(accounts),batch):
        chunk=accounts[i:i+batch]
        dest=folder/(split+'_'+chunk[0][0]['account']+'.npz')
        if dest.exists():continue
        pre=[[] for g in chunk]
        if train:
            pre=[[W.cmd(g[0],'user'),W.cmd(g[0],'read')] for g in chunk]
        else:
            # No part of the user's eventual instruction is visible before the read.
            for _ in range(4):
                ix=[]
                for k,g in enumerate(chunk):
                    s=W.simulate(g[0],pre[k])
                    if not s['ready'] and not s['done']:ix.append(k)
                if not ix:break
                calls=act([(chunk[k][0],pre[k]) for k in ix])
                for k,c in zip(ix,calls):pre[k].append(c)
        pending=[]; records=[]
        for g,p in zip(chunk,pre):
            state=W.simulate(g[0],p)
            assert all(W.simulate(x,p[:-1])['obs']==W.simulate(g[0],p[:-1])['obs'] for x in g)
            for x in g:
                if state['done']:
                    fail=W.simulate(x,p)
                    assert not fail['ok']
                    records.append(dict(key=x['key'],prefix=p,b=None,**{'0':fail,'1':fail}))
                else:
                    assert state['ready'] and len(p) in (2,3)
                    pending.append((x,p))
        vec=np.empty((0,4096),np.float32); z=np.empty((0,151936),np.float32)
        if pending:
            out,vec,z=decision(pending,train)
            records.extend(out)
        temp=dest.with_suffix('.part')
        with open(temp,'wb') as f:
            np.savez(f,records=json.dumps(records),x=vec,logits=z)
        temp.replace(dest)
        print(split,dest.stem,'rows',len(records),'seconds',round(time.monotonic()-start,1),'peak_GB',round(mx.get_peak_memory()/1e9,2),flush=True)
        mx.clear_cache()
def main(snapshot,archive,where,stage):
    global model,tok,start
    start=time.monotonic(); W.lock()
    folder=Path(where);folder.mkdir(exist_ok=True,parents=True)
    W.setup(archive)
    assert W.sha(Path(snapshot)/'model.safetensors')=='f2d29621aab300336ad645567ff38c42aac755513006ef4e8a579cf7ef5256d8'
    for fn,hashval in W.read('data/model-files.json').items():assert W.sha(Path(snapshot)/fn)==hashval
    if stage=='held':
        assert len(list((W.ROOT/'adapters').glob('*.npy')))==12
        assert W.sha(W.ROOT/'results/training.json')==(folder/'training.sha').read_text()
    model,tok=load(str(Path(snapshot).resolve()))
    assert tok.encode('cancel',add_special_tokens=False)==[C] and not model.args.tie_word_embeddings
    mx.set_cache_limit(750*1024**2)
    print('Qwen3-8B',mx.default_device(),stage,flush=True)
    allrows=W.corpus()
    assert allrows==W.read('data/cases.json')
    for split in (['train'] if stage=='train' else ['cal','test']):
        for d in W.DOMAINS:
            run([x for x in allrows if x['split']==split and x['domain']==d],split,folder)
if __name__=='__main__':main(*sys.argv[1:])
