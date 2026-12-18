"""PersianDeID legal context v0.1: evidence only; no decisions or redaction."""
import re
from dataclasses import dataclass

@dataclass(frozen=True)
class Evidence:
    start: int
    end: int
    label: str
    rule: str
    role: str

# Match explicitly labelled fields, not every occurrence of a legal term.
FIELDS = ('نام خانوادگی و نام', 'نام و نام خانوادگی', 'نام خانوادگی', 'نام کامل',
          'نام پدر', 'نام', 'خواهان', 'خوانده', 'شاکی', 'مشتکی عنه', 'متهم',
          'محکوم له', 'محکوم علیه', 'وکیل', 'نماینده قانونی', 'نماینده', 'مورث',
          'وارث', 'گواه', 'شاهد اول', 'شاهد دوم', 'شاهد', 'معترض ثالث',
          'طرف اعتراض', 'طرف قرارداد', 'امضاکننده', 'قیم')
PERSON_FIELDS = set(FIELDS[:6])
ORG_PREFIX = re.compile(r'^(?:شرکت|موسسه|مؤسسه|سازمان|اداره|بانک|گروه|انجمن|دانشگاه)(?:\s|$)')
WORD = r'[آاأإء-غف-ی]+(?:[\u200c\-][آاأإء-غف-ی]+)*'
NAME = re.compile(rf'(?:[آاأإء-غف-ی]\.\s+)?{WORD}(?:(?:[ \t]+|،[ \t]*){WORD}){{0,4}}')
STOP = {'نامشخص','نامعلوم','ندارد','خالی','مجهول','خواهان','خوانده','شاکی','متهم','سمت','فرزند','کد','ملی','شماره','نشانی','تاریخ','دادگاه','محترم','پرونده','به','در','از','است','بود','شد','گردید','و','یا','اینجانب','حسب','مطابق','مذکور','فوق','ذیل','اول','دوم','سوم','موضوع','تقاضا','درخواست','مطالبه','وجه'}
ROLE_TERMS = set(FIELDS) - PERSON_FIELDS

def normalized(text):
    # One-to-one character substitutions preserve offsets.
    return text.translate(str.maketrans('يك\u200c', 'یک '))

FIELD_RE = re.compile(r'(?<![\w\u200c])(?P<role>'+ '|'.join(re.escape(x) for x in sorted(FIELDS,key=len,reverse=True)) + r')[ \t]*[:：][ \t]*')

OTHER_FIELD = re.compile(r'(?:^|[ \t])(?:شماره(?:[ \t]+(?:تماس|ملی|همراه|تلفن|پرونده|شناسنامه|کارت|حساب|بایگانی|دادنامه))?|موبایل|تلفن(?:[ \t]+(?:همراه|ثابت))?|ایمیل|نشانی|آدرس|کد[ \t]*(?:ملی|پستی)|تاریخ|مبلغ)[ \t]*(?:[:：]|(?=\d))')

def analyze(text):
    """Explicit name/party fields. PERSON and ORGANIZATION are hypotheses only."""
    norm = normalized(text)
    out=[]
    for m in FIELD_RE.finditer(norm):
        role=m['role']; a=m.end()
        # Only a single field; never consume a subsequent paragraph.
        tail=text[a:]
        if tail.startswith(('«','"')):
            a+=1; tail=text[a:]
        leading=len(tail)-len(tail.lstrip(' \t')); a+=leading; tail=text[a:]
        stop=re.search(r'[؛;\n\r/|»"\d۰-۹٠-٩:：]',tail)
        end=stop.start() if stop else len(tail)
        dot_start=2 if re.match(r"^[آاأإء-غف-ی]\.\s",tail) else 0
        dot=tail.find(".",dot_start)
        if dot>=0: end=min(end,dot)
        # A comma separates fields except in explicit reverse-name order.
        if role not in ('نام خانوادگی و نام','نام و نام خانوادگی'):
            comma=tail.find('،')
            if comma>=0: end=min(end,comma)
        # A following labelled field is not part of the current value.
        next_field=FIELD_RE.search(norm,a)
        if next_field: end=min(end,next_field.start()-a)
        other=OTHER_FIELD.search(tail)
        if other: end=min(end,other.start())
        value=tail[:end].strip()
        if value.endswith('.'): value=value[:-1].rstrip()
        if not value or not NAME.fullmatch(value): continue
        words=normalized(value).replace('،',' ').split()
        if any(w in STOP for w in words): continue
        if ORG_PREFIX.match(normalized(value)):
            if role in PERSON_FIELDS: continue
            label='ORGANIZATION'
        elif role in PERSON_FIELDS or len(words)>=2:
            label='PERSON'
        else:
            # Single-word party values need review; don't guess a class.
            label='PARTY_NAME'
        out.append(Evidence(a,a+len(value),label,'LC01_EXPLICIT_FIELD',role))
    return out

def role_flags(text, spans):
    """Flag generic role/title predictions for review, not automatic removal."""
    flags=[]
    for a,b,label in spans:
        if not 0<=a<b<=len(text): raise ValueError('Invalid span')
        val=normalized(text[a:b]).strip()
        if label=='PERSON' and val in ROLE_TERMS:
            flags.append(Evidence(a,b,label,'LC02_ROLE_WORD_REVIEW',val))
        elif label=='ORGANIZATION' and val in {'دادگاه عمومی حقوقی','دادگاه کیفری','دادسرا'}:
            flags.append(Evidence(a,b,label,'LC03_GENERIC_INSTITUTION_REVIEW',val))
    return flags
