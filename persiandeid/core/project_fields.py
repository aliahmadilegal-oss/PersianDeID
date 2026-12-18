"""Split adjacent employer and project names, preserving their labels.

Only explicit cues can open a review. All positions are Unicode code points
in the source line. Never guess a fixed word count or infer a registered name.
"""
from bisect import bisect_right
from dataclasses import dataclass, replace
import re
from persiandeid.core.context08 import pretty,compact,Signal,strip
from persiandeid.core.identity_sections import FORMAT_AS_SPACE

COMPANY=re.compile(r'(?<!\w)(?:شرکت|مؤسسه|موسسه|گروه|تعاونی|سازمان|بنیاد|کارخانه)(?!\w)')
PROJECT=re.compile(r'(?<!\w)(?:پروژه(?:ٔ|‌ی)?|پروژۀ)(?!\w)')
NAMED=re.compile(r'(?<!\w)(?:(?:نام|عنوان)\s+پروژه(?:ٔ)?\s*[:：=\-]?\s*|پروژه\s*[:：=]\s*)')
STOP=re.compile(r'[,،؛;|\n.!؟]|(?<!\w)(?:و\s+(?:شرکت|گروه|پروژه|مؤسسه|موسسه|تعاونی|نام\s+پروژه)|به\s+(?:آدرس|شماره|نشانی|مبلغ|نمایندگی|موجب)|وکیل|نماینده|متعهد|موظف|مطالبه|درخواست|پرداخت|مقیم|بوده|می\s+باشد|خواهد|وفق|حسب|شماره(?:\s*تماس)?|تماس|موبایل|تلفن|نشانی|اقامتگاه|آدرس|کد\s*(?:ملی|پستی)|شناسه\s*ملی|به\s*شماره|دارای|مبلغ|واقع|مطابق|به\s*نشانی|به\s*مبلغ|به\s*نمایندگی|مدیر\s*عامل|کلاسه|پلاک|است|هستند|بود|توسط|مکلف|را|در|طبق|از|موضوع|بابت|فرزند|خواهان|خوانده|به\s*استناد|مورخ|تاریخ|ماده|با\s*قرارداد|می\s*باشد|تقاضا|امضا)(?!\w)|(?<!\d)\d{7,}(?!\d)')
PRE_END=re.compile(r'(?:\s+(?:در|برای|مجری|پیمانکار|سازنده|مالک|مدیر|بابت|مربوط\s+به|به\s+عنوان|با\s+نام|به\s+نام|به\s+عنوان\s+مجری)|\s+نام|\s+عنوان)$')
EDGE=' \t\r:：=,،؛;|.\u200f\u200e\u200b\u2060–—-'
PAIRS={'«':'»','"':'"','“':'”','(' : ')','[':']'}
MISSING={'نامشخص','نامعلوم','مذکور','مزبور','فوق','یادشده','موضوعقرارداد','نامبرده','مربوطه','درحالاجرا','نام','شماره','پروژه','شرکت','اجرایی','متوقفشده'}
def outside_quotes(t):
    return not(t.count('«')>t.count('»') or t.count('“')>t.count('”') or t.count('"')%2)

def trim(t,a,b):
    while a<b and (t[a].isspace() or t[a] in EDGE):a+=1
    while b>a and (t[b-1].isspace() or t[b-1] in EDGE):b-=1
    return a,b

def name(t,a,b):
    a,b=trim(t,a,b)
    if a>=b:return None
    if t[a] in PAIRS and b>a+1 and t[b-1]==PAIRS[t[a]]:
        a,b=trim(t,a+1,b-1)
    if b<=a or b-a>100 or len(t[a:b].split())>10:return None
    if not re.search(r'[آ-یa-zA-Z]',t[a:b]) or compact(t[a:b]) in MISSING:return None
    if re.search(r'\d{7,}|[@\n]',t[a:b]):return None
    return (a,b)

@dataclass(frozen=True)
class Group:
    a:int
    b:int
    org:tuple|None
    project:tuple|None
    compound:bool

def group_at(line,base=0,edited=False):
    """Recognise a labelled pair or an explicit stand-alone project field."""
    if not line or len(line)>5000:return
    t=pretty(line).translate(FORMAT_AS_SPACE)
    if 'پروژ' not in t:return
    def erased(value):
        return edited and not value.strip(EDGE+'«»"“”[]()')
    last=0
    for m in PROJECT.finditer(t):
        if m.start()<last:continue
        pos=m.start()
        p=m.end()
        if t.startswith(' ی ',p):p+=2
        elif line[p:p+1]=='‌' and line[p+1:p+2].isalpha():continue
        stop=STOP.search(t,p,min(len(t),p+115))
        end=stop.start() if stop else min(len(t),p+115)
        a,b=trim(t,p,end)
        if a<b and t[a] in PAIRS:
            q=t.find(PAIRS[t[a]],a+1,min(len(t),p+115))
            if q>=0:end=q+1
        project=name(t,p,end)
        if end<len(t) and not stop and end==p+115:continue
        # A cue quoted inside an employer's own name is not a field delimiter.
        left=max(last,pos-128)
        heads=list(COMPANY.finditer(t,left,pos))
        org=None
        comp=False
        if heads:
            head=heads[-1]
            before=t[head.end():pos]
            if not outside_quotes(before):continue
            u,v=trim(t,head.end(),pos)
            glue=PRE_END.search(t,head.end(),v)
            if glue:v=glue.start()
            u,v=trim(t,u,v)
            # Do not let an earlier unrelated sentence become the company.
            if not STOP.search(t,u,v) and not re.search(r'[:：]',t[u:v]):
                org=name(t,u,v)
                comp=bool(org or erased(t[u:v]))
        if not comp:
            label=NAMED.search(t,max(last,pos-14),min(len(t),p+8))
            if not label or not label.start()<=pos<label.end() or not project:continue
        if not project and not erased(t[a:b]):continue
        def absolute(span):return (base+span[0],base+span[1]) if span else None
        yield Group(base+(head.start() if comp else pos),base+end,absolute(org),absolute(project),comp)
        last=end

def apply(groups,signals,text):
    """Replace coarse spans, never their numeric, legal or address neighbours."""
    if not groups:return signals,0
    starts=[g.a for g in groups]
    merged=[]
    def append_tail(s,left,right):
        # Old company proposals sometimes include the caption of the next
        # phone/address field. A label alone is not a second company name.
        a,b=strip(text,left,right)
        if a>=b:return
        value=pretty(text[a:b]).strip()
        if not re.search(r'\w',value) or STOP.fullmatch(value):return
        if compact(value) in {'و','برای','به','در','مجری','نام','عنوان','وکیلخوانده','وکیلخواهان'}:return
        merged.append(replace(s,a=a,b=b,review=True,rule='overlap'))
    for s in signals:
        if s.field not in ('person','org','project'):
            merged.append(s)
            continue
        i=max(0,bisect_right(starts,s.a)-1)
        # A long contextual candidate can cross a delimiter or a second
        # compound. Keep any meaningful, unclassified remainder for review.
        cursor=s.a
        while i<len(groups) and groups[i].a<s.b:
            g=groups[i]
            i+=1
            if g.b<=cursor or (not g.compound and s.field=='org'):continue
            if cursor<g.a:append_tail(s,cursor,g.a)
            cursor=max(cursor,g.b)
        if cursor==s.a:
            merged.append(s)
        elif cursor<s.b:
            append_tail(s,cursor,s.b)
    n=0
    for g in groups:
        for span,k,rule in ((g.org,'org','company_component'),(g.project,'project','project_component')):
            if not span:continue
            merged.append(Signal(*span,k,rule,132,True,source='context'))
            n+=1
    return merged,n
