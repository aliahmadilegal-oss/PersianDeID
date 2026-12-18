"""Read-only local check. With no arguments, run generated DOCX tests only.

Drop up to three files on PersianDeID_Check_Form.cmd. Or run
python -B -E -S tests/check_form.py PATH [PATH ...] [--lines 29 30]
Print only structural counts and decisions. Never persist an input or a draft.
"""
from pathlib import Path
import bisect, json, os, sys, logging, warnings, contextlib
from collections import Counter
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from word_score import WORD
from compound_audit import audit, summarize, signature
from persiandeid.studio.studio_review import StudioReview, FIELDS, MASK
from persiandeid.core.fields import MAX_FILE
from persiandeid.core.intake import ingest_bytes
from persiandeid.core.identity_sections import heading, parse_person, BULLET, FORMAT_AS_SPACE
from persiandeid.core.context08 import pretty, label
from collections import defaultdict

VER='0.11.0 RC4'
def read_docx(path):
    if path.suffix.casefold()!='.docx' or not path.is_file():raise ValueError()
    with path.open('rb') as f:raw=f.read(MAX_FILE+1)
    if len(raw)>MAX_FILE:raise ValueError()
    return raw

def locate(doc):
    """For this audit only, the independently reported geometry selects the targets."""
    coords=[]
    for base in doc.starts:
        block=bisect.bisect_right(doc.analysis['starts'],base)-1
        src=doc.doc['blocks'][block]['source']
        coords.append((block+1,src.get('table',0),src.get('row',0),src.get('col',-1)+1,src.get('span',1)))
    return coords

def details(doc,coords,targets):
    """Codes and counters only. Never return raw text, offsets or role strings."""
    _,tid,row,_,_=coords[targets[0]]
    by_line=defaultdict(list)
    for i in doc.items:by_line[i['block']].append(i)
    previous=[]
    current=[]
    for j,(_,t,r,c,w) in enumerate(coords):
        if t!=tid or r>row or r<row-8:continue
        value=doc.lines[j].strip()
        if not value:continue
        tag=heading(value)
        caption=label(value)
        if r<row:
            if tag or caption:
                previous.append(dict(row=r,column=c,span=w,tag=tag,caption=caption))
            continue
        cell=doc.analysis['table_scope'].get((t,r,c-1))
        signals=[{k:i[k] for k in ('kind','rule','engine','action')} for i in by_line[j][:10]]
        current.append(dict(line=j+1,column=c,span=w,tag=tag,caption=caption,
            name_like=bool(parse_person(value)),numbered=bool(BULLET.match(pretty(value).translate(FORMAT_AS_SPACE))),
            previous_header=cell.header if cell else '',applied=cell.effective if cell else '',
            reason=cell.cause if cell else 'caption_or_empty',parallel=bool(cell and cell.adjacent),
            occupation=bool(cell and cell.job),items=signals))
    return dict(earlier_headers=previous[-28:],role_row=current[:40],
                truncated=len(previous)>28 or len(current)>40)

def check(raw, requested=()):
    doc=StudioReview(raw,'.docx','no-ai')
    state=doc.configure({'fields':list(FIELDS)},True)
    coords=locate(doc)
    rows=[j for j,(_,tid,r,c,_) in enumerate(coords) if (tid,r,c)==(1,6,1) and heading(doc.lines[j])=='role']
    if requested:
        targets=[i-1 for i in requested]
    elif rows:
        targets=[j for j,(_,tid,r,c,_) in enumerate(coords) if (tid,r,c)==(1,6,3) and doc.lines[j].strip()]
    else:targets=[]
    if not targets or len(targets)>8 or any(j<0 or j>=len(coords) for j in targets):
        return dict(status='layout_not_identified',publication_cleared=False)
    proof=details(doc,coords,targets)
    # This is only a word coverage check, not a decision to publish.
    decisions={i['id']:'REMOVE' for i in doc.items if i['action']=='REVIEW'}
    word_ok=False
    output=[]
    structured=False
    same_cells=False
    if any(i['action']!='KEEP' for i in doc.items):
        draft=doc.finish(dict(state,choices=decisions))
        parsed=ingest_bytes(doc.word,'.docx')['blocks']
        actual='\n'.join(b['raw_text'] for b in parsed)
        same_cells=signature(parsed)==signature(doc.doc['blocks'])
        output=actual.split('\n')
        word_ok=actual==draft['draft'] and len(output)==len(doc.lines)
        structured=draft['report']['writer']=='structured'
    result=[]
    for j in targets:
        b,t,r,c,w=coords[j]
        items=[i for i in doc.items if i['block']==j and i['kind']=='person']
        words=[m.span() for m in WORD.finditer(doc.lines[j])]
        def covered(allowed):
            marks=bytearray(len(doc.lines[j]))
            for i in items:
                if i['action'] in allowed:
                    a,z=i['start'],i['end']
                    marks[a:z]=b'\1'*(z-a)
            return sum(all(marks[a:z]) for a,z in words)
        auto=covered({'REMOVE'})
        both=covered({'REMOVE','REVIEW'})
        counts=Counter(i['action'] for i in items)
        result.append(dict(line=j+1,block=b,table=t,row=r,column=c,span=w,
            words=len(words),automatic_words=auto,with_review_words=both,
            person_all_words_proposed=bool(words) and both==len(words),
            person_review=counts['REVIEW'],person_auto=counts['REMOVE'],
            section_cell=sum(i['rule']=='section_cell' for i in items),
            only_masks_after_simulation=word_ok and MASK in output[j] and not WORD.search(output[j].replace(MASK,''))))
    _,tid,r,c,w=coords[targets[0]]
    neighbors=[j for j,(_,tt,rr,cc,_) in enumerate(coords) if (tt,rr,cc)==(tid,r,c+w) and doc.lines[j].strip()]
    unchanged=bool(neighbors) and word_ok and all(doc.lines[j]==output[j] for j in neighbors)
    expected_cell=bool(rows) and all(coords[j][1:4]==(1,6,3) for j in targets)
    anchored=expected_cell and all(coords[j][4]==w for j in targets)
    ok=len(result)==2 and structured and anchored and same_cells and unchanged and all(v['person_all_words_proposed'] and v['only_masks_after_simulation'] for v in result)
    # Legacy all-approved full-cell equality stays independent and strict.
    try:
        boundaries=audit(doc,state,decisions,coords,neighbors,result,output,anchored)
    except Exception:
        boundaries={'status':'check_error'}
    return dict(boundaries=boundaries,status='pass' if ok else 'inspect',targets=result,word_readback=word_ok,
                structured=structured,target_cell_confirmed=anchored,cell_map_unchanged=same_cells,adjacent_nonempty_lines=len(neighbors),adjacent_unchanged=unchanged,
                simulation='approve_review_in_memory',publication_cleared=False,diagnostics=proof)

def process(path,lines):
    try:
        src=read_docx(path)
        outcome=check(src,lines)
        outcome['source_unchanged']=src==read_docx(path)
        if not outcome['source_unchanged']:outcome['status']='inspect'
        return outcome
    except Exception:
        return dict(status='input_or_processing_error',publication_cleared=False)

def main(args):
    opts=list(args)
    lines=()
    if '--lines' in opts:
        at=opts.index('--lines')
        lines=tuple(map(int,opts[at+1:]))
        if not lines or len(set(lines))!=len(lines):raise ValueError()
        opts=opts[:at]
    paths=opts or [os.environ[k] for k in ('PERSIANDEID_FORM_INPUT','PERSIANDEID_FORM_INPUT2','PERSIANDEID_FORM_INPUT3') if os.environ.get(k)]
    if not paths:
        if lines:raise ValueError()
        from form_score import evaluate
        data=json.loads((ROOT/'tests'/'expected.json').read_bytes())
        current=evaluate()
        if current['total']!=data['forms']:raise ValueError()
        from compound_score import evaluate as measure_compounds
        pairs=measure_compounds()
        if pairs!=data['compounds']:raise ValueError()
        return dict(version=VER,mode='generated_forms',
                    current=current['total'],synthetic_compounds=pairs,publication_cleared=False)
    if len(paths)>3:raise ValueError()
    reports=[process(Path(p),lines) for p in paths]
    targets=[t for r in reports for t in r.get('targets',())]
    summary=dict(files=len(reports),passed=sum(r['status']=='pass' for r in reports),
        target_occurrences=len(targets),fully_proposed=sum(t['person_all_words_proposed'] for t in targets),
        target_words=sum(t['words'] for t in targets),
        automatic_words=sum(t['automatic_words'] for t in targets),
        with_review_words=sum(t['with_review_words'] for t in targets),
        only_masks=sum(t['only_masks_after_simulation'] for t in targets),
        adjacent_unchanged=sum(bool(r.get('adjacent_unchanged')) for r in reports),
        sources_unchanged=sum(bool(r.get('source_unchanged')) for r in reports))
    try:
        distinct=len({(s.st_dev,s.st_ino) for s in (Path(p).stat() for p in paths)})==len(paths)
    except OSError:
        distinct=False
    return dict(version=VER,mode='no-ai',fields='all',summary=summary,files=reports,
                boundary_summary=summarize(reports,distinct))

if __name__=='__main__':
    logging.disable(logging.CRITICAL)
    warnings.simplefilter('ignore')
    try:
        # Even unexpected parser diagnostics must not print document content.
        with open(os.devnull,'w') as silent,contextlib.redirect_stdout(silent),contextlib.redirect_stderr(silent):
            report=main(sys.argv[1:])
        # Keep summary last for the drag-and-drop console. Output one valid JSON object.
        if 'summary' in report:report['summary']=report.pop('summary')
        print(json.dumps(report,ensure_ascii=True,indent=2))
        if not all(x['status']=='pass' for x in report.get('files',[])):sys.exit(2)
    except Exception:
        print('{"status":"check_failed","publication_cleared":false}')
        sys.exit(1)
