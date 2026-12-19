"""Session state for a single document in PersianDeID Studio."""
import bisect
import secrets
from collections import Counter
from persiandeid.core.fields import (ROOT, Hit, FIELDS, NUMBERS, PRESETS, _split_around,
                    InputError, available)
from persiandeid.core.common import caution
from time import perf_counter
from collections import defaultdict
from persiandeid.core.common import fa
from persiandeid.core.fields import ALL_DIGITS, get_document, models_path
from persiandeid.core.context08 import compact
from persiandeid.core.detector import plan,stat,elapsed
from persiandeid.core.repeat_check import word_repeats, merge_marks
from persiandeid.core.runtime_info import registry
from persiandeid.core.word_layout import rebuild

OPTIONS = set(FIELDS) | {NUMBERS}
LIMIT = 65000
MASK = '(حذف شده)'


def configuration():
    runtime=registry(models_path())
    return {'runtime':runtime,'modes':runtime['modes'], 'fields':FIELDS, 'numbers':NUMBERS,'mask':MASK,
            'presets':{k:sorted(v) for k,v in PRESETS.items()}}


def checked_fields(options):
    items=options.get('fields',sorted(PRESETS['all']))
    if not isinstance(items,list) or len(items)>len(OPTIONS) or any(type(k)!=str or k not in OPTIONS for k in items):
        raise ValueError('Invalid category')
    return set(items)


def without_collisions(hits,exclude):
    j=0
    for h in hits:
        while j<len(exclude) and exclude[j].b<=h.a: j+=1
        if j==len(exclude) or h.b<=exclude[j].a: yield h


class StudioReview:
    def __init__(self,data,ext='.txt',mode='no-ai',demo=False,notify=None,runner=None):
        self.mode,self.ext,self.demo=mode,ext,demo
        self.runner=runner
        self.sid=secrets.token_hex(16);self.batch=0;self.items=[];self.active=()
        if notify:notify('parser',0,1)
        t=perf_counter()
        self.doc=get_document(data,ext)
        self.warnings=tuple(self.doc['warnings'])
        n=len(self.doc['blocks'])
        parser=stat(sum(len(b['runs']) for b in self.doc['blocks']),elapsed(t),n)
        self.analysis=plan(self.doc,mode,notify,runner)
        self.engines={'parser':parser,**self.analysis['engines']}
        self.text=self.analysis['text']
        self.lines=self.text.split('\n')
        self.starts=[0]
        for s in self.lines[:-1]:self.starts.append(self.starts[-1]+len(s)+1)
        self.numbers=tuple(Hit(*m.span(),NUMBERS) for m in ALL_DIGITS.finditer(self.text))
        if len(self.numbers)>60000:raise InputError('large')
        self.core=[];self.meta={}
        for item in self.analysis['decisions']:
            i=bisect.bisect_right(self.starts,item.a)-1
            while i<len(self.starts) and self.starts[i]<item.b:
                a=max(item.a,self.starts[i]);b=min(item.b,self.starts[i]+len(self.lines[i]))
                if a<b:
                    hit=Hit(a,b,item.field)
                    self.core.append(hit);self.meta[hit]=item
                i+=1
        self.counts=Counter(h.field for h in self.core)
        self.counts[NUMBERS]=sum(1 for _ in _split_around(self.numbers,[h for h in self.core if h.field in ('row','law')]))
        self.word=None

    def row(self,h,action,reason):
        i=bisect.bisect_right(self.starts,h.a)-1
        idx=bisect.bisect_right(self.analysis['starts'],h.a)-1
        src=self.doc['blocks'][idx]['source']
        m=self.meta.get(h)
        return dict(id=f'{h.field}-{h.a}-{h.b}',kind=h.field,block=i,start=h.a-self.starts[i],
                    end=h.b-self.starts[i],action=action,reason=reason,rule=m.rule if m else 'digits',
                    engine=m.source if m else 'regex',check=m.validation if m else 'not_checked',
                    position=[src.get('table',0),src.get('row',0),src.get('col',-1)+1])

    def configure(self,options,initial=False):
        if not initial:self.guard(options)
        selected=checked_fields(options)
        auto=options.get('auto') is True
        if auto:selected=set()
        pool=self.core;protected=[]
        if NUMBERS in selected:
            # Keep legal and list numbers intact even for the global digits option.
            primary=[h for h in pool if h.field in selected|{'row','law'} or
                     (h.field in ('national','phone','postal','card','unknown','iban','orgid','date','amount') and self.meta[h].review)]
            digits=list(_split_around(self.numbers,primary))
            preserved=list(without_collisions(pool,digits))
            safe=set(preserved)
            for h in pool:
                if h in safe:continue
                i=bisect.bisect_right(self.starts,h.a)-1
                protected.append([i,h.a-self.starts[i],h.b-self.starts[i]])
            pool=sorted(preserved+digits)
        if len(pool)>LIMIT:raise InputError('large')
        rows=[]
        for h in pool:
            info=self.meta.get(h)
            reason=info.rule if info else 'digits'
            if h.field in ('law','row'):
                choice='REVIEW' if info.review and (auto or selected & {'law','unknown',NUMBERS,'phone','national','case','judgment'}) else 'KEEP'
            elif info and info.rule=='untyped_party' and (auto or selected & {'person','org'}):choice='REVIEW'
            elif not auto and h.field not in selected and not (NUMBERS in selected and info and info.review and any(c.isdigit() for c in self.text[h.a:h.b])):
                choice='KEEP';reason='unselected'
            elif info and info.review:choice='REVIEW'
            elif h.field in ('date','amount') and (auto or selected-{'date','amount',NUMBERS}):
                # Narrowing a broad selection must not silently approve sensitive amounts/dates.
                choice='REVIEW';reason='risk'
            else:choice='REMOVE'
            rows.append(self.row(h,choice,reason))
        if not initial:self.manual_hits(options,pool)
        self.batch+=1;self.pool=pool;self.items=rows;self.auto=auto;self.selected=selected;self.word=None
        counts=Counter(r['action'] for r in rows)
        reply=dict(items=rows,batch=self.batch,fields=sorted(selected),auto=auto,protected=protected,
                   diagnostics=self.engines,decisions=dict(counts))
        if initial:reply.update(session=self.sid,lines=self.lines,warnings=self.warnings,mode=self.mode,totals=dict(self.counts))
        return reply


    def guard(self,msg):
        if msg.get('session')!=self.sid or msg.get('batch')!=self.batch:
            raise InputError('stale')

    def manual_hits(self,msg,pool):
        manual=msg.get('manual',[])
        if not isinstance(manual,list) or len(manual)>5000:raise ValueError('Invalid selections')
        hits=[]
        for values in manual:
            if not isinstance(values,list) or len(values)!=3 or any(type(x)!=int for x in values):raise ValueError('Invalid offsets')
            i,a,b=values
            if not 0<=i<len(self.lines) or not 0<=a<b<=len(self.lines[i]):raise ValueError('Bad range')
            hits.append(Hit(self.starts[i]+a,self.starts[i]+b,'manual'))
        hits.sort()
        if any(a.b>b.a for a,b in zip(hits,hits[1:])) or len(list(without_collisions(hits,pool)))!=len(hits):
            raise InputError('conflict')
        return hits

    def finish(self,msg):
        self.guard(msg)
        self.word=None
        decisions=msg.get('choices',{})
        if not isinstance(decisions,dict) or not set(decisions)<={x['id'] for x in self.items}:raise ValueError('Bad item')
        active=self.manual_hits(msg,self.pool)
        overrides=0;protected_edits=0
        retained=[]
        for h,item in zip(self.pool,self.items):
            choice=decisions.get(item['id'],item['action'])
            if choice not in ('KEEP','REMOVE'):raise InputError('pending')
            if choice=='REMOVE':
                active.append(h)
                if h.field in ('law','row'):protected_edits+=1
            elif item['action']!='KEEP':
                overrides+=1
                if item['engine']=='identity':retained.append(h)
        self.active=tuple(sorted(active))
        if not self.active:raise InputError('no_match')
        mode='blank' if msg.get('blank') is True else 'linked' if msg.get('linked') is True else 'mask'
        people={};edits=defaultdict(list);chunks=[];cursor=0
        for hit in self.active:
            key=self.analysis['aliases'].get((hit.a,hit.b))
            name='' if mode=='blank' else MASK
            if key and mode=='linked' and hit.field in ('person','org'):
                kind='شخص' if hit.field=='person' else 'سازمان'
                if key not in people:people[key]=f'[{kind} {fa(len(people)+1)}]'
                name=people[key]
            idx=bisect.bisect_right(self.analysis['starts'],hit.a)-1
            base=self.analysis['starts'][idx]
            if hit.b>base+len(self.doc['blocks'][idx]['raw_text']) or hit.a<cursor:raise InputError('conflict')
            edits[idx].append((hit.a-base,hit.b-base,name))
            chunks.extend((self.text[cursor:hit.a],name));cursor=hit.b
        chunks.append(self.text[cursor:]);draft=''.join(chunks)
        t=perf_counter()
        data,parsed,writer=rebuild(self.doc,edits,draft)
        timing=elapsed(t);t=perf_counter()
        # Only authorize the exact Word bytes already read back. Run detection
        # on those bytes, including their table context, not just on the input.
        # Suppress only the markers we wrote at known intervals. Never hide
        # literal tokens that were already in the input or unexamined suffixes.
        from persiandeid.core.intake import normalize
        # Only remove exact replacement tokens from the verification view.
        # It has the same string offsets in structured, fallback and text output.
        checked=list(draft)
        delta=0
        for hit,replacement in zip(self.active,chunks[1::2]):
            at=hit.a+delta
            if draft[at:at+len(replacement)]!=replacement:raise InputError('writer')
            checked[at:at+len(replacement)]=' '*len(replacement)
            delta+=len(replacement)-(hit.b-hit.a)
        checked=''.join(checked)
        cursor=0
        for idx,block in enumerate(parsed['blocks']):
            # Masking a same-line value can turn its label into a new vertical
            # heading. Do not reclassify the next paragraph on that basis.
            if idx in edits and len(parsed['blocks'])==len(self.doc['blocks']):
                block['_edited_caption']=True
            original=block['raw_text']
            block['raw_text']=checked[cursor:cursor+len(original)]
            if block['raw_text']!=original:
                block['normalized_text'],block['normalized_to_raw']=normalize(block['raw_text'])
            cursor+=len(original)+1
        scan=plan(parsed,self.mode,runner=self.runner) if draft.strip() else None
        after=Counter(s.field for s in scan['decisions'] if s.field not in ('law','row')) if scan else Counter()
        enabled=set(FIELDS) if self.auto else self.selected|{h.field for h in active}
        left={k:v for k,v in after.items() if k in enabled}
        if NUMBERS in enabled and scan:
            guards=[Hit(s.a,s.b,s.field) for s in scan['decisions'] if s.field in ('law','row')]
            nums=[Hit(*m.span(),NUMBERS) for m in ALL_DIGITS.finditer(checked)]
            total=sum(1 for _ in _split_around(nums,guards))
            if total:left[NUMBERS]=total
        # Offsets only in the private preview, never in the saved JSON.
        marks=[]
        # A redacted list may no longer anchor its retained continuation.
        # Map deliberate keeps across edits from the original scan, even then.
        j=0
        delta=0
        for h in retained:
            while j<len(self.active) and self.active[j].b<=h.a:
                delta+=len(chunks[2*j+1])-(self.active[j].b-self.active[j].a)
                j+=1
            if draft[h.a+delta:h.b+delta]!=self.text[h.a:h.b]:raise InputError('writer')
            marks.append([h.a+delta,h.b+delta,h.field])
        if scan:
            for v in scan['decisions']:
                if v.field in left and v.field not in ('law','row'):
                    a,b=v.a,v.b
                    while a<b and checked[a].isspace():a+=1
                    while b>a and checked[b-1].isspace():b-=1
                    if a<b:marks.append([a,b,v.field])
        # Exact source offsets allow the review panel to show even a repeated
        # value with no title on the second occurrence. Never join over a mask.
        comparison=list(checked)
        delta=0
        for hit,replacement in zip(self.active,chunks[1::2]):
            at=hit.a+delta
            comparison[at:at+len(replacement)]='|'*len(replacement)
            delta+=len(replacement)-(hit.b-hit.a)
        repeat,repeat_marks=word_repeats(self.text,self.active,''.join(comparison))
        marks=merge_marks(marks,repeat_marks)
        risk=[k for k in ('address','date','amount','property','person','org','project','plate') if after[k]]
        warns=sorted({v.split(':')[0] for v in self.warnings})
        report=dict(version='PersianDeID Studio 0.11.0 RC5',input=self.ext[1:],mode=self.mode,fields=sorted(self.selected),
            automatic=self.auto,removed=dict(Counter(h.field for h in active)),removed_count=len(active),
            kept_exceptions=overrides,retained_section_count=len(retained),repeated_values=repeat,remaining_selected=left,remaining_fields=dict(after),
            source_warning_count=len(self.warnings),warnings=warns,marked=mode!='blank',replacement=mode,
            writer=writer,word_readback=True,verified_text=True,review_pending=0,publication_cleared=False,
            decisions=dict(Counter(v['action'] for v in self.items)),manual_count=len(msg.get('manual',[])),
            review_completed=sum(v['action']=='REVIEW' for v in self.items),legal_overrides=protected_edits,
            reasons=dict(Counter(i['reason'] for i in self.items)),engines=self.engines,
            combination_fields=risk,write_ms=timing,verify_ms=elapsed(t))
        alerts=[]
        if left or repeat:alerts.append(caution(report).split('نسخهٔ فعلی ذخیره شود؟')[0].strip())
        if retained:alerts.append(f'با انتخاب شما {fa(len(retained))} عبارت از بخش مشخصات در متن مانده است. قسمت‌های زرد را بررسی کنید.')
        if protected_edits:alerts.append('با تصمیم شما، بخشی از ارجاع حقوقی یا شمارهٔ ردیف حذف شده است.')
        if len(risk)>1:alerts.append('ترکیب موارد باقی‌مانده مثل مکان، تاریخ، مبلغ یا هویت ممکن است به شناسایی فرد کمک کند.')
        if writer=='fallback':alerts.append('قالب اصلی قابل بازسازی نبود. نسخهٔ متنی Word ساخته شد.')
        if warns:alerts.append('بعضی اجزای ورودی در خروجی بازسازی نشده‌اند. متن را با اصل تطبیق دهید.')
        self.word=data
        return {'marks':marks,'draft':draft,'report':report,'warning':'\n'.join(alerts)}



class Workspace:
    def __init__(self):
        self.session=None
        self.ready=None

    def clear(self):
        self.session=None
        self.ready=None

    def start(self,data,extension,mode,options,demo=False,notify=None):
        if mode not in available():raise InputError('mode')
        doc=StudioReview(data,extension,mode,demo,notify)
        result=doc.configure(options,True)
        self.session=doc
        self.ready=None
        return result

    def update(self,operation,msg):
        if self.session is None or not isinstance(msg,dict):raise InputError('stale')
        doc=self.session
        doc.guard(msg)
        if operation=='configure':
            self.ready=None
            return doc.configure(msg)
        if operation=='finish':
            self.ready=None
            # Studio exports always use the same marker shown in the reader.
            # Preserve the engine's alternate modes for standalone research tests.
            result=doc.finish({**msg,'blank':False,'linked':False})
            result['ticket']=secrets.token_hex(16)
            self.ready=(result['ticket'],doc.word)
            doc.word=None
            return result
        if operation=='word':
            if not self.ready or self.ready[0]!=msg.get('ticket'):raise InputError('stale')
            return self.ready[1]
        if operation=='discard':
            if self.ready and msg.get('ticket')==self.ready[0]:self.ready=None
            return {}
        raise ValueError('Bad request')
