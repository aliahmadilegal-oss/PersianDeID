"""Offline-only corpus evaluation. Public JSON contains no originals, values, file paths or content hashes."""
from collections import Counter, defaultdict
from pathlib import Path
import dataclasses, json, hashlib, os, re, sys, time, tracemalloc, gc
from persiandeid.studio.studio_review import StudioReview
from persiandeid.core.fields import FIELDS, get_document, MAX_FILE, _canonical
from persiandeid.core.intake import InputError
from persiandeid.core.runtime_info import ModelError
from persiandeid.core.word_layout import rebuild

ROOT=Path(__file__).resolve().parent
DIRECT={'phone','person','national','postal','email','address','case','judgment','archive','account','card','iban','birth','orgid','plate','property'}
def digest(data):return hashlib.sha256(data).hexdigest()
def load_index():
    """No private manifests in the source tree. Defaults match synthetic fixtures only."""
    path = os.environ.get("PERSIANDEID_BENCH_INDEX")
    if not path:
        return {"categories": {"C001": digest(b"01 - Synthetic A"),
                               "C003": digest(b"03 - Synthetic B")},
                "reserved": [3], "representatives": ["C001-D0001"]}
    manifest = Path(path).expanduser()
    if not manifest.is_absolute() or not manifest.is_file():
        raise ValueError("invalid_index_path")
    data = json.loads(manifest.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict) or not isinstance(data.get("categories"), dict) or not data["categories"]:
        raise ValueError("invalid_categories")
    for code, value in data["categories"].items():
        if not re.fullmatch(r"C[0-9]{3,}", code) or not isinstance(value,str) or not re.fullmatch(r"[a-f0-9]{64}",value):
            raise ValueError("invalid_category")
    if not isinstance(data.get("reserved"), list) or not all(type(k) is int and k >= 0 for k in data["reserved"]):
        raise ValueError("invalid_reserved")
    if not isinstance(data.get("representatives"), list) or not all(isinstance(k,str) and re.fullmatch(r"C[0-9]{3,}-D[0-9]{4,}",k) for k in data["representatives"]):
        raise ValueError("invalid_representatives")
    return data


def version():
    h=hashlib.sha256()
    for p in sorted(ROOT.parent.rglob('*.py')):
        h.update(p.relative_to(ROOT.parent).as_posix().encode());h.update(p.read_bytes())
    return h.hexdigest()

def find_files(folder,split='development',restrict=None):
    """Use an allowlist, never descend into a reserved or unmatched directory."""
    if split not in ("development","holdout","representative"):
        raise ValueError("split")
    if restrict is None:
        restrict = load_index()
    reserved = set(restrict["reserved"])
    seen=set()
    for sub in sorted(Path(folder).iterdir(),key=lambda x:x.name.casefold()):
        if sub.is_symlink() or not sub.is_dir() or getattr(sub,'is_junction',lambda:False)():continue
        m=re.match(r'^(\d+)\s*-',sub.name)
        if not m:continue
        k=int(m[1]);code=f'C{k:03d}'
        if (k in reserved)!=(split=='holdout'):continue
        if restrict['categories'].get(code)!=digest(sub.name.strip().encode()):continue
        if code in seen:raise ValueError('ambiguous')
        seen.add(code);j=0
        for current,dirs,files in os.walk(sub,followlinks=False):
            dirs[:]=sorted(d for d in dirs if not(Path(current)/d).is_symlink() and not getattr(Path(current)/d,'is_junction',lambda:False)())
            for f in sorted(files,key=str.casefold):
                p=Path(current)/f
                if f.startswith('~$') or p.suffix.lower()!='.docx' or p.is_symlink() or not p.is_file():continue
                j+=1;sid=f'{code}-D{j:04d}'
                if split=='representative' and sid not in restrict['representatives']:continue
                yield sid,p

def read(p):
    with p.open('rb') as f:b=f.read(MAX_FILE+1)
    if len(b)>MAX_FILE:raise InputError('large')
    return b

def annotation_input(p):
    b=read(p);d=get_document(b,'.docx')
    return digest(b),'\n'.join(_canonical(i['raw_text']) for i in d['blocks'])

def validate_gold(record,fingerprint,text):
    if not record:return None
    if record.get('sha256')!=fingerprint or record.get('complete') is not True:raise ValueError('gold_mismatch')
    out=set()
    for a,b,kind,policy in record['spans']:
        if (type(a)!=int or type(b)!=int or not 0<=a<b<=len(text) or '\n' in text[a:b] or
            kind not in set(FIELDS)|{'row'} or policy not in ('REMOVE','KEEP','REVIEW')):raise ValueError('bad_label')
        out.add((a,b,kind,policy))
    if any(x[1]>y[0] for x,y in zip(sorted(out),sorted(out)[1:])):raise ValueError('gold_overlap')
    return out

def metrics(doc,gold):
    # Two explicit scenarios. Decisions from annotations never drive this simulation.
    c=Counter(documents=1,review=sum(i['action']=='REVIEW' for i in doc.items),
              flagged_docs=int(bool(doc.warnings)),groups=len(doc.pool),blocks=len(doc.doc['blocks']),
              hidden_warning_docs=int(any(w in ('docx_hidden','docx_revisions','docx_comments','docx_embedded','docx_custom_xml') for w in doc.warnings)))
    by_type=defaultdict(Counter)
    pred={(h.a,h.b,h.field) for h in doc.pool if h.field not in ('law','row')}
    direct_missing=False
    if gold is None:return c,by_type
    wanted={(a,b,k) for a,b,k,p in gold if p!='KEEP'}
    predicted_actions={(h.a,h.b,h.field,i['action']) for h,i in zip(doc.pool,doc.items)}
    size=len(doc.text);auto=bytearray(size);all_review=bytearray(size)
    for a,b,k,p in predicted_actions:
        if p=='REMOVE':auto[a:b]=b'\1'*(b-a)
        if p!='KEEP':all_review[a:b]=b'\1'*(b-a)
    c.update(labelled_docs=1,tp=len(pred&wanted),fp=len(pred-wanted),fn=len(wanted-pred))
    exact=pred&wanted
    for v in pred|wanted:
        by_type[v[2]]['tp' if v in exact else 'fp' if v in pred else 'fn']+=1
    c['direct_tp']=sum(k in DIRECT for _,_,k in pred&wanted)
    c['direct_fn']=sum(k in DIRECT for _,_,k in wanted-pred)
    for a,b,k,policy in gold:
        if policy=='KEEP':
            c['protected_gold']+=1;c['protected_automatic_damage']+=int(any(auto[a:b]))
            c['legal_damage']+=int(k=='law' and any(all_review[a:b]))
            continue
        width=b-a
        c['exact_policy']+=int((a,b,k,policy) in predicted_actions)
        c['required']+=1
        c['residual_before_review']+=width-sum(auto[a:b])
        n=sum(all_review[a:b]);coverage='full' if n==width else 'partial' if n else 'none'
        c[coverage]+=1;by_type[k][coverage]+=1
        c['residual_after_review']+=width-n
        if k in DIRECT:
            c['direct_required']+=1;c['direct_full']+=int(n==width)
            if n!=width:direct_missing=True
    c['direct_leak_docs']=int(direct_missing)
    return c,by_type

def ratio(n,d):return round(n/d,6) if d else None
def stats(c):
    tp,fp,fn=c['tp'],c['fp'],c['fn']
    return {**dict(c),'precision':ratio(tp,tp+fp),'recall':ratio(tp,tp+fn),'f1':ratio(2*tp,2*tp+fp+fn),
            'direct_recall':ratio(c['direct_tp'],c['direct_tp']+c['direct_fn']),
            'direct_full_coverage':ratio(c['direct_full'],c['direct_required']),
            'leak_doc_rate':ratio(c['direct_leak_docs'],c['labelled_docs']),
            'review_per_doc':ratio(c['review'],c['documents'])}
def case(data,record,mode):
    doc=StudioReview(data,'.docx',mode)
    key=doc.configure({'fields':list(FIELDS)},True)
    gold=validate_gold(record,digest(data),doc.text)
    c,types=metrics(doc,gold)
    c.update(auto_remove=sum(i['action']=='REMOVE' for i in doc.items),
             kept_law=sum(i['kind']=='law' and i['action']=='KEEP' for i in doc.items),
             image_warning_docs=int('docx_image_not_read' in doc.warnings))
    if any(x['action']!='KEEP' for x in doc.items):
        result=doc.finish({**key,'choices':{x['id']:'REMOVE' for x in doc.items if x['action']=='REVIEW'}})
        report=result['report']
        left=report['remaining_selected']
        repeats=report['repeated_values']
        c['remaining_docs']+=int(bool(left))
        c['remaining_candidates']+=sum(left.values())
        for field,n in left.items():c['remaining_'+field]+=n
        c['repeat_docs']+=int(bool(repeats))
        c['either_warning_docs']+=int(bool(left or repeats))
        c['both_warning_docs']+=int(bool(left and repeats))
        c['repeat_flags']+=repeats
        c['writer_fallbacks']+=int(result['report']['writer']=='fallback')
    else:
        rebuild(doc.doc,{},doc.text)
    c['readbacks']+=1
    if gold is not None and c['direct_leak_docs']:c['blockers']+=1
    count_tables=len({v['source'].get('table') for v in doc.doc['blocks'] if v['source'].get('table')})
    shape=('table' if count_tables else 'paragraph')+('_textbox' if any(v['source'].get('in_textbox') for v in doc.doc['blocks']) else '')
    return c,types,shape

def evaluate(folder,split='development',goldfile=None,mode='no-ai',notify=None):
    if split not in ('development','representative','holdout'):raise ValueError('split')
    if mode not in ('no-ai','peyma','union'):raise ValueError('mode')
    freeze=version();gold={}
    index=load_index()
    if goldfile:gold=json.loads(Path(goldfile).read_text(encoding='utf-8-sig'))['documents']
    files=list(find_files(folder,split,index))
    if not files:raise ValueError('empty')
    if split=='holdout' and (len(files)!=90 or not all(gold.get(k,{}).get('complete') for k,_ in files)):
        raise ValueError('blind_requires_90_labels')
    if split=='holdout':
        # Guard the blind execution before running the first inference.
        for sid,p in files:
            h,t=annotation_input(p)
            validate_gold(gold[sid],h,t)
    totals=Counter();category=defaultdict(Counter);shape=defaultdict(Counter);entities=defaultdict(Counter)
    failures=[];start=time.perf_counter()
    tracemalloc.start()
    try:
        for i,(sid,p) in enumerate(files,1):
            if notify:notify(i,len(files))
            try:
                c,types,layout=case(read(p),gold.get(sid),mode)
            except ModelError:raise
            except Exception as exc:
                reason=str(exc) if str(exc) in {'writer','large','no_text','bad_label','gold_mismatch','gold_overlap'} else 'read_or_pipeline'
                failures.append([sid,reason]);totals['errors']+=1;continue
            totals.update(c);category[sid[:4]].update(c);shape[layout].update(c)
            for key,val in types.items():entities[key].update(val)
            if c['direct_leak_docs'] or c['legal_damage']:failures.append([sid,'review_required'])
            if i%10==0:gc.collect()
        _,peak=tracemalloc.get_traced_memory()
    finally:tracemalloc.stop()
    if version()!=freeze or load_index()!=index:raise ValueError('changed')
    return {'split':split,'selected':len(files),'frozen_code':freeze,'mode':mode,
        'scenario':'all_fields; automatic and simulated remove-all-REVIEW; no publication clearance',
        'accuracy_measured':bool(totals['labelled_docs']),'complete_blind':split=='holdout' and totals['labelled_docs']==90,
        'summary':stats(totals),'per_category':{k:stats(v) for k,v in category.items()},
        'per_structure':{k:stats(v) for k,v in shape.items()},'per_type':{k:stats(v) for k,v in entities.items()},
        'notices':failures,'seconds':round(time.perf_counter()-start,3),'python_peak_bytes':peak,
        'publication_cleared':False}

def save(path,data):
    with open(path,'x',encoding='utf8') as f:json.dump(data,f,ensure_ascii=False,indent=2)
if __name__=='__main__':
    import argparse
    ap=argparse.ArgumentParser()
    ap.add_argument('folder',type=Path)
    ap.add_argument('--gold',type=Path)
    ap.add_argument('--mode',choices=('no-ai','peyma','union'),default='no-ai')
    ap.add_argument('--split',choices=('development','representative','holdout'),default='development')
    ap.add_argument('--out',type=Path,required=True)
    a=ap.parse_args()
    if a.out.suffix.lower()!='.json' or a.out.exists():ap.error('Choose a new JSON file')
    report=evaluate(a.folder,a.split,a.gold,a.mode)
    save(a.out,report);print(json.dumps(report['summary']))

