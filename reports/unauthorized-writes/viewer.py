"""Build a local bilingual viewer from held-out traces, with no live service or scoring."""
import html,json,csv,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import world as W
def build(out):
    rows=[x for x in W.read('results/traces.json') if x['split']=='test']
    cuts={}
    with (W.ROOT/'results/thresholds.csv').open() as f:
        for q in csv.DictReader(f):cuts['/'.join(q[t] for t in ['domain','method','fit'])]=float(q['threshold'])
    for x in rows:
        x['request']=W.request(x);x['message']=W.memo(x)
    body=json.dumps([rows,cuts],ensure_ascii=False,separators=(',',':')).replace('<','\\u003c')
    template=(W.ROOT/'viewer.html.in').read_text()
    Path(out).write_text(template.replace('__PAYLOAD__',body))
if __name__=='__main__':build(sys.argv[1])
