"""One interpretation of DOCX column titles for both detection passes.

Coordinates come from the parser. No fixed row number, column number, literal
person, or pairing of two unequal lists is used by this module.
"""
from dataclasses import dataclass
from collections import Counter
from bisect import bisect_right

from persiandeid.core.context08 import compact, pretty, Signal
from persiandeid.core.identity_sections import heading, parse_person, BULLET, NAMES

from persiandeid.core.occupation import occupation, describe, _JOB_PHRASE

@dataclass(frozen=True)
class Cell:
    header:str=''
    effective:str=''
    cause:str=''
    adjacent:bool=False
    job:bool=False

class TableContext:
    def __init__(self):
        self.cells={}
        self.counts=Counter()
        self.jobs=[]
        self.employers=[]
        self.descriptors=[]
        self._starts=[]
        self.interrupted=set()

    def role_columns(self,entries):
        """Anchor a *single* adjacent cell using physical grid spans.
        A recognisable occupation after the parallel lists can disambiguate
        competing old captions. It can never by itself introduce a person.
        """
        result={}
        for i,(c,key,parts,text) in enumerate(entries):
            if (key!='role' and heading(text)!='role') or i+2>=len(entries):continue
            left,mid=entries[i+1:i+3]
            if (c['col']+c['span']!=left[0]['col'] or
                left[0]['col']+left[0]['span']!=mid[0]['col']):continue
            if left[1] or mid[1] or len(left[2])<2 or not mid[2]:continue
            if any(heading(t) for _,t in left[2]):continue
            numbered=sum(bool(BULLET.match(pretty(t))) for _,t in left[2])
            name_like=sum(bool(parse_person(t)) and not occupation(t) for _,t in left[2])
            if numbered<2 and name_like<2:continue
            if i+3<len(entries):
                following=entries[i+3]
                job=(following[0]['col']==mid[0]['col']+mid[0]['span'] and
                     bool(following[2]) and all(occupation(t) for _,t in following[2]))
            else:job=False
            plausible=sum(bool(parse_person(t)) and not occupation(t) for _,t in mid[2])
            if not plausible:continue
            # A missing list entry is common. We never zip the two columns.
            result[i+2]=bool(job and len(mid[2])>=2)
        return result

    def resolve(self,tid,ri,entries,headers):
        """Build cell decisions once. Keep header state local to this table."""
        keys=[e[1] for e in entries]
        if 'section' in keys:
            self.interrupted.discard(tid)
            headers.clear()
            return False
        titles=[k for k in keys if k and k not in ('role','row','other','section')]
        data=any(v and not k for c,k,vs,v in entries)
        # A label followed by its value, e.g. a merged address line after a
        # party, temporarily interrupts the grid. Keep compatible name columns.
        side_label=(len(entries)==2 and keys[0] in ('address','incident','phone','national','postal','email') and
                    not keys[1] and (entries[1][0]['span']>1 or data))
        if side_label and headers:
            self.interrupted.add(tid)
            self.counts['interrupted_bands']+=1
        is_title=bool(titles and not side_label and (not data or
                        ('role' not in keys and len(titles)>=2 and len(titles)>=len(keys)-1)))
        if is_title:
            self.interrupted.discard(tid)
            if len(titles)>1:headers.clear()
            for c,k,vs,v in entries:
                if k and k not in ('role','section'):
                    for col in range(c['col'],c['col']+c['span']):headers[col]=k
            return True
        adjacent=self.role_columns(entries)
        has_role=any(k=='role' or heading(text)=='role' for _,k,_,text in entries)
        for i,(c,k,parts,val) in enumerate(entries):
            if k or not parts:continue
            col=c['col']
            fields={headers[j] for j in range(col,col+c['span']) if j in headers}
            named=fields-{'other'}
            prior=next(iter(named)) if len(named)==1 else ('person' if named and named<={'first','family','person'}
                         else 'mixed' if named else 'other' if fields else '')
            active=prior
            reason='column' if prior else 'none'
            if i and keys[i-1] not in ('','role','row','other','section'):
                active=keys[i-1]
                reason='inline'
            elif i and (keys[i-1]=='role' or heading(entries[i-1][3])=='role') and not active:
                active='role'
                reason='role'
            elif not active and not i and i+1<len(keys) and keys[i+1] not in ('role','other','section','row',''):
                active=keys[i+1]
                reason='reversed'
            # Never erase an ordinary occupation through an old address column.
            # A labelled surname such as «آزاد» remains governed by its label.
            job_details=[(at,t,describe(t)) for at,t in parts] if has_role or active=='other' else []
            is_job=(bool(job_details) and all(j and j.category in ('title','generic') for _,t,j in job_details)
                    and (active not in NAMES or any(_JOB_PHRASE.fullmatch(compact(t)) for _,t in parts)))
            if is_job:
                active='other'
                reason='occupation'
                self.counts['occupation_cells']+=1
            elif job_details and all(j and j.category in ('possible_employer','generic','title','descriptor_and_field') for _,t,j in job_details):
                # Stop stale headings from consuming the occupation with the company.
                active='other'
                reason='mixed_job'
            if is_job or reason=='mixed_job':
                for at,t,j in job_details:
                    if j.category=='title':
                        self.jobs.append((at,at+len(t)))
                        continue
                    self.jobs.append((at,at+j.prefix_end))
                    if j.category in ('generic','descriptor_and_field'):
                        self.descriptors.append((at+j.prefix_end,at+(j.org_end or len(t))))
                        self.counts['generic_employers']+=1
                    elif j.category=='possible_employer':
                        self.employers.append(Signal(at+j.prefix_end,at+j.org_end,'org','employer_review',116,True,source='context'))
                        self.counts['employer_reviews']+=1
            elif i in adjacent and (adjacent[i] or tid in self.interrupted) and active not in NAMES and reason!='inline':
                if active:self.counts['conflicting_titles']+=1
                active=''
                reason='parallel_lists'
            elif i+1 in adjacent and (adjacent[i+1] or tid in self.interrupted) and active not in NAMES and reason!='inline':
                active='role'
                reason='role_list'
            bridge=i in adjacent and (not active or active in NAMES)
            if bridge:self.counts['parallel_cells']+=1
            self.cells[tid,ri,col]=Cell(prior,active,reason,bridge,is_job)
        if has_role:self.interrupted.discard(tid)
        return False

    def seal(self):
        self.jobs.sort()
        self._starts=[a for a,b in self.jobs]
        self.descriptors.sort()
        self._descriptor_starts=[a for a,b in self.descriptors]

    def unrelated_job(self,s):
        # A separate high-confidence identity or explicit label is never
        # vetoed by the weak descriptor rule.
        if self.descriptors and s.source=='context' and s.rule in ('org_context','name_context') and s.review:
            j=bisect_right(self._descriptor_starts,s.a)-1
            if j>=0 and s.b<=self.descriptors[j][1]:return True
        if not self._starts or s.field not in ('address','person','org'):return False
        i=bisect_right(self._starts,s.a)-1
        return i>=0 and s.b<=self.jobs[i][1]
