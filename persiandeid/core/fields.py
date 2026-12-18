"""A reusable, GUI-independent PersianDeID review. All offsets index the extracted text."""
from __future__ import annotations
from bisect import bisect_right
from collections import Counter
from dataclasses import dataclass, replace
from pathlib import Path
import re

from persiandeid.studio.session import (ROOT, MAX_FILE, Studio, models_path, InputError, ingest_bytes,
                          analyze_document)
from persiandeid.core.patterns import DIGITS
from persiandeid.core.repeat_check import repeated_count

FIELDS = {
    'phone':'شماره تماس (همراه و ثابت)',
    'national':'کد ملی',
    'person':'نام اشخاص و طرفین',
    'email':'ایمیل',
    'address':'نشانی و مکان',
    'postal':'کد پستی',
    'case':'شماره پرونده',
    'judgment':'شماره دادنامه',
    'archive':'شماره بایگانی',
    'card':'شماره کارت بانکی',
    'account':'شماره حساب',
    'iban':'شماره شبا',
    'birth':'شماره شناسنامه',
    'org':'نام سازمان و شرکت',
    'project':'نام پروژه',
    'orgid':'شناسه ملی و شماره ثبت',
    'plate':'پلاک خودرو',
    'property':'پلاک ثبتی',
    'unknown':'شماره‌های بلند نامشخص',
    'date':'تاریخ',
    'amount':'مبلغ',
    'law':'شماره ماده قانونی',
}
NUMBERS='numbers'
OTHER={NUMBERS:'همهٔ اعداد', 'manual':'انتخاب دستی'}
LABELS={**FIELDS,**OTHER}
NUMBER_IDS=set(FIELDS)-{'law','amount','date','person','org','project','email','address'}
PRESETS={'phone':{'phone'},'words':{'person','org','project','address'}, 'id':NUMBER_IDS, 'all':set(FIELDS), 'none':set(), 'digits':{NUMBERS}}
MAP={
    'MOBILE':'phone','PHONE':'phone','NATIONAL_ID':'national','POSTAL_CODE':'postal',
    'PERSON':'person','PARTY_NAME':'person','EMAIL':'email','LOCATION':'address',
    'CASE_ID':'case','JUDGMENT_ID':'judgment','ARCHIVE_ID':'archive',
    'BANK_CARD':'card','BANK_ACCOUNT':'account','IBAN':'iban','BIRTH_CERTIFICATE_ID':'birth',
    'ORGANIZATION':'org','ORGANIZATION_ID':'orgid','REGISTRATION_ID':'orgid',
    'VEHICLE_PLATE':'plate','PROPERTY_REGISTRATION':'property','UNKNOWN_NUMBER':'unknown',
    'REVIEW_DATE':'date','PRESERVE_AMOUNT':'amount','PRESERVE_LAW_ARTICLE':'law',
}
MAX_HITS=15000
MESSAGE={
    'unsupported_hidden':'قالب پیش‌فرض شامل متن پنهان است. ابتدا یک نسخهٔ پاک از متن قابل‌مشاهده تهیه کنید.',
    'large':'سند بیش از حد بزرگ است. آن را در چند بخش باز کنید.',
    'no_text':'متن قابل استخراج پیدا نشد. اسکن و تصویر پشتیبانی نمی‌شوند.',
    'encrypted PDF':'نسخهٔ بدون رمز PDF را باز کنید.',
    'TXT must use UTF-8':'فایل متنی را با کدگذاری UTF-8 ذخیره کنید.',
    'invalid or unsupported DOCX':'فایل Word خوانده نشد. نسخهٔ سالم با پسوند DOCX را باز کنید.',
    'invalid or unsupported PDF':'فایل PDF خوانده نشد.',
    'unsupported input':'فایل TXT، DOCX یا PDF متنی انتخاب کنید.',
    'same':'برای حفظ سند اصلی، نام یا مسیر دیگری انتخاب کنید.',
    'exists':'این نام قبلاً استفاده شده است. نام تازه‌ای انتخاب کنید.',
    'control':'متن شامل نویسه‌های کنترلی نامعتبر است. فایل متنی سالم وارد کنید.',
    'no_match':'چیزی برای حذف انتخاب نشده است. فیلدها یا متن را بررسی کنید.',
    'format':'خروجی باید TXT یا DOCX باشد.',
    'overlap':'انتخاب دستی را بیرون از موارد انتخاب‌شده انجام دهید یا خود مورد را برگردانید.',
    'range':'یک عبارت از متن اصلی را انتخاب کنید.',
}
def error_message(e):
    if isinstance(e,InputError): return MESSAGE.get(str(e),'سند قابل پردازش نیست.')
    if isinstance(e,OSError): return 'دسترسی به فایل ممکن نیست. مسیر و مجوز پوشه را بررسی کنید.'
    return 'پردازش انجام نشد. فایل، مدل انتخابی و نصب برنامه را بررسی کنید.'

@dataclass(frozen=True,order=True)
class Hit:
    a:int
    b:int
    field:str

@dataclass(frozen=True)
class View:
    text:str
    regions:tuple[Hit,...]
    source:tuple[Hit,...]
    masked:bool=False

# Keep distinct fields distinct even when an optional NER model spans a neighbouring ID.
def field_candidates(block, groups):
    s=block['normalized_text'].translate(DIGITS)
    offsets=block['normalized_to_raw']
    for group in groups:
        a,b=group['raw_span']
        evidence=group['evidence']
        labels=[]; typed=[]; shapes=[]
        for e in evidence:
            if e['engine']=='regex':
                if e['basis']=='surface_label': labels.extend(e['types'])
                elif len(e['types'])==1: typed.extend(e['types'])
                elif e['rule']=='R06': shapes.append('BANK_CARD')
                else: shapes.append('UNKNOWN_NUMBER')
            elif e['engine'] in ('legal_context','ner'): typed.append(e['type'])
        kind=next(iter(labels or typed or shapes),None)
        if kind in MAP:
            priority=100 if labels else (80 if kind in ('MOBILE','PHONE','EMAIL','IBAN') else 50 if typed else 20)
            yield priority,Hit(a,b,MAP[kind])
    for key,pattern in EXTRA:
        for m in pattern.finditer(s):
            a,b=m.span('v')
            if a>=b: continue
            yield (45 if key=='address' else 105 if key in ('case','judgment','account','iban') else 92), Hit(offsets[a][0],offsets[b-1][1],key)
    # Do not automatically infer a national ID or postal code from ten digits.
    for m in re.finditer(r'(?<![0-9])[0-9]{7,}(?![0-9])',s):
        a,b=m.span()
        yield 5,Hit(offsets[a][0],offsets[b-1][1],'unknown')

def labelled(label,body):
    return re.compile(r'(?<!\w)(?:'+label+r')(?!\w)[ \t\u200c:：=\-]*(?P<v>'+body+r')(?![0-9])')
EXTRA=[
    ('case',labelled(r'(?:شماره|کلاسه)[ \u200c]*پرونده|کلاسه',r'[0-9]{2,25}(?:[-/][0-9]{1,20}){0,4}')),
    ('judgment',labelled(r'شماره[ \u200c]*(?:دادنامه|رأی|رای)',r'[0-9]{1,24}(?:[-/][0-9]{1,20}){0,4}')),
    ('archive',labelled(r'(?:شماره[ \u200c]*)?بایگانی',r'[0-9]{2,18}')),
    ('account',labelled(r'(?:شماره[ \u200c]*)?حساب(?: بانکی)?',r'[0-9]{2,24}(?:[./\-][0-9]{1,15}){0,5}')),
    ('national',labelled(r'(?:کد|شماره)[ \u200c]*ملی',r'[0-9]{3}[ \-]?[0-9]{6}[ \-]?[0-9]')),
    ('postal',labelled(r'کد[ \u200c]*پستی',r'[0-9]{5}[ \-]?[0-9]{5}')),
    ('orgid',labelled(r'شماره[ \u200c]*ثبت',r'[0-9]{2,12}')),
    ('card',labelled(r'(?:شماره[ \u200c]*)?کارت(?: بانکی)?',r'[0-9]{4}(?:[ -]?[0-9]{4}){3}')),
    ('iban',labelled(r'(?:شماره[ \u200c]*)?شبا',r'(?:(?:IR|ir)[ \-]*)?[0-9](?:[ \-]*[0-9]){23}')),
    ('date',re.compile(r'(?<![0-9])(?P<v>(?:1[34][0-9]{2}|20[0-9]{2}|19[0-9]{2})[./-][01]?[0-9][./-][0-3]?[0-9])(?![0-9])')),
    ('amount',re.compile(r'(?<![0-9])(?P<v>[0-9]+(?:[٬٫.,،][0-9]+)*)(?= *(?:(?:هزار|میلیون|میلیارد) *)?(?:تومان|ریال)(?!\w))')),
    ('address',re.compile(r'(?<!\w)(?:نشانی|آدرس|اقامتگاه)(?: (?:خواهان|خوانده|پستی|منزل|محل کار))? *[:：] *(?P<v>[^\r\n|؛;]{1,250}?)(?= *(?:[،,]? *(?:کد[ \u200c]*پستی|شماره|تلفن|همراه|موبایل|ایمیل|کد ملی|پست الکترونیکی|خواهان|خوانده|تاریخ|مبلغ|ماده)(?!\w)|[\r\n|؛;]|$))')),
]
# Whole-number mode also covers short digits and numbers inside ordinary text.
ALL_DIGITS=re.compile(r'\d+(?:[./٬٫,\-]\d+)*')
def _resolve(candidates):
    """Prefer explicit fields over generic shapes. Intervals never expand by merging."""
    occupied=[]; ends=[]
    for priority,hit in sorted(candidates,key=lambda pair:(-pair[0],pair[1].a,-pair[1].b)):
        i=bisect_right(ends,hit.a)
        if i<len(occupied) and occupied[i].a<hit.b: continue
        occupied.insert(i,hit); ends.insert(i,hit.b)
    return occupied

def _canonical(text):
    return text.replace('\r\n','\n').replace('\r','\n').replace('\u2028','\n').replace('\u2029','\n')

def get_document(data,ext):
    if len(data)>MAX_FILE: raise InputError('large')
    doc=ingest_bytes(data,ext)
    if 'no_text' in doc['warnings']: raise InputError('no_text')
    for b in doc['blocks']:
        if '\x00' in b['raw_text']: raise InputError('control')
    return doc

def find(doc,mode):
    report=analyze_document(doc,models_path(),mode,details=True)
    txt=[]; hits=[]; start=0
    for block,row in zip(doc['blocks'],report['private_evidence_blocks']):
        raw=block['raw_text']
        offered=list(field_candidates(block,row['groups']))
        if 'پروژ' in raw:
            from persiandeid.core.project_fields import group_at
            line_start=0
            for line in raw.split('\n'):
                for group in group_at(line,line_start):
                    for span,field in ((group.org,'org'),(group.project,'project')):
                        if span:offered.append((125,Hit(*span,field)))
                line_start+=len(line)+1
        matched=_resolve(offered)
        # Qt normalizes explicit line separators. Keep all view offsets consistent.
        canonical=_canonical(raw)
        if len(raw)!=len(canonical):
            cr=[m.end() for m in re.finditer(r'\r\n',raw)]
            def pos(x): return x-bisect_right(cr,x)
        else:
            def pos(x): return x
        hits.extend(Hit(start+pos(h.a),start+pos(h.b),h.field) for h in matched)
        txt.append(canonical)
        start+=len(canonical)+1
        if len(hits)>MAX_HITS: raise InputError('large')
    return '\n'.join(txt),tuple(hits)

def available():
    return Studio(models_path()).available()

def _coalesce(spans):
    out=[]
    for h in sorted(spans):
        if out and h.a<out[-1].b:
            p=out.pop()
            out.append(Hit(p.a,max(p.b,h.b),p.field if p.field==h.field else 'manual'))
        else: out.append(h)
    return tuple(out)

def _split_around(extras,base):
    """Subtract existing, ordered base hits from the digit ranges."""
    j=0
    for h in extras:
        a=h.a
        while j<len(base) and base[j].b<=a: j+=1
        i=j
        while i<len(base) and base[i].a<h.b:
            if base[i].a>a: yield Hit(a,base[i].a,h.field)
            a=max(a,base[i].b)
            i+=1
        if a<h.b: yield Hit(a,h.b,h.field)

class Review:
    def __init__(self,data,ext='.txt',mode='no-ai',path=None,demo=False):
        doc=get_document(data,ext)
        self.text,self.hits=find(doc,mode)
        self.mode=mode; self.path=path; self.demo=demo; self.ext=ext
        self.warnings=tuple(doc['warnings'])
        self.numbers=tuple(Hit(*m.span(),NUMBERS) for m in ALL_DIGITS.finditer(self.text))
        if len(self.numbers)>60000: raise InputError('large')
        self.counts=Counter(x.field for x in self.hits)
        self.counts[NUMBERS]=len(self.numbers)
        self.overrides={}; self.added=[]; self.history=[]
        self.selected={'phone'}
        self.replacement='[حذف شد]'
    @classmethod
    def file(cls,path,mode='no-ai',demo=False):
        path=Path(path).resolve()
        with path.open('rb') as stream: data=stream.read(MAX_FILE+1)
        return cls(data,path.suffix.lower(),mode,path,demo)
    @classmethod
    def sample(cls):
        return cls.file(ROOT/'demo.txt',demo=True)
    def choose(self,fields):
        fields=set(fields)
        if not fields<=set(FIELDS)|{NUMBERS}: raise ValueError('Unknown field')
        # Reset exceptions on a field change. Manual selections are explicit and persist.
        self.selected=fields
        self.overrides.clear()
        self.history=[('add',h) for h in self.added]
    def preset(self,name):
        self.choose(PRESETS[name])
        if name=='none': self.clear_manual()
    def clear_manual(self):
        self.overrides.clear(); self.added.clear(); self.history.clear()
    def decisions(self):
        base=[h for h in self.hits if h.field in self.selected]
        if NUMBERS in self.selected:
            base=sorted(base+list(_split_around(self.numbers,base)))
        results=[h for h in base if self.overrides.get(h,True)]
        return _coalesce(results+self.added)
    def modify(self,a,b):
        if not 0<=a<=b<=len(self.text): raise InputError('range')
        while b>a and self.text[a].isspace(): a+=1
        while b>a and self.text[b-1].isspace(): b-=1
        target=next((h for h in self.decisions() if h.a<=a and (b<=h.b if a<b else a<h.b)),None)
        if target is not None:
            if target in self.added:
                self.added.remove(target); self.history.append(('restore',target))
            elif any(h.a<target.b and target.a<h.b for h in self.added):
                raise InputError('overlap')
            else:
                self.overrides[target]=False; self.history.append(('keep',target))
        elif a==b:
            raise InputError('range')
        elif any(h.a<b and a<h.b for h in self.decisions()):
            raise InputError('overlap')
        else:
            h=Hit(a,b,'manual')
            if len(self.added)>=5000: raise InputError('large')
            self.added.append(h); self.history.append(('add',h))
    def undo(self):
        if not self.history: return
        kind,h=self.history.pop()
        if kind=='add': self.added.remove(h)
        elif kind=='restore': self.added.append(h)
        elif kind=='keep': self.overrides.pop(h,None)
    def view(self,kind='draft'):
        chosen=self.decisions()
        if kind=='original': return View(self.text,chosen,chosen)
        if kind=='private':
            chars=list(self.text)
            for h in (*self.hits,*chosen):
                for i in range(h.a,h.b):
                    if chars[i]!='\n': chars[i]='•'
            return View(''.join(chars),chosen,chosen,True)
        if kind!='draft': raise ValueError('Invalid view')
        out=[]; regions=[]; last=0; pos=0
        for h in chosen:
            out.append(self.text[last:h.a]); pos+=h.a-last
            text=self.replacement+'\n'*self.text[h.a:h.b].count('\n')
            out.append(text); regions.append(Hit(pos,pos+len(text),h.field))
            pos+=len(text); last=h.b
        out.append(self.text[last:])
        return View(''.join(out),tuple(regions),chosen)

    def verify(self):
        """Re-read only the reconstructed text. Return counts, never excerpts or paths."""
        view=self.view()
        if not view.source: raise InputError('no_match')
        after=Counter()
        # The empty document is a legitimate result of removing its only value.
        if view.text.strip():
            raw=view.text.encode('utf-8')
            doc=get_document(raw,'.txt')
            _,rechecked=find(doc,self.mode)
            after.update(h.field for h in rechecked)
        digits_left=len(ALL_DIGITS.findall(view.text))
        selected={k:v for k,v in after.items() if k in self.selected}
        if NUMBERS in self.selected and digits_left: selected[NUMBERS]=digits_left
        report={'version':'PersianDeID Studio 0.7','input':self.ext[1:],'mode':self.mode,
            'fields':sorted(self.selected),'removed':dict(Counter(h.field for h in view.source)),
            'removed_count':len(view.source),'kept_exceptions':len(self.overrides),
            'repeated_values':repeated_count(self.text,view.source,view.text),
            'remaining_selected':selected,'remaining_fields':dict(after),
            'source_warning_count':len(self.warnings),'marked':bool(self.replacement),
            'publication_cleared':False}
        return view.text,report
