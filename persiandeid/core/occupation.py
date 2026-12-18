"""Bounded occupation and employer descriptions for Persian form cells.

A plain occupational phrase, an unnamed type of employer, and a possible
employer name are distinct. A general prefix alone never clears the suffix.
All offsets are original Python string offsets. No employer names are stored.
"""
import re
from dataclasses import dataclass
from persiandeid.core.context08 import compact, pretty, ORG_END, ORG_TAIL
from persiandeid.core.identity_sections import FORMAT_AS_SPACE

_OCCUPATIONS = {compact(x) for x in (
    'مدیر','مدیرعامل','مدیر شرکت','مدیر کل','مدیر اجرایی','سازنده','پیمانکار',
    'پیمانکار ساختمان','مدیر پروژه','سازنده ساختمان','مهندس ساختمان','کارشناس رسمی',
    'وکیل دادگستری','وکیل پایه یک دادگستری','مهندس','کارمند','کارگر','کارمند دولت',
    'شغل آزاد','شاغل','آزاد','بیکار','بازنشسته','تاجر','فروشنده','راننده',
    'معلم','دانشجو','دانش آموز','خانه دار','محصل','حسابدار','دندانپزشک','خبرنگار',
    'پزشک','صاحب امضا','رئیس هیئت مدیره','عضو هیئت مدیره','تبعه ایرانی')}
_PART=r'(?:سازنده|پیمانکار|مالک|مدیرعامل|مدیر|رئیس(?:هیئت|هیات)مدیره|عضو(?:هیئت|هیات)مدیره)'
_JOB_PHRASE=re.compile(_PART+r'(?:و'+_PART+r'){1,3}')
_LABEL=re.compile(r'^\s*(?:شغل|عنوان\s+شغلی|سمت)\s*[:：\-]\s*')
_EDGE=' \t.،,؛;:-–'
_TAGS={'شرکت':'company','گروه':'group','مؤسسه':'institute','موسسه':'institute',
       'سازمان':'organization','بانک':'bank','کارخانه':'factory','تعاونی':'cooperative',
       'بنیاد':'foundation','انجمن':'association','دانشگاه':'university','بیمه':'insurance'}
_HEAD=re.compile(r'(?<!\w)('+'|'.join(_TAGS)+r')(?!\w)')
# Full phrases only. Never infer that everything after "company" is generic.
_BUSINESS={'خصوصی','دولتی','ساختمانی','عمرانی','پیمانکاری','تولیدی','صنعتی',
           'بازرگانی','خدماتی','تولیدیوصنعتی','تولیدیوبازرگانی','ساختمانیوعمرانی',
           'عمرانیوساختمانی','ساختمانیوپیمانکاری','پیمانکاریوساختمانی',
           'فنیومهندسی','خصوصیساختمانی','ساختمانیخصوصی','مهندسیمشاور'}
_GENERIC={
    'company':_BUSINESS|{'سهامیخاص','سهامیعام','سهامی','بامسئولیتمحدود','بامسؤولیتمحدود','تعاونی','تعاونیمسکن','خصوصیمذکور'},
    'group':{'ساختمانی','عمرانی','صنعتی','فنیومهندسی','تولیدی','پیمانکاری'},
    'institute':{'خصوصی','آموزشی','غیرانتفاعی','خیریه','حقوقی'},
    'organization':{'دولتی','غیردولتی','مردمنهاد'},
    'bank':{'خصوصی','دولتی'},'factory':{'تولیدی','صنعتی'},
    'cooperative':{'مسکن','مصرف'},'university':{'دولتی','غیرانتفاعی'}}
_REFERENCE={'مذکور','فوق','یادشده','نامبرده','مربوطه','مزبور','متبوع','متبوعخود','طرفقرارداد','خود','متبوعوی','موردنظر'}
_FIELD=re.compile(r'(?<!\w)(?:شماره\s*(?:ثبت|ملی|تماس)|تلفن|همراه|موبایل|کد\s*(?:ملی|پستی)|نشانی|آدرس|شناسه\s*ملی|شماره\s*حساب|به\s*نمایندگی|مدیر\s*عامل|آقای|خانم)(?!\w)|[،؛;|\n\d]')
_QUOTED=re.compile(r'\s*(?:«[^»\n]+»|"[^"\n]+"|“[^”\n]+”)')
@dataclass(frozen=True)
class Job:
    category:str
    prefix_end:int
    trigger:str=''
    org_end:int=0

def title_only(value):
    if len(value)>92:return False
    k=compact(value).strip('.،؛:-()[]')
    return k in _OCCUPATIONS or bool(_JOB_PHRASE.fullmatch(k))

def describe(value):
    """Classify a short, complete line. Unknown details remain subject to review."""
    if not value or len(value)>240:return None
    t=pretty(value).translate(FORMAT_AS_SPACE)
    start=_LABEL.match(t)
    off=start.end() if start else 0
    if title_only(t[off:]):return Job('title',len(value))
    head=_HEAD.search(t,off)
    if not head:return None
    before=t[off:head.start()].strip(_EDGE)
    if not title_only(before):return None
    kind=_TAGS[head[1]]
    tail=t[head.end():].strip(_EDGE)
    key=compact(tail)
    if not key or key in _GENERIC.get(kind,()) or key in _REFERENCE:
        return Job('generic',head.start(),kind)
    # Punctuation, numbers and later fields belong to independent detectors.
    # An unrecognised continuation is never protected as a generic job.
    stop=_FIELD.search(t,head.end())
    end=stop.start() if stop else len(t)
    quote=_QUOTED.match(t,head.end())
    if quote and quote.end()<=end:
        end=quote.end()
    else:
        for pattern in (ORG_END, ORG_TAIL):
            boundary=pattern.search(t,head.end()+1,end)
            if boundary:end=boundary.start()
    while end>head.end() and t[end-1] in _EDGE:end-=1
    remainder=t[head.end():end].strip(_EDGE)
    if not remainder or not re.search(r'[a-zA-Zآ-ی]',remainder):
        return Job('other_field',head.start(),kind)
    if stop and end<=stop.start() and compact(remainder) in _GENERIC.get(kind,set()) | _REFERENCE:
        return Job('descriptor_and_field',head.start(),kind,end)
    if re.match(r'^(?:در|از|به|را|توسط|با)\s+',remainder):
        return Job('other_field',head.start(),kind)
    return Job('possible_employer',head.start(),kind,end)

def occupation(value):
    result=describe(value)
    return bool(result and result.category in ('title','generic'))
