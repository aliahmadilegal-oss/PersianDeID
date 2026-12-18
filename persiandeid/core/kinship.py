"""Recognize two separate personal-name spans around the Persian filiation cue.

No vocabulary of specific persons. Offsets refer to source characters. A
nearby party label can strengthen a short form value, not arbitrary prose.
"""
import re
from collections import Counter
from persiandeid.core.context08 import (Signal, compact, pretty, strip, PREFIX, ROLE, person_end,
                       ORG, ROLES)
from persiandeid.core.identity_sections import (FORMAT_AS_SPACE, heading, line_items, parse_person,
                               repeated_phrases, BULLET)
from persiandeid.core.intake import InputError

CUE=re.compile(r'(?<!\w)فرزندِ?(?!\w)')
OPEN=re.compile(r'[ \t،,:：=\-–«"(]*')
END_LABEL=re.compile(r'^(?:خواهان|خوانده|متهم|شاکی|وکیل|شاهد|محکوم\s*(?:له|علیه)|مشتکی\s*عنه|نام\s*و\s*نام\s*خانوادگی)(?:\s*ردیف\s*\d+)?[\s:：=-]+')
NON_NAMES=set('''حضانت ملاقات نفقه سرپرستی تربیت تولد حضانتش والدین والد فوت حضانت‌داری سکونت تکفل
مالی نگهداری حمایت مخارج حضانت‌فرزند حق لازم هزینه هزینه‌های وضعیت فرزندان مشترک مشترکشان مشترکمان صغیر صغیره
کودک کودکانه بیمار قانونی شرایط تنها ذکور اناث پسر دختر حضانت‌نامه رابطه ثبت صدور الزام سند
اعسار تقسیط استشهادیه تمایل نیاز امور حقوق حقوقی مسئولیت بهای پرداخت رسیدگی فرزندخوانده تحت
تعیین تأمین تامین اثبات رضایت حضانت‌طفل مصلحت طفل حضانت‌کودک متولد رسید تعهد درآمد ماهانه ممنوعیت خروج
عدم پدر مادر حضور خانواده بالغ نابالغ دوم سوم اول دیگر تنها طرفین زوجه زوج طفل مزبور والدین ایشان خویش'''.split())
NON_NAMES={compact(w) for w in NON_NAMES}
CLIPPED=re.compile(r'^(?:\s*(?:[.·…_\-ـ]+|نامشخص|مجهول|نامعلوم)\s*)?$')

def value_span(raw,a,b):
    # A name must occupy the whole bounded phrase. Skip the list number,
    # honorific and quotation marks, preserving them in every output.
    part=raw[a:b]
    parsed=parse_person(part)
    if not parsed:return None
    x,y,_,_,tokens=parsed
    if any(w in NON_NAMES for w in tokens):return None
    return a+x,a+y,tokens

def split_value(raw,match,t,anchored):
    """Return left, right and confidence using same-length folded text."""
    end=match.start()
    # Do not fish for a pair of words at the end of a long sentence.
    if end>150:return None
    start,_=strip(t,0,end)
    bullet=BULLET.match(t[start:end])
    if bullet:start+=bullet.end()
    explicit=END_LABEL.match(t[start:end])
    if explicit:
        start+=explicit.end()
        anchored=True
    else:
        role=ROLE.match(t,start,end)
        if role:
            key=compact(role['who'])
            if key in {'فرزند','نامپدر','ناممادر'}:return None
            # All known captions stay outside the name. A narrative role
            # such as a payee is not itself a strong identity heading.
            start=role.end()
            if key in ROLES|{'اینجانب','بهطرفیت','بهوکالتاز','بهنمایندگیاز','محکومعلیه','محکومله'}:
                anchored=True
    start,end=strip(t,start,end)
    if start>=end or end-start>96 or ORG.match(t,start,end):return None
    left=value_span(raw,start,end)
    if not left or not 2<=len(left[2])<=5:return None
    pos=OPEN.match(t,match.end()).end()
    title=PREFIX.match(t,pos)
    if title:pos=title.end()
    pos=OPEN.match(t,pos).end()
    if pos>=len(t) or CLIPPED.fullmatch(t[pos:]):
        return (left,None,False) if anchored else None
    z=person_end(t,pos,min(len(t),pos+85),5)
    if z<len(t) and t[z].isalpha():return None
    if z<=pos:return None
    right=value_span(raw,pos,z)
    if not right or len(right[2])>4:return None
    # In a short form with an actual party caption and a clean parent field
    # both identities are strong. Weak and unlabelled pairs require a decision.
    confident=bool(anchored and len(left[2])<=4 and len(right[2])<=3)
    return left,right,confident

def scan(blocks,pieces,starts,signals,text,grid):
    if 'فرزند' not in text:return [],{}
    out=[]
    stats=Counter()
    occupied={(s.a,s.b) for s in signals if s.field=='person'}
    known=set()
    prev=None
    for zone,coord,origin,raw,edited in line_items(blocks,pieces,starts):
        if not raw:
            if prev:
                prev=(*prev[:2],prev[2]+1) if not prev[2] else None
            continue
        if 'فرزند' not in raw:
            prev=(zone,coord,0) if not edited and heading(raw) in ('role','person','first') else None
            continue
        r,c,w=coord
        near=False
        if prev and prev[0]==zone:
            rr,cc,ww=prev[1]
            near=(r==rr and cc<=c<=cc+ww+prev[2]) or (r==rr+1 and cc<=c<cc+ww)
        prev=None
        cell=grid.cells.get((zone[1],r,c)) if r else None
        if cell and cell.effective in ('role','person','first','family'):near=True
        if cell and cell.effective not in ('','role','person','first','family'):near=False
        t=pretty(raw).translate(FORMAT_AS_SPACE)
        match=CUE.search(t,0,162)
        if not match:continue
        parsed=split_value(raw,match,t,near)
        if not parsed:continue
        left,right,sure=parsed
        stats['kinship_pairs' if right else 'kinship_partial']+=1
        for item,rule in ((left,'kin_party'),(right,'kin_parent')):
            if not item:continue
            x,y,tokens=item
            a,b=origin+x,origin+y
            if (a,b) not in occupied or sure:
                out.append(Signal(a,b,'person',rule if sure else rule+'_review',
                                  113 if sure else 85,not sure,source='identity'))
                occupied.add((a,b))
                stats[rule]+=1
            if rule=='kin_party' and right and len(''.join(tokens))>=6:known.add(''.join(tokens))
        if len(out)>20000:raise InputError('large')
    for s in repeated_phrases(text,known,occupied):
        out.append(s)
        stats['kinship_repeats']+=1
        if len(out)>20000:raise InputError('large')
    return out,dict(stats)
