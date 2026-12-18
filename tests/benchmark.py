"""Exact detection benchmark of the same 118 synthetic texts. No private corpus needed."""
from pathlib import Path
import sys,json,hashlib
from collections import Counter
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent))
from persiandeid.studio.studio_review import Workspace
from persiandeid.core.fields import FIELDS
from persiandeid.core.ner_lab import parse_example
labels={'PERSON':'person','ORGANIZATION':'org','LOCATION':'address'}
def measure(folder=here/'synthetic'):
    output={}
    for p in sorted(folder.glob('*.json')):
        scores=Counter();types={k:Counter() for k in labels.values()}
        samples=json.loads(p.read_text(encoding='utf8'))
        for rec in samples:
            t,gold=parse_example(rec if isinstance(rec,str) else rec['marked'])
            w=Workspace()
            reply=w.start(t.encode(),'.txt','no-ai',{'fields':list(FIELDS)})
            truth={(a,b,labels[k]) for a,b,k in gold}
            candidates={(h.a,h.b,h.field) for h in w.session.pool if h.field in labels.values()}
            for group in (truth|candidates):
                tp='tp' if group in truth and group in candidates else 'fn' if group in truth else 'fp'
                scores[tp]+=1;types[group[2]][tp]+=1
            covered=bytearray(len(t))
            for a,b,k in candidates:covered[a:b]=b'\1'*(b-a)
            for a,b,k in truth:
                chars=sum(covered[a:b]);key='full' if chars==b-a else 'partial' if chars else 'missed'
                scores[key]+=1
            scores['reviews']+=sum(x['action']=='REVIEW' and x['kind'] in labels.values() for x in reply['items'])
        tp,fp,fn=scores['tp'],scores['fp'],scores['fn']
        def pct(x,y):return round(100*x/y,2) if y else None
        output[p.stem]=dict(examples=len(samples),dataset_sha256=hashlib.sha256(p.read_bytes()).hexdigest(),
           counts={k:scores[k] for k in ('tp','fp','fn','full','partial','missed','reviews')},types=types,
           precision_pct=pct(tp,tp+fp),recall_pct=pct(tp,tp+fn),f1_pct=pct(2*tp,2*tp+fp+fn))
    return output
if __name__=='__main__':print(json.dumps(measure(),ensure_ascii=False,indent=2,sort_keys=True))
