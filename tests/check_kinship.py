"""Read-only acceptance check for a two-part party and a separate parent.

The test oracle below comes from the visible form, not the recognition code.
It never prints paths, input strings, names, original data or document hashes.
"""
import contextlib,logging,os,sys,json,warnings,re
from pathlib import Path
from check_form import read_docx,locate,VER,StudioReview,FIELDS,MASK,ingest_bytes,signature

# Each source character is mapped to exactly one character.
FOLD=str.maketrans({'ي':'ی','ك':'ک',**{c:' ' for c in '\u200e\u200f\u202a\u202b\u202c\ufeff'}})
WORD=r'[آاأإء-غف-یۀؤئًٌٍَُِّْٔـ]+(?:[‌\-][آاأإء-غف-یۀؤئًٌٍَُِّْٔـ]+)*'
SHAPE=re.compile(
    r'^\s*(?:\d+[-–.،)]\s*)?(?:(?:آقای|خانم)\s+)?[«"]?'
    rf'(?P<party>{WORD}\s+{WORD})[»"]?\s*[،,]?\s+فرزندِ?\s*[:：]?\s*(?:مرحومه?\s+)?'
    rf'[«"]?(?P<parent>{WORD}(?:\s+{WORD}){{0,3}})[»"]?[.،]?\s*$')
PROTECTED=re.compile(r'(?<!\w)(?:استشهادیه\s+اعسار|اعسار|تمایل|مجهول[\s‌]*المکان|وکیل\s+یا\s+نماینده|ماده\s*۱۳۱۳)(?!\w)')
MODES={'party_only':('party',),'parent_only':('parent',),'both':('party','parent')}

def check(raw,line=23):
    doc=StudioReview(raw,'.docx','no-ai')
    state=doc.configure({'fields':list(FIELDS)},True)
    j=line-1
    summary=dict(status='inspect',line=line,publication_cleared=False)
    if not 0<=j<len(doc.lines):
        summary['reason']='line_out_of_range'
        return summary
    original=doc.lines[j]
    loc=locate(doc)[j]
    result=summary
    result.update(table=loc[1],row=loc[2],column=loc[3],span=loc[4])
    caption=next((doc.lines[k].translate(FOLD).strip(' \t:：') for k in range(j-1,max(-1,j-4),-1)
                  if doc.lines[k].translate(FOLD).strip()),'')
    result['respondent_heading']=caption=='خوانده'
    m=SHAPE.fullmatch(original.translate(FOLD))
    on_line=[s for s in doc.items if s['block']==j and s['action']!='KEEP']
    result['signals']=[{name:s[name] for name in ('kind','action','rule','engine')} for s in on_line[:8]]
    result['expected_pattern']=bool(m)
    if not m:
        result['reason']='check_local_boundary'
        return result
    expected={k:m.span(k) for k in ('party','parent')}
    chosen={}
    for k,span in expected.items():
        matches=[s for s in on_line if s['kind']=='person' and (s['start'],s['end'])==span]
        result[k+'_exact']=len(matches)==1
        result[k+'_automatic']=len(matches)==1 and matches[0]['action']=='REMOVE'
        if len(matches)==1:chosen[k]=matches[0]['id']
    split=len(on_line)==2 and len(set(chosen.values()))==2
    result['separate_spans']=split
    intervals={}
    for x in doc.items:
        if x['kind']=='person' and x['action']!='KEEP':
            intervals.setdefault(x['block'],[]).append((x['start'],x['end']))
    controls=flags=0
    for i,source in enumerate(doc.lines):
        for hit in PROTECTED.finditer(source.translate(FOLD)):
            controls+=1
            flags+=any(a<hit.end() and b>hit.start() for a,b in intervals.get(i,()))
    result.update(protected_terms_checked=controls,legal_terms_as_person=flags)
    if not split:
        result['reason']='wrong_or_missing_span'
        return result
    def goal(remove):
        s=original
        for k in ('parent','party'):
            if k in remove:
                a,b=expected[k]
                s=s[:a]+MASK+s[b:]
        return s
    def readback(choices):
        draft=doc.finish(dict(state,choices=choices))
        blocks=ingest_bytes(doc.word,'.docx')['blocks']
        out='\n'.join(b['raw_text'] for b in blocks)
        ok=(draft['report']['writer']=='structured' and out==draft['draft']
            and signature(blocks)==signature(doc.doc['blocks']))
        return out.split('\n'),ok
    tests={}
    for mode,remove in MODES.items():
        # Force all other suggestions to KEEP for an independent differential
        # test. Changing a single ID must not touch any other source text.
        hide={chosen[k] for k in remove}
        choices={x['id']:('REMOVE' if x['id'] in hide else 'KEEP') for x in doc.items}
        output,ok=readback(choices)
        wanted=list(doc.lines)
        wanted[j]=goal(remove)
        tests[mode]=ok and output==wanted
    result['independent_word_edits']=tests
    output,ok=readback({s['id']:'REMOVE' for s in doc.items if s['action']=='REVIEW'})
    result['word_and_grid_ok']=ok
    result['both_masked_cue_preserved']=len(output)==len(doc.lines) and output[j]==goal(MODES['both'])
    def protected(lines):
        return [(i,s[m.start():m.end()]) for i,s in enumerate(lines) for m in PROTECTED.finditer(s.translate(FOLD))]
    result['protected_text_preserved']=protected(output)==protected(doc.lines)
    if (ok and result['respondent_heading'] and flags==0 and result['protected_text_preserved'] and
        result['both_masked_cue_preserved'] and all(tests.values())):
        result['status']='pass'
    return result

def main(args):
    opts=list(args)
    line=23
    if '--line' in opts:
        at=opts.index('--line')
        line=int(opts[at+1])
        if not 1<=line<=1000000:raise ValueError()
        del opts[at:at+2]
    if not opts and os.environ.get('PERSIANDEID_KINSHIP_INPUT'):opts=[os.environ['PERSIANDEID_KINSHIP_INPUT']]
    if len(opts)>1:raise ValueError()
    if not opts:
        from kinship_score import evaluate
        data=evaluate()
        if data!=json.loads((Path(__file__).resolve().parent/'expected.json').read_bytes())['kinship']:raise ValueError()
        return dict(version=VER,mode='synthetic_only',counts=data,publication_cleared=False)
    path=Path(opts[0])
    raw=read_docx(path)
    outcome=check(raw,line)
    outcome['source_unchanged']=read_docx(path)==raw
    if not outcome['source_unchanged']:outcome['status']='inspect'
    return dict(version=VER,mode='no-ai',fields='all',kinship_summary=outcome)

if __name__=='__main__':
    logging.disable(logging.CRITICAL)
    warnings.simplefilter('ignore')
    try:
        with open(os.devnull,'w') as silent,contextlib.redirect_stdout(silent),contextlib.redirect_stderr(silent):
            report=main(sys.argv[1:])
        print(json.dumps(report,ensure_ascii=True,indent=2))
        if report.get('kinship_summary',{}).get('status')=='inspect':sys.exit(2)
    except Exception:
        print('{"status":"check_failed","publication_cleared":false}')
        sys.exit(1)
