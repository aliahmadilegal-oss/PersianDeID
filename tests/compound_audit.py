"""Independent, local Word checks for the two reported table layouts.

This is a test oracle for ONE reported structure, not the detector. It uses
neither its patterns nor its proposed boundaries to compute expected edits.
No source strings, file identifiers, or replacements leave these functions.
"""
import re
from collections import Counter
from persiandeid.studio.studio_review import MASK
from persiandeid.core.intake import ingest_bytes

# One-to-one translations keep original character offsets. ZWNJ inside a
# two-part company name is part of the word. The role and two-word restriction
# are properties of the reported test case, never global production rules.
_CANON=str.maketrans({'ي':'ی','ك':'ک',**{c:' ' for c in '\u200e\u200f\u202a\u202b\u202c\ufeff'}})
_PROFILE=re.compile(
    r'^\s*سازنده\s+و\s+مدیر[\s‌]*عامل\s+(?P<cue>شرکت)\s+'
    r'(?P<org>\S+\s+\S+)\s+پروژه(?:ٔ|‌ی)?[\s:：]+(?P<project>\S(?:.*?\S)?)\s*$')
_EDGES=' \t،,؛;:.«»“”"()[]–-\u00a0'
CASES={'keep_both':(), 'org_only':('org',), 'project_only':('project',), 'both':('org','project')}

def signature(blocks):
    return [tuple(b['source'].get(k) for k in ('table','row','col','span','merge')) for b in blocks]

def reference(line):
    original=line.translate(_CANON)
    m=_PROFILE.fullmatch(original)
    if not m:return None
    gold={}
    for k in ('org','project'):
        a,b=m.span(k)
        while a<b and original[a] in _EDGES:a+=1
        while b>a and original[b-1] in _EDGES:b-=1
        if a>=b:return None
        gold[k]=(a,b)
    return (m.start('cue'),m.end('project')),gold

def expected(line,gold,remove):
    for k in reversed(('org','project')):
        if k in remove:
            a,b=gold[k]
            line=line[:a]+MASK+line[b:]
    return line

def audit(doc,state,decisions,coords,neighbors,targets,approved,anchored):
    if len(neighbors)!=1:return {'status':'not_applicable'}
    j=neighbors[0]
    line=doc.lines[j]
    ref=reference(line)
    if not ref:return {'status':'not_applicable'}
    envelope,gold=ref
    layout=coords[j][3]
    target_lines={4:([29,30],32,1),5:([28,29],30,2)}
    shape=bool(anchored and layout in target_lines and
        target_lines[layout]==([v['line'] for v in targets],j+1,targets[0]['span']) and
        coords[j][1:3]==(1,6) and envelope==(19,45))
    items=[s for s in doc.items if s['block']==j and s['action']!='KEEP']
    found={}
    for kind,bounds in gold.items():
        matches=[s for s in items if s['kind']==kind and s['action']=='REVIEW'
                 and (s['start'],s['end'])==bounds]
        if len(matches)==1:found[kind]=matches[0]['id']
    split=len(items)==2 and len(set(found.values()))==2
    result=dict(status='inspect',line=j+1,source_shape_matches=shape,
                company_review='org' in found,project_review='project' in found,
                separate_spans=split,variants_passed=0,cases={},title_unchanged=False)
    if not split or len(approved)!=len(doc.lines):return result
    prefix=line[:envelope[0]]
    title=True
    people=len(targets)==2 and all(v['words'] and v['person_all_words_proposed'] and
        v['person_review'] and not v['person_auto'] and v['only_masks_after_simulation']
        for v in targets)
    for scenario,removed in CASES.items():
        choices=dict(decisions)
        for k,item_id in found.items():
            choices[item_id]='REMOVE' if k in removed else 'KEEP'
        try:
            draft=doc.finish(dict(state,choices=choices))
            blocks=ingest_bytes(doc.word,'.docx')['blocks']
            out='\n'.join(b['raw_text'] for b in blocks)
            lines=out.split('\n')
            title=title and len(lines)>j and lines[j].startswith(prefix)
            goal=approved.copy()
            goal[j]=expected(line,gold,removed)
            result['cases'][scenario]=bool(people and draft['report']['writer']=='structured'
                and signature(blocks)==signature(doc.doc['blocks']) and out==draft['draft']
                and lines==goal and (scenario!='both' or lines==approved))
        except Exception:
            title=False
            result['cases'][scenario]=False
    result['title_unchanged']=title
    result['variants_passed']=sum(result['cases'].values())
    if shape and title and result['variants_passed']==len(CASES):result['status']='pass'
    return result

def summarize(reports,distinct):
    tests=[r.get('boundaries',{}) for r in reports]
    counts=Counter(b.get('line') for b in tests)
    def count(k):return sum(bool(b.get(k)) for b in tests)
    passed=sum(b.get('status')=='pass' and bool(r.get('source_unchanged')) for b,r in zip(tests,reports))
    return dict(files=len(tests),passed=passed,company_reviews=count('company_review'),
        project_reviews=count('project_review'),title_unchanged=count('title_unchanged'),
        separate_spans=count('separate_spans'),keep_both_unchanged=sum(
            bool(b.get('cases',{}).get('keep_both')) for b in tests),
        variants_passed=sum(b.get('variants_passed',0) for b in tests),variants_expected=len(tests)*len(CASES),
        three_form_pass=bool(len(tests)==passed==3 and distinct and counts=={32:2,30:1}
            and sum(v['words'] for r in reports for v in r.get('targets',()))==9),
        publication_cleared=False)
