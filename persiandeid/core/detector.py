"""Studio decision input. Work on a single document and keep sensitive evidence in RAM."""
from collections import Counter,defaultdict
from dataclasses import replace
from bisect import bisect_right
from time import perf_counter
import re
from persiandeid.core.fields import Hit, MAP, _canonical, field_candidates, InputError, models_path
from persiandeid.core.context08 import (person_end, ORG_TAIL, Signal, pretty, compact, structural, prose, law, linked_sources, check,
                       ROLES, PUBLIC, STOP, strip, label, additional, vertical_labels, loose, PREFIX, non_person_value)
from persiandeid.core.runtime_info import KEYS, ModelError
from persiandeid.core.identity_sections import scan_sections
from persiandeid.core.table_scope import TableContext
from persiandeid.core import unified
from persiandeid.core import project_fields
from persiandeid.core import kinship

def elapsed(start):return round((perf_counter()-start)*1000,2)
def stat(n=0,ms=0,blocks=0,status='ran',**kw):
    return dict(status=status,enabled=status!='skipped',loaded=status=='ran',ran=status=='ran',
                blocks=blocks,evidence=n,ms=round(ms,2),**kw)

def choose(signals,text):
    # Descending precedence, then prefer a complete span. Preserve meaningful
    # remainders as separate REVIEW items rather than throwing away tails.
    by_interval=defaultdict(list)
    for x in signals:
        if not 0<=x.a<x.b<=len(text):raise InputError('range')
        by_interval[x.a,x.b].append(x)
    merged=[]
    for key,items in by_interval.items():
        best=max(items,key=lambda s:s.priority)
        kinds={v.field for v in items if v.field not in ('unknown','row')}
        if best.field=='law':
            if kinds-{'law','date'} and best.rule!='public_reference':
                best=replace(best,rule='citation_conflict',review=True)
        elif best.field!='row' and len(kinds)>1:
            if any(x.field!=best.field and x.field!='unknown' and (x.priority>=90 or x.source=='ner') for x in items):
                best=replace(best,review=True,rule='conflict')
        if best.field=='unknown' and best.priority<105:best=replace(best,review=True)
        if best.validation=='fail':best=replace(best,review=True,rule='invalid')
        merged.append(best)
    accepted=[];ends=[]
    for x in sorted(merged,key=lambda s:(-s.priority,s.a,-s.b)):
        pos=bisect_right(ends,x.a)
        if pos>=len(accepted) or accepted[pos].a>=x.b:
            accepted.insert(pos,x);ends.insert(pos,x.b);continue
        # Generic digit matches nested in another field contribute only evidence.
        if x.field in ('law','row') or x.rule in ('surname','similar','name_hint','place','repeat_hint','section_repeat'):continue
        remaining=[];cursor=x.a
        for i in range(pos,len(accepted)):
            win=accepted[i]
            if win.a>=x.b:break
            if cursor<win.a:remaining.append((cursor,win.a))
            cursor=max(cursor,win.b)
        if cursor<x.b:remaining.append((cursor,x.b))
        for a,b in remaining:
            a,b=strip(text,a,b)
            if a>=b or not re.search(r'\w',text[a:b]) or compact(text[a:b]) in ROLES|STOP:continue
            if x.field in ('person','org') and PREFIX.fullmatch(pretty(text[a:b])+' '):continue
            if x.field=='unknown' and not re.search(r'\d',text[a:b]):continue
            if x.field=='address' and x.source=='structure':s=replace(x,a=a,b=b)
            else:s=replace(x,a=a,b=b,rule='overlap',review=True)
            j=bisect_right(ends,a)
            accepted.insert(j,s);ends.insert(j,b)
    if len(accepted)>20000:raise InputError('large')
    return accepted,by_interval

def plan(doc,mode,notify=None,runner=None):
    start=perf_counter()
    blocks=doc['blocks'];n=len(blocks);keys=KEYS[mode]
    trace={};predictions={};signals=[];evidence=[];aliases={};times=Counter();by_engine=Counter()
    def progress(stage,i=0,total=1):
        if notify:notify(stage,i,total)
    starts=[];pieces=[];cursor=0;headings=[]
    for b in blocks:
        starts.append(cursor);part=_canonical(b['raw_text']);pieces.append(part)
        if 'cell' in b['source'] and label(part) in ('address','first','family','person','father','incident','role','row','other','org','id_phone'):
            headings.append((cursor,cursor+len(part)))
        cursor+=len(part)+1
    text='\n'.join(pieces)
    progress('structure')
    before=perf_counter()
    grid=TableContext()
    table,seeds=structural(doc,starts,grid)
    signals.extend(table)
    families=[text[x.a:x.b] for x in table if x.role=='family' and x.field=='person' and not x.review]
    tables={b['source']['table'] for b in blocks if 'table' in b['source']}
    trace['structure']=stat(len(table),elapsed(before),n,tables=len(tables),**grid.counts)
    for key in ('peyma','combined'):
        if key not in keys:
            trace[key]=stat(status='skipped',reason='mode')
            continue
        before=perf_counter();stage='load';done=0
        progress(key,0,n)
        def tick(count):
            nonlocal done,stage
            done=count;stage='inference';progress(key,done,n)
        try:
            if runner:rows,model=runner(key,blocks,models_path())
            else:rows,model=unified.run_model(key,blocks,models_path(),tick)
            stage='inference'
            if len(rows)!=n:raise ValueError('mismatched rows')
            for row,b in zip(rows,blocks):
                if any(not 0<=v[0]<v[1]<=len(b['normalized_text']) or v[2] not in {'PERSON','ORGANIZATION','LOCATION'} for v in row):
                    raise ValueError('invalid span')
            predictions[key]=rows
            trace[key]=stat(sum(map(len,rows)),elapsed(before),n,windows=model.get('windows',0),
                            revision=model.get('provenance',{}).get('revision','')[:40],
                            cached=model.get('cached',False),load_ms=round(1000*model.get('load_seconds',0),2))
        except Exception as exc:
            trace[key]=stat(0,elapsed(before),done,'failed',stage=stage)
            trace[key]['loaded']=stage!='load'
            raise ModelError(key,stage,trace) from exc
    progress('detection',0,n)
    for i,(part,b,base) in enumerate(zip(pieces,blocks,starts)):
        groups=unified.merge_evidence(b,{k:r[i] for k,r in predictions.items()},times)
        evidence.append(groups)
        # Project each exact evidence group independently. Each original source
        # remains accessible locally even when the rendered decision is singular.
        raw=b['raw_text']
        def offset(k):return k if '\r\n' not in raw else k-raw.count('\r\n',0,k)
        for g in groups:
            left,right=g['raw_span'];a=base+offset(left);z=base+offset(right)
            for ev in g['evidence']:
                kind=ev['engine'];by_engine[kind]+=1
                if kind not in ('ner','legal_context'):continue
                f=MAP.get(ev['type'])
                if not f:continue
                v=text[a:z];role=ev.get('role','')
                if kind=='legal_context' and any(c in v for c in ('\t','\n')):continue
                if compact(v) in ROLES or compact(v) in ('دادگاهعمومیحقوقی','دادگاهکیفری','دادسرا','خواهان','خوانده') or PUBLIC.fullmatch(pretty(v)):
                    signals.append(Signal(a,z,'law','protected_title',170,source='protection'));continue
                if kind=='ner':
                    if f=='person':
                        title=PREFIX.match(pretty(v))
                        if title:
                            a+=title.end()
                            v=text[a:z]
                        if not v.strip():continue
                        if compact(v) in {'ناشی','مطابق','وفق','بهشرح','بدینوسیله','علیرغم','بهطرفیت','بهعنوان','خسارتوارده'}:
                            continue
                    signals.append(Signal(a,z,f,'ner',61,True,source='ner',score=ev.get('score')))
                else:
                    pre=PREFIX.match(pretty(v))
                    if pre:
                        a+=pre.end()
                        v=text[a:z]
                        if not v.strip():continue
                    if compact(v) in {'وکیلپایهیک','پایهیک','مدعی','منکر','تسخیری'}:continue
                    # An explicit caption can also precede a clause, e.g. a pleading.
                    if f=='org':
                        boundary=ORG_TAIL.search(pretty(v))
                        if boundary:
                            z=a+boundary.start()
                            v=text[a:z]
                            if len(v.split())<2:continue
                    if f=='person' and non_person_value(v):continue
                    if f=='person' and '،' not in v and not v.startswith('«'):
                        bound=person_end(v,0,len(v),6)
                        if bound<len(v) and not re.match(r'^[آ-ی]\. ',v):
                            if not bound:continue
                            z=a+bound
                            v=text[a:z]
                    uncertain=ev['type']=='PARTY_NAME' or compact(role) in ('طرفقرارداد','طرفاعتراض') or (f=='person' and len(v.split())<2 and role not in ('نام','نام پدر','نام خانوادگی'))
                    signals.append(Signal(a,z,f,'untyped_party' if compact(role)=='طرفقرارداد' and f=='person' else 'label_name',99,uncertain,compact(role),kind))
                    if not uncertain and f in ('person','org') and len(v.split())>=2:
                        seeds.append((v,a,z,f))
        t=perf_counter()
        rg=[dict(g,evidence=[ev for ev in g['evidence'] if ev['engine']=='regex']) for g in groups]
        for priority,h in field_candidates(b,rg):
            a=base+offset(h.a);z=base+offset(h.b);field=h.field
            if field=='address':continue # Bounded address pass below
            review=field in ('unknown','property')
            if field=='law':continue
            p=priority
            if field=='phone':p=130
            if field in ('case','judgment','archive','postal','national','birth','card','iban','account','orgid','email'):p=max(p,117)
            if field=='amount':p=max(p,110)
            if field=='date':p=max(p,107)
            if field=='plate':p=128
            if field=='property':p=117
            validation=check(field,text[a:z])
            signals.append(Signal(a,z,field,'ambiguous' if review else 'identifier',p,review,source='regex',validation=validation))
        times['patterns']+=perf_counter()-t
        if len(signals)>100000:raise InputError('large')
        if i%5==0 or i==n-1:progress('detection',i+1,n)
    for k in ('regex','algorithm','legal_context'):
        trace[k]=stat(by_engine[k],times[k]*1000,n)
    trace['regex'].update(extra_ms=round(times['patterns']*1000,2))
    t=perf_counter()
    progress('context')
    narrative=[];guard=[];cursor=0
    project_groups=[]
    for line in text.split('\n'):
        if line.strip():
            if 'پروژ' in line:
                block=blocks[bisect_right(starts,cursor)-1]
                project_groups.extend(project_fields.group_at(line,cursor,block.get('_edited_caption',False)))
            local,extra=prose(line,cursor);narrative.extend(local);seeds.extend(extra)
            narrative.extend(additional(line,cursor))
            narrative.extend(loose(line,cursor))
        cursor+=len(line)+1
    vertical=[b if 'cell' not in blocks[i]['source'] and not blocks[i].get('_edited_caption') else '' for i,b in enumerate(pieces)]
    narrative.extend(vertical_labels(vertical,starts))
    narrative.extend(grid.employers)
    signals.extend(narrative)
    trace['context']=stat(len(narrative),elapsed(t),n)
    progress('identity')
    t=perf_counter()
    section_hits,section_stats=scan_sections(blocks,pieces,starts,signals,text,grid)
    signals.extend(section_hits)
    relatives,kin_stats=kinship.scan(blocks,pieces,starts,signals,text,grid)
    signals.extend(relatives)
    trace['identity']=stat(len(section_hits)+len(relatives),elapsed(t),n,**section_stats,**kin_stats)
    progress('link')
    t=perf_counter()
    linked,aliases=linked_sources(text,signals,seeds,families)
    signals.extend(linked)
    trace['link']=stat(len(linked),elapsed(t),n)
    t=perf_counter()
    progress('protection')
    cursor=0
    for line in text.split('\n'):
        if line.strip():guard.extend(law(line,cursor))
        cursor+=len(line)+1
    signals.extend(guard)
    trace['protection']=stat(len(guard),elapsed(t),n)
    progress('decision')
    t=perf_counter()
    # Headers can contain examples of address vocabulary, but are never values.
    if headings:
        limits=[v[0] for v in headings]
        def is_title(sig):
            idx=bisect_right(limits,sig.a)-1
            return idx>=0 and sig.b<=headings[idx][1]
        signals=[s for s in signals if not is_title(s)]
    if grid.jobs:signals=[s for s in signals if not grid.unrelated_job(s)]
    signals,parts=project_fields.apply(project_groups,signals,text)
    trace['context']['project_components']=parts
    trace['context']['evidence']+=parts
    selected,index=choose(signals,text)
    trace['decision']=stat(len(selected),elapsed(t),n,candidates=len(signals),exact_groups=len(index),
                           raw_evidence=sum(by_engine.values()),review_flags=by_engine['legal_review'])
    return dict(text=text,starts=starts,decisions=selected,private=index,table_scope=grid.cells,
                private_raw=evidence,aliases=aliases,engines=trace,elapsed_ms=elapsed(start))

