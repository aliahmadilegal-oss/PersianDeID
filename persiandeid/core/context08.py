"""Persian form and narrative evidence. No persistence of values or cross-file index."""
import re
from collections import defaultdict
from dataclasses import dataclass
from persiandeid.core.patterns import DIGITS
from persiandeid.core.algorithm import validate

SPACE=re.compile(r'[\s\u200b-\u200f\u2060\u202a-\u202e\ufeffـًٌٍَُِّْ]+')
def compact(value):return SPACE.sub('',value.translate(DIGITS).casefold())
def pretty(s):
    return s.translate(DIGITS).translate(str.maketrans({c:' ' for c in '\u200c\u200d\u200f\u200e\u200b\t'}))
def strip(s,a,b):
    while a<b and s[a] in ' \t\n،,:؛;-«»"()[]\u200f\u200e':a+=1
    while b>a and s[b-1] in ' \t\n،,:؛;-«»"()[]\u200f\u200e.':b-=1
    return a,b

ROLE_WORDS='خواهان|خواهانها|خواهانان|خوانده|خواندگان|خواندهها|شاکی|شاکیان|شکات|مشتکیعنه|مشتکیعنهم|وکیل|وکلایطرفین|وکلا|متهم|متهمان|نماینده|نمایندهقانونی|محکومله|محکومعلیه|تجدیدنظرخواه|تجدیدنظرخوانده|مورث|شاهد|شهود|گواه|وارث|وراث|متوفی|ضامن|شخصحقیقی|طرفاول|طرفدوم|خواندهاول|خواهاناول'
ROLES=set(ROLE_WORDS.split('|')) | set('''تجدیدنظرخواهان تجدیدنظرخواندگان فرجامخواه فرجامخوانده واخواه واخوانده تجدیدنظرخواه
مشتکیعنها مشتکیعنهن مشتکیعنهم شاکیان شاکیه معترضثالث معترض خواهانها خواندهها خواندگان ضامن ضمانتکننده شاهد مطلع
محکومعلیها محکومعلیهم متقاضی درخواستکننده امضاکننده طرفاولقرارداد طرفدومقرارداد'''.split())
HEADERS={
 'first':'نام|نامکوچک','family':'نامخانوادگی|فامیل|شهرت',
 'person':'نامونامخانوادگی|نامخانوادگیونام|ناموفامیل|نامکامل|نامونامخانوادگیطرفین|نامونامخانوادگییاشخصحقوقی',
 'father':'نامپدر|پدر|نامپدری|ناممادر|ناموالد','org':'نامشرکت|نامسازمان|نامشخصحقوقی',
 'address':'نشانی|ادرس|آدرس|اقامتگاه|محلاقامت|محلسکونت|نشانیاقامتگاه|نشانیمنزل|نشانیپستی|نشانیطرفین|نشانیمحلابلا‌غ|نشانیمحلسکونت|اقامتگاهقانونی|محلکار|نشانیمحلکار|نشانیخوانده|نشانیخواهان',
 'national':'کدملی|شمارهملي|شمارهملی|کدملیطرفین','postal':'کدپستی|شمارهپستی',
 'phone':'شمارهتماس|تلفن|تلفنثابت|شمارههمراه|تلفنهمراه|تماس|شمارهتلفن|تلفنمنزل|شمارهتلفنهمراه|موبایل',
 'orgid':'شناسهملی|شمارهثبت','birth':'شمارهشناسنامه','card':'شمارهکارت|شمارهکارتبانکی',
 'account':'شمارهحساب|حساببانکی','iban':'شمارهشبا|شبا','email':'ایمیل|پستالکترونیکی',
 'case':'شمارهپرونده|کلاسهپرونده','archive':'شمارهبایگانی','judgment':'شمارهحکم|شماره دادنامه',
 'incident':'محلوقوعحادثه|محلوقوعجرم|محلحادثه|محلوقوعبزه','plate':'پلاکخودرو|شمارهپلاکخودرو',
 'row':'ردیف|ردیفطرفین|شمارهردیف','other':'سمت|مشخصاتطرفین|شغل|مشخصات|نوعشخص|عنوان|نقش|وضعیت|تابعیت'
}
BY_LABEL={compact(w):k for k,v in HEADERS.items() for w in v.split('|')}
def label(value):
    x=compact(value).strip(':：-/|.،()')
    if not x:return ''
    if x.startswith('مشخصات') and x[6:] in ROLES:return 'role'
    if x in ROLES or re.fullmatch(r'(خواهان|خوانده|شاکی|وکیل|متهم|مشتکیعنه)(?:اول|دوم|سوم|چهارم|\d+)',x):return 'role'
    if x in BY_LABEL:return BY_LABEL[x]
    if 'کدملی' in x and ('تماس' in x or 'تلفن' in x):return 'id_phone'
    if not re.search(r'\d',x) and x.startswith(('نشانی:استان','محلاقامتشهرستان','اقامتگاهاستان','نشانیواطلاعات','محلاقامت(شهرستان','نشانی(استان','نشانیواحد','محلاقامت:استان','نشانیوکدپستی','نشانیوتلفن','محلاقامت:شهرستان','محلاقامت(استان')):return 'address'
    if x.startswith(('نشانی','محلاقامت','اقامتگاه')) and 'شهرستان' in x and 'پلاک' in x and not re.search(r'\d',x):return 'address'
    if x.startswith(('نامونامخانوادگییا','نامونامخانوادگیو')) and ':' not in x:return 'person'
    if x.startswith(('شرح','خواسته','تعیینخواسته','دلائل','دلایل','منضمات','موضوعشکایت','ریاستمحترم','بهایخواسته','متندادخواست','زمانوقوع','دلايل')):return 'section'
    return ''

# All regexes below run on a one-code-point fold. Raw half-open intervals remain valid.
ENUM=re.compile(r'^\s*(?:\(?[0-9]{1,3}\s*[-–.)ـ:]\s*|[0-9]{1,2}\s+(?=[آ-ی]))')
LIST=re.compile(r'(?<!\w)\(?[0-9]{1,2}\s*[-–.)ـ:]\s*(?=[آ-ی])')
PREFIX=re.compile(r'(?:(?:جناب|سرکار|شادروان|مرحومه?|آقای|اقای|خانم|آقا|اقا|مهندس|دکتر|آقایان|خانمها|جناب آقای)\s+)+')
ORG=re.compile(r'(?:شرکت|موسسه|مؤسسه|سازمان|اداره|بانک|گروه|انجمن|دانشگاه|تعاونی|کارخانه|بنیاد|بیمه|آموزشگاه)(?:\s|$)')
REP=re.compile(r'\s+(?:(?:با|به)\s+)?(?:نمایندگی|مدیریت|وکالت|نماینده|مدیرعامل|مدیر عامل)\s+')
EMPTY={'نامعلوم','نامشخص','ندارد','مجهول','ناشناس','مجهولالمکان','نیست','خالی','ندارند','ذکرنشده','فرزند','فاقد','خودم','همان','سایرین','فوق','مذکور','نامبرده','اینجانب','این','ایشان','مشخصنیست','مرحوم','مرحومه'}
STOP=set('''معرفی ایفای طبق لازم انجام قراردادی ارسال آورد مراجع درخواست پرونده مرحومان میباشد درگذشت مقرر پرداختند نشسته ملاحظه نظر مغایر اظهارنامههای مطابق میگردد تسخیری ارائه ارسال ارائه اجرای معرفی سند منعقد مراجعه
به از با برای در را که و یا تا توسط حسب به‌علت طی نزد بر علیه این آن خویش خود نامبرده ایشان فوق محترم
می باشد میباشد است هست بود بودند شده شد گردید نمود داده کرد کرده نموده نمودهاند دارد دارند داشته اقدام تقاضا خواستار بدینوسیله بدین درخواست
خواهان خوانده وکیل قضایی دادگاه دادگستری دادسرا مربوطه شکایت قرارداد موضوع دعوی دعوا خواندگان ابلاغ پرونده دادخواست قانون ماده مواد دادنامه شماره عمومی
مبلغ بابت متهم مرحوم مرحومه مورث فرزند ساکن ساکنه مقیم متولد تاریخ کد کدملی نشانی آدرس تلفن موبایل پلاک دارنده دارای شناسنامه محل
اینجانب طرفیت وکالت نمایندگی نسبت محضر طرف او متوفی فوت ترکه اقرار اظهار اعلام پرداخت فسخ شاکی مراتب نام مشخصات یادشده
دیگر محترماً بدوا ضمن مبنی استدعا حضور پیرو دلیل نتیجه تقاضای شرح حاضر بخواسته صدور مجهول فاقد مجهولالمکان مالکیت اقامتگاه صورت جلسه امضا
صادره مطابق مستند مستنداً علیهذا باعنایت همان مذکور اسبق بشرح ایراد رسیدگی مربوط نامعلوم همراه تماس شغل عنوان ردیف ادعای طبق همسر'''.split())
LET=r'[آاأإء-غف-یۀؤئـًٌٍَُِّْ]'
TOKEN=re.compile(LET+r'+(?:[\u200c\-]'+LET+r'+)*|[A-Za-z]+(?:-[A-Za-z]+)*')
# Clause boundaries are checked on complete tokens, never substrings of surnames.
# Do not grow a party name into the relief sought, a title, an occupation or a verb.
CLAUSE=set("""ناشی اصلی متعهد معلوم اعاده دادرسی واخواهی تجدیدنظرخواهی اعتراض اعتراضات خواهشمند خواهشمندیم
خریداری فروخته خرید فروش انتقال معاملات خریدار فروشنده فروشندگان خریداران مالکین معامل معامله چک آپارتمان اجاره مستأجرین مستاجرین
فروشنده ضامنین بازمانده کارمند کارگر کارفرما راننده مستخدم بستانکار بستگان احد یکی یک ورثه مدیون موضوع محکوم قابل تقاضامند نمودم نمودند پرداخت نمودیم دعاوی تقاضای مفقود
بوده هستید میباشد حقوقدان مطلع مدیون بلحاظ بدلایل اینجانب استنکاف مشمول محکومعلیه متواری مدرکی خودداری خسارت خسارات وارده مرتکب تخلف دعوای ادعای اقامه دعوایی مستند مستندا پیوست
علیحده علیرغم حسبالامر بدینوسیله بنابر مستدعی بدینسان بدینشرح
احتراما خواهشمندم لذا متاسفانه علیه خواندگان انکار ارسال مجازات ارائه بدهکار مستاجر مستأجر موجر متصرف
محکومیت تخلیه الزام مستندات اعتراض طلبکار تقاضای بدهی تقاضامندم برگ اظهارنامه ابلاغیه مکلف ملزم نمایندگان
تقاضایم رد وصول جبران مطروحه ادله مذکوره مکلفند صادرکننده موصوف اقرار پروندههای ابلاغ طلاق
فرمایید دستورفرمایید داشتهام نمودهام متعهدند خواستارم میشوم میباشم هستم هستیم هستند میشود شدهاند میکند
مراتب مطالبه اصل ذیل ذیل‌الذکر مبادرت قید اظهارات مشغول نامبردگان قاضی شعبه احضار پرداخت ادای
سابقا درخصوص درمورد شاغل اظهارمیدارد اعلاممیدارد گواهی فوتی
آقای آقایان خانم جناب سرکار خانمها مهندس دکتر اقای شغل امضای""".split())
# Bare family names may be homographs. Prefer context over guessing from a stem.
CLAUSE = {compact(v) for v in CLAUSE}
# Complete tokens only, e.g. an insolvency plea is not a named party.
STOP.update({'اعسار','استشهادیه','استشهاديه','تقسیط','حضانت','نفقه','محکومبه','محکوم‌به',
             'تکفل','فرزندخواندگی','صغیره','صغیر','نابالغ','ذکور','اناث','تربیت','تمکین'})
STOP.update(CLAUSE | {'اخذ','رساند','نفر','سابقه','سازنده','پیشینه','متواری','سابقهدار'})
PREAMBLE=re.compile(r'(?:علی[ \u200c]+رغم|علی[ \u200c]+الخصوص|به[ \u200c]+موجب|به[ \u200c]+عنوان|این[ \u200c]+جانب|بدین[ \u200c]+وسیله|(?:مالک|صاحب)[ \u200c]+(?:حساب|ملک|خانه|سند|پلاک|پروانه|رسمی|خودرو|سهم|مغازه|زمین|سرقفلی|یک|شش|مشاعی|حق))(?!\w)')
def person_end(s,a,b,maximum=5):
    pos=a
    for _ in range(maximum):
        start=pos
        if pos!=a:
            sp=re.match(r'[ \t\u200c]+',s[pos:b])
            if not sp:break
            start+=sp.end()
        if PREAMBLE.match(s,start,b):break
        m=TOKEN.match(s,start,b)
        if not m or compact(m[0]) in STOP|EMPTY or label(m[0])=='role':break
        pos=m.end()
        if len(m[0])==1 and s[pos:pos+1]=='.':pos+=1
    return pos

CHECKS={'national':'NATIONAL_ID','card':'BANK_CARD','iban':'IBAN'}
def check(field,value):
    if field in CHECKS:
        value=SPACE.sub('',value.translate(DIGITS)).replace('-','')
        return validate(CHECKS[field],value)[0]
    return 'not_checked'

@dataclass(frozen=True)
class Signal:
    a:int
    b:int
    field:str
    rule:str
    priority:int=70
    review:bool=False
    role:str=''
    source:str='context'
    validation:str='not_checked'
    score:float|None=None

# Unlabelled cells beside an identity list can be occupations and legal status.
NON_IDENTITY={compact(w) for w in """سابقه دار|دارای سابقه|با سابقه|فاقد سابقه|فاقد سابقه کیفری|بدون سابقه|نفر|دو نفر|سه نفر|اخذ|رساند|متواری|مجهول المکان|نامعلوم|مشخص نیست|آزاد|شغل آزاد|سازنده و مدیر عامل|مدیر عامل|مدیر|پیمانکار|تاجر|بازنشسته|کارمند|کارگر|خانه دار|راننده|فروشنده|مجرد|متاهل|متأهل|سازنده|نامشخص|فاقد شغل|تابعیت ایرانی|مهندس|محصل|معلم|وکیل دادگستری|کارشناس رسمی|اشخاص حقیقی|اشخاص حقوقی|تاریخ تولد|سمت|مرد|زن|مدیر کل|مدیر شرکت|مالک|صاحب حساب|هر دو|صاحب امضا|در قید حیات|فوت شده|محکومیت کیفری|رد مال|کلاهبرداری|تحصیل مال از طریق نامشروع|شماره ملی|شرح شکایت|دلایل و منضمات""".split('|')}
JOB_OR_STATUS = re.compile(
    r'^(?:مدیر(?:\s*عامل)?|کارشناس رسمی|پیمانکار|سازنده|تحت تعقیب|بی\s*سواد|'
    r'وکیل پایه|سابقه\s*دار|مجهول\s*المکان|کلاهبرداری|تحصیل مال|فاقد شغل|محکوم به|'
    r'دارای سابقه|در بازداشت|در قید حیات|بازنشسته|شاغل در|فروشنده|کارمند|متواری)(?!\w)')
MISSING_VALUE=re.compile(r'(?:(?:اطلاعات|نام|مشخصات)?(?:تکمیل|اعلام|مشخص|قید|ثبت|درج|وارد|ارائه|ذکر|تعیین)(?:نشده|نگردیده|نشدهاند|نشدهباشد)(?:است)?|مجهول(?:الهویه|الهویة|الهويت|الهویت|الهویّه|المکان)|بدون(?:نام|مشخصات))')
# Common requests/status phrases can be found underneath an old person
# header. Check complete terms or combinations, never a surname substring.
FORM_TERMS={'اعسار','استشهادیه','استشهادیهاعسار','تقسیط','درخواستاعسار','تمایل','حضانتفرزند','نفقهفرزند'}
FORM_CLAUSE=re.compile(
    r'^(?:تمایل\s+(?:به|دارم|دارد|دارند|ندارد|ندارم|خود)|'
    r'(?:حق\s+)?(?:ملاقات|حضانت|نفقه|نگهداری|سرپرستی|حقوق(?:\s+قانونی)?|تربیت|مخارج)\s+(?:طفل|فرزند|کودک)|'
    r'(?:طفل|کودک|فرزند)\s+(?:تحت\s+تکفل|صغیر|مشترک)|'
    r'هزینه(?:\s*های)?(?:\s+درمان)?\s+(?:فرزند|دادرسی)|'
    r'(?:دادخواست|درخواست|حکم|استشهادیه|صدور\s+حکم)\s+(?:تقسیط|اعسار))(?!\w)')
def non_person_value(value):
    t=compact(value).strip(':：.،-؛')
    if t in FORM_TERMS or t in NON_IDENTITY or MISSING_VALUE.fullmatch(t):return True
    s=pretty(value).strip()
    if JOB_OR_STATUS.match(s) or FORM_CLAUSE.match(s):return True
    return t.startswith(('سابقهکیفری','عنواناتهام','وضعیتتأهل','فاقدسابقه','دارایسابقه','نشانیاقامتگاه'))

def structural(doc,starts,grid=None):
    """Resolve column headers, row labels, vertical continuations and adjacent values."""
    from persiandeid.core.fields import _canonical
    from persiandeid.core.table_scope import TableContext,Cell
    if grid is None:grid=TableContext()
    signals=[];seeds=[];cells=defaultdict(list)
    blocks=doc['blocks']
    for i,block in enumerate(blocks):
        src=block['source']
        if 'cell' not in src:continue
        key=src['table'],src['row'],src['col']
        text=_canonical(block['raw_text'])
        for m in re.finditer(r'[^\n]+',text):
            if m[0].strip():cells[key].append((starts[i]+m.start(),m[0]))
    def single(value,base,field,role):
        s=pretty(value);out=[]
        a,b=strip(s,0,len(s))
        if a>=b:return out
        def put(x,y,k,rule='table_value',review=False,p=125):
            if x>=y:return
            v=check(k,value[x:y])
            signals.append(Signal(base+x,base+y,k,rule,p,review or v=='fail',role,'structure',v))
        if field=='row':
            for m in re.finditer(r'\d+',s):put(*m.span(),'row','row_number',False,180)
            return out
        if field in ('role','person','first','family','father','org','address','incident'):
            if field not in ('address','incident'):
                indices=[a]+[m.start() for m in LIST.finditer(s) if a<m.start()<b]+[b]
            else:indices=[a,b]
            for x,y in zip(indices,indices[1:]):
                en=ENUM.match(s[x:y])
                if en:
                    n=re.search(r'\d+',en[0]);put(x+n.start(),x+n.end(),'row','row_number',False,180)
                    x+=en.end()
                x,y=strip(s,x,y)
                if x>=y or compact(s[x:y]) in EMPTY:continue
                # Rescanning a redacted name can leave only its salutation.
                if field in ('role','first','family','father','person') and PREFIX.fullmatch(s[x:y]+' '):continue
                if field in ('role','first','family','father','person') and non_person_value(s[x:y]):
                    if field in ('person','family') and compact(s[x:y]) in {'آزاد','سازنده','پیمانکار','کارگر','تاجر','معلم','مدیر'}:
                        put(x,y,'person','table_name',True)
                    continue
                if field in ('address','incident'):
                    if A_NOT_VALUE.match(s,x,y):continue
                    stop=A_BREAK.search(s,x,y)
                    if stop:y=stop.start()
                    # Leave adjacent labelled fields to their own detectors.
                    nxt=re.search(r'(?:کد\s*پستی|تلفن|کد\s*ملی|موبایل|شماره\s*تماس|ایمیل)\s*[:：]?\s*(?=\S)',s[x:y])
                    if nxt:y=x+nxt.start()
                    x,y=strip(s,x,y)
                    if x<y:put(x,y,'address','incident' if field=='incident' else 'table_address',field=='incident',105)
                    continue
                pref=PREFIX.match(s,x,y)
                if pref:x=pref.end()
                if ORG.match(s,x,y) or field=='org':
                    sep=REP.search(s,x,y)
                    end=sep.start() if sep else y
                    next_id=re.search(r'(?:شماره ثبت|شناسه ملی|کد ملی|تلفن|نشانی|آدرس)',s[x:end])
                    if next_id:end=x+next_id.start()
                    x,end=strip(s,x,end)
                    if x<end:
                        put(x,end,'org','table_org')
                        seeds.append((value[x:end],base+x,base+end,'org'))
                    if not sep:continue
                    x=sep.end()
                    pref=PREFIX.match(s,x,y)
                    if pref:x=pref.end()
                for seg in re.finditer(r'[^،,؛;/|]+',s[x:y]):
                    start,stop=strip(s,x+seg.start(),x+seg.end())
                    if start>=stop:continue
                    # A labelled name cell may contain a list separated by the word "and".
                    for val in re.finditer(r'(?:^| +و +)(.*?)(?= +و +|$)',s[start:stop]):
                        aa,bb=strip(s,start+val.start(1),start+val.end(1))
                        if aa>=bb or compact(s[aa:bb]) in EMPTY:continue
                        pre=PREFIX.match(s,aa,bb)
                        if pre:aa=pre.end()
                        end=person_end(value.translate(DIGITS),aa,bb,7)
                        if end<=aa:
                            if label(s[aa:bb]) or not TOKEN.search(s,aa,bb):continue
                            if field=='role' and (PREAMBLE.match(s,aa,bb) or compact(s[aa:bb].split()[0]) in STOP):continue
                            end=bb;uncertain=True
                        else:uncertain=end<bb and not s[end:bb].strip().startswith(('فرزند','کد','تلفن','شماره','دارای','متولد','ساکن'))
                        if uncertain and end<bb:
                            nextword=TOKEN.match(value.translate(DIGITS),end+len(s[end:bb])-len(s[end:bb].lstrip()),bb)
                            if nextword and compact(nextword[0]) in STOP:uncertain=False
                        if uncertain and bb-aa<=60 and end>aa and end<bb and not re.search(r'[:：]|\d',s[end:bb]):end=bb
                        if end-aa>100:continue
                        put(aa,end,'person','father' if field=='father' else 'table_name',uncertain)
                        out.append((value[aa:end],base+aa,base+end))
                        if field in ('person','role') and ' ' in value[aa:end].strip():seeds.append((*out[-1],'person'))
            return out
        if field in ('national','phone','id_phone','postal','case','archive','judgment','orgid','birth','card','iban','account'):
            for m in re.finditer(r'(?:[Ii][Rr]\s*|\+)?\d+(?:[ .()/\u200c\-]{1,3}\d+)*',s):
                v=m[0];count=sum(q.isdigit() for q in v)
                if count<3 and field not in ('birth','account','archive'):continue
                k=field
                if k=='id_phone':
                    k='national' if count==10 else 'phone' if count==11 and v.startswith('0') else 'unknown'
                if count>13 and k in ('national','phone','postal','unknown'):
                    for piece in re.finditer(r'\d{7,13}',v):
                        typ=('national' if len(piece[0])==10 else 'phone') if field=='id_phone' else k
                        put(m.start()+piece.start(),m.start()+piece.end(),typ,'table_id',True)
                    continue
                put(*m.span(),k,'table_id',k=='unknown' or (k=='phone' and count not in (7,8,10,11,12,14)) or (k=='postal' and count!=10),135)
        return out
    def stop_list(value):
        # A long role cell may mix names, occupations and narrative.
        from persiandeid.core.identity_sections import parse_person
        if label(value) or non_person_value(value):return True
        t=pretty(value).strip()
        if ORG.match(t) or re.search(r'[,،/؛]| +و +',t):return False
        return not parse_person(value)
    def guide_row(entries):
        # A repeated instruction under distinct name captions is a header
        # row. Never treat a lone value below one label as a template.
        titles={}
        notes=set()
        for cell,kind,values,text in entries:
            if not text or kind in ('other','row','national','phone','postal','address'):continue
            if len(values)!=2:return {}
            title=label(values[0][1])
            note=compact(values[1][1]).strip('().:：*')
            if title not in ('first','family','father','person'):return {}
            if note not in ('راهنما','اجباری','اختیاری','الزامی','تکمیلشود','درجشود'):return {}
            notes.add(note)
            titles[cell['col'],cell['span']]=title
        if len(set(titles.values()))>=2 and len(notes)==1:return titles
        return {}
    def process(table):
        tid=table['idx'];headers={};vert={};hints={}
        for ri,row in enumerate(table['rows'],1):
            entries=[]
            for c in row['cells']:
                col=c['col']
                strings=cells.get((tid,ri,col),[])
                val=' '.join(v for _,v in strings);kind=label(val)
                if c['merge']=='continue' and not val:kind=vert.get(col,'')
                elif c['merge']=='restart':vert[col]=kind
                else:vert.pop(col,None)
                entries.append((c,kind,strings,val))
            keys=[entry[1] for entry in entries]
            previous,hints=hints,guide_row(entries)
            if hints:
                for col,width in hints:
                    grid.cells[tid,ri,col]=Cell('','other','guide_row')
                grid.counts['guide_rows']+=1
                headers.clear()
                continue
            if grid.resolve(tid,ri,entries,headers):continue
            role=next((compact(v) for c,k,vs,v in entries if k=='role' and v),'')
            if role not in ROLES:role='role' if 'role' in keys else ''
            people=defaultdict(list)
            for i,(c,k,values,val) in enumerate(entries):
                if k or not values:continue
                view=grid.cells.get((tid,ri,c['col']))
                field=view.effective if view and view.effective not in ('other','mixed') else ''
                if 'section' in keys and i and keys[i-1] not in ('','other','section','row','role'):
                    field=keys[i-1]
                # A caption with a note only supplies weak evidence on the
                # immediately following party row, using matching spans.
                hint=previous.get((c['col'],c['span'])) if role else None
                if hint and not field and not (view and view.effective):
                    from persiandeid.core.identity_sections import parse_person
                    for start,text in values:
                        bounds=parse_person(text)
                        if not bounds:continue
                        a,b=bounds[:2]
                        signals.append(Signal(start+a,start+b,'person','guided_caption',86,True,
                            hint,'structure'))
                    continue
                if field:
                    for n,(start,text) in enumerate(values):
                        if field=='role' and n and stop_list(text):break
                        people[field].extend(single(text,start,field,role or field))
                if not field and len(values)>=2 and label(values[0][1]) in ('role','first','family','person','father','address','national','phone'):
                    sub=label(values[0][1])
                    for n,(start,text) in enumerate(values[1:]):
                        if sub in ('role','first','family','person','father') and (label(text) or non_person_value(text) or (n and stop_list(text))):break
                        people[sub].extend(single(text,start,sub,sub))
            for f,l in zip(people['first'],people['family']):
                seeds.append((f[0]+' '+l[0],f[1],f[2],'person',l[1],l[2]))
    def descend(nodes):
        for t in nodes:
            if t['tag']!='tbl':continue
            process(t)
            for r in t['rows']:
                for c in r['cells']:descend(c['items'])
    descend(doc.get('layout') or [])
    grid.seal()
    return signals,seeds


PUNCT=r'[\s:：ـ–\-«»"]*'
NUMBER=r'(?:\(?\s*\d{1,24}\s*\)?)'
LEGAL_TERM=r'(?:ماده|مواد|مادتین|ماده\s*واحده|تبصره(?:\s*ها(?:ی)?)?|بند(?:\s*ها(?:ی)?)?|جزء|اجزا(?:ء|ی)?|اصل|اصول|فصل|بخش|ر[أا]ی\s*وحدت\s*رویه|آرا[یء]\s*وحدت\s*رویه|نظریه\s*مشورتی|قانون\s*شماره)'
LEGAL=re.compile(r'(?<!\w)(?P<label>'+LEGAL_TERM+r')(?![آ-ی])'+PUNCT+r'(?:(?:به\s*)?(?:شماره|ش|های|ی|های شماره)\.?\s*)?(?P<nums>'+NUMBER+r'(?:(?:\s*[,،و]\s*(?:و\s*)?|\s+تا\s+)'+NUMBER+r')*)')
CITE=re.compile(r'(?<!\d)(\d{1,5})(?=\s*(?:ق\s*\.\s*(?:آ\s*\.|ا\s*\.|م\s*\.|ا\.د)|قانون\s+(?:مدنی|مجازات|آیین|تجارت|اساسی)))')
APPROVED=re.compile(r'(?:مصوب(?:\s+سال)?|سال\s+تصویب|اصلاحی)\s*[:：]?\s*((?:1[234]\d\d)(?:[./-]\d{1,2}[./-]\d{1,2})?)')
VOTE=re.compile(r'(?:ر[اﺃأ]ی|آراء|آرای)\s*وحدت\s*رویه[^\n؛;]{0,50}?(?:مورخ|تاریخ|[–\-])\s*[:：]?\s*(\d{2,4}[./-]\d{1,2}[./-]\d{2,4})')
PUBLIC=re.compile(r'(?:قانون\s+(?:آیین\s*دادرسی(?:\s*(?:دادگاه\s*های\s*عمومی\s*و\s*انقلاب\s*در\s*امور\s*)?)?(?:مدنی|کیفری)?|مدنی|تجارت(?:\s*الکترونیک(?:ی)?)?|اساسی|مجازات\s*اسلامی|ثبت\s*اسناد\s*و\s*املاک)|ق\s*\.\s*[آام]\s*\.(?:\s*د\s*\.\s*[مک]\s*\.?)?|ر[اﺃأ]ی\s*وحدت\s*رویه)')
def law(s,base):
    t=pretty(s)
    for m in LEGAL.finditer(t):
        for n in re.finditer(r'\d+',m['nums']):
            a,b=m.start('nums')+n.start(),m.start('nums')+n.end()
            conflict=b-a>=7
            yield Signal(base+a,base+b,'law','citation_conflict' if conflict else 'citation',185,conflict,source='protection')
    for pat in (CITE,APPROVED,VOTE):
        for m in pat.finditer(t):
            a,b=m.span(1)
            yield Signal(base+a,base+b,'law','public_reference',190,source='protection')
    if re.fullmatch(r'\s*[\d]{1,3}\s*[.)\-–]\s*[آ-ی].*',t):
        a,b=re.search(r'\d+',t).span()
        yield Signal(base+a,base+b,'row','row_number',180,source='protection')

# Compound roles must precede the shorter general expressions.
ORDINAL=r'(?:اول|دوم|سوم|چهارم|پنجم|ششم|هفتم|هشتم|نهم|دهم|یکم|\d{1,3})'
LONG_ROLE=(r'(?:تجدید\s*نظر\s*(?:خواهان|خواندگان|خواه|خوانده)|فرجام\s*(?:خواه|خوانده)|وا\s*(?:خواه|خوانده)|'
 r'مشتکی\s*عن(?:ها|هم|هن)|محکوم\s*علی(?:ها|هم)|خواهان\s*ها|خوانده\s*ها|خواندگان|شاکیان|شکات|متهمان|'
 r'(?:شاهد|گواه|خوانده|خواهان|شاکی|متهم|مطلع|ضامن|مشتکی\s*عن(?:ها|هم|ه)|محکوم\s*علیه)[ِٔ]?\s+(?:ردیف\s+)?'+ORDINAL+r'|'
 r'(?:طرف|شخص)\s+'+ORDINAL+r'(?:\s+قرارداد)?|وکیل\s+پایه\s+(?:یک|1)\s+دادگستری|'
 r'نام\s+(?:مدیر(?:\s*عامل)?|مالک|وکیل|نماینده|ضامن|مادر|امضاکننده|پرداخت\s*کننده)(?=\s*[:：])|دریافت\s*کننده\s+وجه|امضا[ء]?\s*کننده|ضامن|شاهد|شهود|مطلع|معترض\s+ثالث|نام\s+مادر|شاکیه|وکیل\s+خوانده|'
 r'(?:درخواست\s*کننده|متقاضی|مدیر\s*عامل|نماینده|کارشناس|داور)(?=\s*[:：])|'
 r'به\s+نمایندگی(?=\s+(?!از\b))|با\s+وکالت(?=\s+(?!از\b))|به\s+نام(?=\s+(?!خدا\w*\b|شخص\b|دیگری\b|نامبرده\b|برادر\b|پدر\b|مادر\b|همسر\b|خود\b|اینجانب\b|وی\b|طرف\b|ایشان\b|او\b)))')
ROLE=re.compile(r'(?<![\w\u200c])(?P<who>'+LONG_ROLE+r'|اینجانب|این\s+جانب|به\s+طرفیت|به\s+وکالت\s+از|به\s+نمایندگی\s+از|با\s+نمایندگی|نماینده\s+قانونی|نام\s+پدر|فرزند|مورث(?:\s+اینجانب)?|شادروان|مرحومه?|متوفی|آقای(?:ان)?|اقای|جناب\s+آقای|سرکار\s+خانم|خانم|خواهان(?:\s+ردیف\s+\d+)?|خوانده(?:\s+ردیف\s+\d+)?|شاکی|مشتکی\s*عنه|وکیل(?:\s+(?:خواهان|خوانده|شاکی))?|متهم|موکل(?:\s+اینجانب)?|محکوم\s+(?:علیه|له)|گواه|امضاکننده|وراث|وارث|نام\s+و\s+نام\s+خانوادگی|نام\s+خانوادگی|نام)(?!\w)(?:[ \t،,]*[:：=\-][ \t]*|[ \t،,]+)')
ENDADDR=re.compile(r'(?:[؛;|\n]|[.](?=\s|$)|(?:^|\s|،)(?:شماره(?:\s*(?:تماس|تلفن|پرونده|همراه|کارت|حساب))|کد\s*(?:پستی|ملی)|تلفن|موبایل|همراه|ایمیل|پست\s+الکترونیکی|خواهان|خوانده|مبلغ|تاریخ|ماده|موضوع|مسئول|و\s+نشانی|تغییر\s+کرد|ثبت\s+شده|به\s+استناد|به\s+شماره|مطابق|تقاضا|دارای|حاضر|اقامت\s+دارد|ساکن\s+است|متولد|می\s*باشد|می\s*باشم|واقع\s+شده|رخ\s+داد|به\s+طرفیت|انجام\s+شد|(?:ارسال|تحویل|ابلاغ|تقدیم|منتقل)\s+(?:شد|گردید|می\s*شود)|منجر\s+به)(?!\w))')
ADDRESS=re.compile(r'(?<!\w)(?P<which>محل\s+کار(?=\s*[:：])|محل\s*(?:وقوع\s*)?(?:حادثه|تصادف|جرم|بزه|نزاع|اختلاف)|نشانی|آدرس|اقامتگاه|محل\s*(?:سکونت|اقامت|زندگی)|ساکن|ساکنه|مقیم|واقع\s+در|به\s+نشانی)(?!\w)(?:\s+(?:خواهان|خوانده|شاکی|پستی|منزل|محل\s+کار|شرکت|وی|اینجانب))?[\s:：=،\-]+')
STREET=re.compile(r'(?<!\w)(?:خیابان|بلوار|کوچه|میدان|بزرگراه|جاده|شهرک|محله|خ\.?|ک\.?)\s+(?=[آ-ی\d])')
STREET_MARK=re.compile(r'(?<!\w)(?:خیابان|بلوار|کوچه|میدان|پلاک|طبقه|واحد|بن\s*بست|ساختمان|منزل|خ|ک|پ|ط|واحد)\.?(?=\s|[۰-۹0-9])')
PLATE_SEP=r'[\s./_ـ–—\-]{0,4}'
PLATE=re.compile(r'(?<!\w)(?:ایران'+PLATE_SEP+r'\d{2}'+PLATE_SEP+r'\d{2}'+PLATE_SEP+r'(?:الف|[آ-یA-Za-z])'+PLATE_SEP+r'\d{3}|(?:\d{2}'+PLATE_SEP+r'(?:الف|[آ-یA-Za-z])'+PLATE_SEP+r'\d{3}|\d{3}'+PLATE_SEP+r'(?:الف|[آ-یA-Za-z])'+PLATE_SEP+r'\d{2})'+PLATE_SEP+r'(?:(?:ایران|IR(?:AN)?)'+PLATE_SEP+r')?\d{2})(?!\w)',re.I)
PLATE_SHORT=re.compile(r'(?:پلاک(?:\s+(?:خودرو|اتومبیل|وسیله\s+نقلیه|انتظامی|ماشین|موتور(?:سیکلت)?|ملی))?|شماره\s+انتظامی)[ :：-]*(\d{2}[\s\-]*(?:الف|[آ-یA-Za-z])[\s\-]*\d{3})(?!\d)')
EXTRA_IDS=re.compile(r'(?<!\w)(?P<label>کد\s*ملی|شماره\s*ملی|کد\s*پستی|شناسه\s*ملی|شماره\s*کارت(?:\s*بانکی)?|شماره\s*شبا|شبا|شماره\s*(?:تماس|تلفن(?:\s*همراه)?)|موبایل|تلفن(?:\s*همراه)?)[\s:：\-]+(?P<value>(?:IR[\s\-]*)?\+?\d(?:[\u200c\u200e\u200f\-]?\d){4,27})(?![\d\-])',re.I)

# Address qualifiers and the following legal clause are outside the value.
A_QUALIFIER=re.compile(r'(?:(?:محل\s+(?:ابلاغ|سکونت|اقامت|کار|زندگی)|اقامتگاه|قانونی|جدید|فعلی|قبلی|سابق|پستی|پیشین|انتخابی|اول|دوم|اینجانب|وی|منزل|شرکت|دفتر(?:\s+(?:مرکزی|اصلی|شرکت))?|خواهان|خوانده|شاکی|متهم|مشتکی\s*عنه|در)(?!\w)[\s:：=،\-]+){1,4}')
A_NOT_VALUE=re.compile(r'(?:را|و|از|به|برای|طبق|در|خوانده|خواهان|طفل|کودک|مراجعه|زوج|زوجه|مطابق|اشخاص|دقیقی|معلوم|نامعلوم|شد|شده|مجهول(?:\s*المکان)?|معتبر|مذکور|فوق|ذیل|سابق\s+است|مشخص|ناشناخته|ثبت\s+(?:ن|ش)|قید|درج|تعیین|ارائه|اعلام|داشتن|همان|باید|بایست|به\s+موجب|صلاحیت|دادخواست|پرونده|اشخاص|طرفین|آنان|فاقد|منظور|موضوع|نامبرده|نامعلوم|نامشخص|منطبق|مورد\s+نظر|تغییر|توسط|نشانی|ندارد|قابل\s+شناسایی)(?!\w)')
A_BREAK=re.compile(r'(?:^|[\s،,])(?:و\s+)?(?:به\s+(?:خواسته|استناد|موجب|مبلغ|دلیل|منظور|علت|شرح|طرفیت|عنوان|وکالت)|مطابق|حسب|وفق|براساس|بر\s+اساس|مستند[ااً]*|زمان\s+(?:وقوع|حادثه|تصادف|جرم|تحویل)|ساعت\s+\d|تقاضا(?:ی|مندم)?|استدعا|خواسته|دعوا|درخواست|شغل|شاغل|شرح\s+(?:دادخواست|شکایت|ماجرا)|دارنده\s+(?:چک|حساب|سند)|پلاک\s+ثبتی|مورد\s+(?:معامله|اجاره|نظر)|مراجعه\s+(?:نمود\w*|کرد\w*)|خواهان|خوانده|شاکی|فرزند|نام\s+(?:پدر|مادر|خانوادگی)|اقامتگاه|مشخصات|مکلف|دادخواست|که|از\s+آنجا|به\s+این|اظهار|اعلام\s+(?:داشت|کرد|می)|تقدیم|هست(?:م|یم|ند|ید)?|است|بود(?:م|ند|یم)?|بوده|می\s*(?:باش\w+|شود|نمود\w*)|اقامت\s+دار\w+|سکونت\s+دار\w+|مستقر\s+است|ارسال\s+شده|واقع\s+است)(?!\w)')
ORG_LABEL=re.compile(r'(?<!\w)(?:نام\s+(?:شرکت|سازمان|موسسه|مؤسسه|شخص\s+حقوقی)|عنوان\s+شخص\s+حقوقی)\s*[:：]\s*')
KINSHIP=re.compile(r'(?:پدر|مادر|برادر|خواهر|همسر|عمو|خاله|دایی|فرزند|دختر|پسر)(?:ش|م|مان|شان|\s+وی|\s+ایشان)\s+')
LIST_MARK=re.compile(r'(?:\s*[،,؛]\s*|\s+)?\(?\d{1,2}\s*[-–.)ـ:]\s*')
ORG_TAIL=re.compile(r'[،؛;|:.\n\d]| +(?:مبلغ|مبالغ|درخواست|تقاضا|راجع|خواسته|تقدیم|ملزم|متعهد|اعلام|اظهار|موظف|طی|وفق|حسب|به\s+موجب|مقیم|تحت|در\s+تاریخ|مدیر\s*عامل|نماینده|صدور|مبنی|مبادرت|مطالبه|دارم|دارد)(?!\w)')

def prose(s,base):
    t=pretty(s);raw=s.translate(DIGITS)
    out=[];seeds=[]
    def add(a,b,f,r,p,review=False,role=''):
        if a>=b:return
        status=check(f,s[a:b])
        out.append(Signal(base+a,base+b,f,r,p,review or status=='fail',role,'context',status))
    for cap in ORG_LABEL.finditer(t):
        a=cap.end()
        tail=ORG_END.search(t,a,min(len(t),a+96))
        a,b=strip(t,a,tail.start() if tail else min(a+96,len(t)))
        if b>a and b-a<96 and compact(t[a:b]) not in STOP|EMPTY and TOKEN.match(t,a,b):
            add(a,b,'org','org_context',104,True,'org')
    for m in ROLE.finditer(t):
        a=m.end();raw_role=compact(m['who']).replace('ٔ','')
        enumerated=LIST_MARK.match(t,a)
        if enumerated:a=enumerated.end()
        # A following honorific is handled as a prefix, never part of a name.
        prefix=PREFIX.match(t,a)
        if prefix:a=prefix.end()
        if raw_role in ('شاهد','ضامن','مطلع','بهنام','متهمان') and ':' not in m[0] and t.startswith(('ردیف','دوم','اول','سوم','چهارم'),a):continue
        if t[a:a+1] in ('«','"'):a+=1
        if raw_role in ('نام','نامخانوادگی') and ':' not in m[0] and '：' not in m[0]:continue
        if raw_role in ('بهنام','بهنمایندگی','باوکالت','شاهد','ضامن','مطلع'):
            if re.match(r'(?:یکی|تنها|معرفی|عینی|طرفین|حاضر|گواهی|جلسه|بود|همراه|مذکور|دادگستری|رسمی)(?!\w)',t[a:]):continue
        if t.startswith(('درخواست','تقاضا','محترم','مرحوم','شادروان','آقای','خانم','اینجانب','نامعلوم','اداره کل محترم'),a):continue
        if FORM_CLAUSE.match(t[a:a+100]):continue
        if raw_role not in ('نامخانوادگی','نام') and re.match(r'تمایل(?:\s+(?:به|دار|ندار|خود)|$)',t[a:]):continue
        if raw_role=='فرزند' and re.match(r'(?:تحت|خود|مشترک|مشترکمان|مشترکشان|خانواده|ذکور|اناث|صغیر|صغیره|طرفین|ایشان|مزبور|نابالغ|دوم|سوم|اول|دیگر|بالغ|وی|واجد|فاقد|محصل|تازه|بیمار)(?!\w)',t[a:]):continue
        if raw_role in ('خوانده','خواهان','شاکی','متهم','وکیل','فرزند') and re.match(r'(?:ردیف|دوم|اول|پسر|دختر|صغیر|مشترک|متعاقباً|مکلف|مذکور|محترم|محکوم|اینجانب|موظف)(?!\w)',t[a:]):continue
        if ORG.match(t,a):
            end=min(len(t),a+110);sep=REP.search(t,a,end)
            if sep:end=sep.start()
            cut=ORG_TAIL.search(t,a,end)
            if cut:end=cut.start()
            ov=re.search(r'[،؛;|:.\n\d]| +(?:به|دارای|با|را|شناسه|شماره|در|توسط|مقیم|واقع|ساکن|طبق|جهت|مبنی)\s',t[a:end])
            if ov:end=a+ov.start()
            a,end=strip(t,a,end)
            if end>a and len(t[a:end].split())>=2:
                add(a,end,'org','org_context',100,':' not in m[0],raw_role)
                seeds.append((s[a:end],base+a,base+end,'org'))
            continue
        end=person_end(raw,a,min(len(s),a+84))
        if end<=a:continue
        words=raw[a:end].split()
        if not words:continue
        definite=raw_role in ('نامپدر','ناممادر','پدر','فرزند') or (len(words)>=2 and (':' in m[0] or raw_role in ('مرحوم','مرحومه','شادروان','اینجانب','مورث','متوفی','بهطرفیت','بهوکالتاز','بهنمایندگیاز')))
        # A courtesy title and both parts of a plausible full name are independent
        # evidence. An isolated given name or suffix cannot trigger this decision.
        titled = prefix is not None or raw_role in ('آقای','اقای','خانم','جنابآقای','سرکارخانم')
        if titled and len(words)==2 and compact(words[0]) in GIVEN and (
            SUFFIX.fullmatch(compact(words[1])) or (len(compact(words[1]))>=4 and compact(words[1]).endswith('ی'))):
            definite=True
        if raw_role in ('اینجانب','بهطرفیت','بهوکالتاز','بهنمایندگیاز') and len(words)>2:
            if not titled and not any(compact(v) in GIVEN for v in words[:2]):
                definite=False
        if len(words)>4 or len(compact(s[a:end]))<2:definite=False
        if len(words)==1 and raw_role in ('بهنام','بهنمایندگی','باوکالت') and not prefix and ':' not in m[0]:continue
        tag='father' if raw_role in ('فرزند','نامپدر','ناممادر') else 'name_context'
        add(a,end,'person',tag,90 if definite else 72,not definite,raw_role)
        if len(words)>=2 and definite:seeds.append((s[a:end],base+a,base+end,'person'))
        # Continue only across coordinated names, never across a sentence.
        tail=end
        for _ in range(16):
            sep=re.match(r'(?:\s+و\s+|\s*[,،]\s*(?:و\s+)?)',t[tail:])
            if enumerated:sep=LIST_MARK.match(t,tail)
            if not sep:break
            start=sep.end() if enumerated else tail+sep.end()
            relationship=KINSHIP.match(t,start)
            if relationship:start=relationship.end()
            if start>=len(t) or PREFIX.match(t,start) or ORG.match(t,start):break
            if re.match(r'(?:هر\s+(?:دو|سه|چهار)|همگی|هردو|هرکدام)(?!\w)',t[start:start+24]):break
            last=person_end(raw,start,min(len(t),start+75),4)
            if len(s[start:last].split())<2:break
            add(start,last,'person','co_party',91,True,raw_role)
            tail=last
    # Match ezafe forms without losing the source offsets.
    t=re.sub(r'(?<=ه)[ِٔ](?=\s)',' ',t).replace('ۀ','ه')
    searchable=re.sub(r'(?<!\w)([خکپط])\.(?=\s)',r'\1 ',t)
    def addr(a,incident,explicit):
        if explicit:
            qualifier=A_QUALIFIER.match(t,a)
            if qualifier:a=qualifier.end()
            if A_NOT_VALUE.match(t,a):return a
        cut=ENDADDR.search(searchable,a,len(t))
        b=cut.start() if cut else len(t)
        boundary=A_BREAK.search(searchable,a,b)
        if boundary:b=boundary.start()
        a,b=strip(t,a,b)
        if b<=a or compact(t[a:b]) in EMPTY or re.match(r'(?:دقیق|نامعلوم|نامشخص|مجهول)(?!\w)',t[a:b]) or not TOKEN.search(t,a,b):return a
        markers=STREET_MARK.findall(t,a,b)
        if not explicit and len(markers)<2:return a
        if not explicit:
            prefix=re.search(r'(?<!\w)(?:استان\s+\S+[، ,]+)?(?:شهر\s+)?[آ-ی]{3,15}[،,]\s*$',t[max(0,a-38):a])
            if prefix:
                start=max(0,a-38)+prefix.start()
                if compact(t[start:a]).strip('،,') not in STOP:a=start
        contextual=not explicit and bool(re.search(r'(?:مرسوله|ارسال|تحویل|ابلاغ|مراجعه|ارسالی|انتقال|مقصد|ارسال شد|به|در)\s*$',t[max(0,a-44):a]))
        review=contextual or incident or len(markers)<1 or b-a>250 or (not explicit and not re.search(r'\d',t[a:b]))
        if explicit and not incident and compact(s[a:b]) in CITY and re.search(r'(?:نشانی|آدرس|اقامتگاه|ساکن|مقیم)(?:\s+(?:خواهان|خوانده))?\s*[:：]\s*$', t[max(0,a-40):a]):
            review=False
        add(a,b,'address','incident' if incident else 'delivery' if contextual else 'address_context',103 if explicit else 96,review)
        return b
    until=-1
    for m in ADDRESS.finditer(t):
        if m.start()<until:continue
        until=addr(m.end(),bool(re.search('حادثه|بزه|تصادف|جرم|نزاع',m['which'])),True)
    until=-1
    for m in STREET.finditer(t):
        if m.start()<until:continue
        until=addr(m.start(),False,False)
    for m in PLATE.finditer(t):
        hint=t[max(0,m.start()-40):m.start()]
        obvious=bool(re.search('ایران|IR',m[0],re.I) or re.search('خودرو|اتومبیل|انتظامی|پلاک|ماشین|موتور',hint))
        if not obvious and re.search(r' (و|تا) ',m[0]):continue
        add(*m.span(),'plate','vehicle',135,not obvious)
    for m in PLATE_SHORT.finditer(t):add(*m.span(1),'plate','plate_short',78,True)
    for m in EXTRA_IDS.finditer(raw):
        f=label(m['label'])
        if f not in ('national','orgid','postal','card','phone','iban'):continue
        n=sum(c.isdigit() for c in m['value'])
        if n not in {'national':(10,),'orgid':(11,),'postal':(10,),'card':(16,),'phone':(7,8,10,11,12,14),'iban':(24,)}[f]:
            if t[m.end():m.end()+3].strip()[:1].isdigit():continue
            add(*m.span('value'),f,'irregular',80,True)
        elif f in ('national','postal','orgid','card','iban'):add(*m.span('value'),f,'explicit_id',120)
    return out,seeds

def one_edit(x,y):
    if abs(len(x)-len(y))>1:return False
    if len(x)==len(y):return sum(a!=b for a,b in zip(x,y))==1
    if len(x)<len(y):x,y=y,x
    i=next((i for i,(a,b) in enumerate(zip(x,y)) if a!=b),len(y))
    return x[i+1:]==y[i:]

# Match a known first name plus initial and suffix, within one line only.
SHORT_NAME=re.compile(r'(?<![\w\u200c])([آ-ی]{2,24})[ \t]+([آ-ی])[.٫…][ \t\u200c]{0,4}([آ-ی]{2,18})(?![\w\u200c])')

def links(text,seeds,families=()):
    """Word boundaries and a private index per document. No global replacement."""
    from collections import defaultdict
    aliases={};strong={};surnames=set();approx=defaultdict(set);out=[]
    def surname(v):
        if len(v)>2 and v not in STOP|ROLES and v not in {'نام','حقوقی','مدنی','اسلامی','ایران','عمومی','قانون','شرکت'}:
            surnames.add(v)
            if len(v)>=5:
                for i in range(len(v)+1):approx[v[:i]+v[i+1:]].add(v)
    short=set()
    for name in families:surname(compact(name))
    for value,a,b,k,*extra in seeds:
        word=compact(value)
        if len(word)<4 or len(word)>90:continue
        key=k,word
        if key not in strong:strong[key]=len(strong)+1
        aliases[a,b]=key
        if extra:aliases[tuple(extra)]=key
        chunks=value.split()
        if k=='person' and len(chunks)>=2:
            family=compact(' '.join(chunks[1:]))
            surname(family)
            if 4<=len(family)<=40:
                for size in range(2,min(len(family)-2,18)+1):
                    short.add((compact(chunks[0]),family[0],family[-size:]))
            if extra:surname(compact(text[extra[0]:extra[1]]))
    if short:
        for m in SHORT_NAME.finditer(text.translate(DIGITS)):
            if m.groups() in short:
                out.append(Signal(*m.span(),'person','short_family',110,True,source='link'))
    if not strong and not surnames:return out,aliases
    by_name=defaultdict(set)
    for k,name in strong:by_name[name].add(k)
    tokens=list(TOKEN.finditer(text))
    for i,m in enumerate(tokens):
        if (m.start() and text[m.start()-1].isalnum()) or (m.end()<len(text) and text[m.end()].isalnum()):continue
        fragment=''
        for j in range(i,min(i+8,len(tokens))):
            if j!=i and not re.fullmatch(r'[ \t\u200c\u200d\u200e\u200f]+',text[tokens[j-1].end():tokens[j].start()]):break
            fragment+=compact(tokens[j][0])
            if len(fragment)>90:break
            end=tokens[j].end()
            if end<len(text) and text[end].isalnum():continue
            if fragment in by_name:
                types=by_name[fragment]
                k=sorted(types)[0]
                out.append(Signal(m.start(),end,k,'linked',112,len(types)!=1,source='link'))
                aliases[m.start(),end]=(k,fragment)
            elif fragment in surnames:
                out.append(Signal(m.start(),end,'person','surname',43,True,source='link'))
            elif j==i and 4<=len(fragment)<=24 and fragment not in STOP|ROLES:
                candidates=set()
                for pos in range(len(fragment)+1):
                    candidates.update(approx.get(fragment[:pos]+fragment[pos+1:],()))
                    if len(candidates)>40:break
                if any(one_edit(fragment,w) for w in sorted(candidates)[:40]):
                    out.append(Signal(m.start(),end,'person','similar',39,True,source='link'))
    return out,aliases


# Context variants in letters, judgements, company descriptions and accident reports.
PERSON_TITLE=re.compile(r'(?<![\w\u200c])(?:قیم(?: صغیر)?|وکیل(?: تسخیری)?(?: متهم)?|نماینده(?: قانونی)?(?: محکوم له| محکوم علیه)?|مدیر عامل|مدیرعامل|کارشناس(?: رسمی(?: دادگستری)?| منتخب)?|خوانده ردیف (?:اول|دوم|سوم|چهارم)|مهندس|دکتر|شاهد(?: اول| دوم)?|مطلع|وارث|زوج|زوجه|مرحومه?|موکل|متوفی|اصالتا از طرف)(?!\w)[,\s:،\-]+')
ORGANIZATION=re.compile(r'(?<!\w)(?:شرکت|موسسه|مؤسسه|بانک|سازمان|بیمه|دادگستری\s+استان|کارخانه|گروه|دانشگاه|انجمن|شهرداری|بنیاد|تعاونی|اداره\s+(?:کل|ثبت))\s+(?!ها(?:ی)?\b|در\s|و\s|به\s|از\s|امور\s|کردن\b|نمودن\b)')
ORG_END=re.compile(r'[\n؛;،,|:\d.]| +(?:نماینده|به|مکلف|واقع|طبق|توسط|در|از|را|با|دارای|شماره|شناسه|بهترین|علیه|منعقد|پرداخت|صادر|نامه|کرد|نموده|می|تحویل|مقرراتی|تماس|موضوع|انجام|ارسال|درخواست|تقاضا|اعلام|مراجعه|دادخواست|رسیدگی|مقرر|اقدام)(?!\w)| +و +(?!املاک|نقل|صنعت|توسعه|معادن|تجارت|معدن)')
PRIVATE_NUM=re.compile(r'(?<!\w)(?P<tag>(?:دادنامه|دادنامه\s+صادره|حکم|رأی|رای)\s*(?:به\s*)?شماره|دادنامه|کلاسه(?:\s+پرونده)?|پرونده(?:\s+(?:به\s+)?(?:شماره|کلاسه))?|شماره\s*کلاسه|بایگانی(?:\s+شماره)?)\s*[:：\-]?\s*(?P<val>\d{2,30}(?:[\-/]\d{1,24}){0,4})(?!\d)')
OPINION=re.compile(r'(?:نظریه\s*(?:ی\s*)?مشورتی|ر[اأ]ی\s*وحدت\s*رویه|آرای\s*وحدت\s*رویه)\s*(?:(?:به\s*)?شماره|ش\.?)?\s*[:：]?\s*(\d{1,6}(?:[/\-]\d{1,6}){0,4})(?!\d)(?:\s*(?:مورخ|تاریخ)\s*[:：]?\s*(\d{2,4}[./-]\d{1,2}[./-]\d{2,4}))?')
NEAR_PLACE=re.compile(r'(?<!\w)(?:(?:متولد|مقیم|ساکن|مراجعه به|عازم|اهل|استان|شهرستان|شهر|روستای|از اهالی|به مقصد|ساکن شهر|واقعه در|اقامتگاه در|اقامت در|واقع در|صادره از)\s+|(?:خواهان|خوانده|شاکی|متهم|حادثه|تصادف)\s+در\s+)([آ-ی]+(?:\s+[آ-ی]+)?)(?=[\s،.؛]|$)')
# A short payee indicated by both a payment phrase and a closing verb.
PAYEE=re.compile(r'(?<!\w)(?:به\s+حساب|به\s+کارت)\s+(?:آقای\s+|خانم\s+)?(?P<who>[آ-ی]{2,28}(?:[ \t]+[آ-ی]{2,28}){1,3}?)\s+(?:واریز|منتقل|پرداخت|حواله)(?!\w)')
def additional(s,base):
    signals=[];seeds=[];t=pretty(s);raw=s.translate(DIGITS)
    for m in OPINION.finditer(t):
        for i in (1,2):
            if m[i]:
                a,b=m.span(i)
                signals.append(Signal(base+a,base+b,'law','public_reference',195,source='protection'))
    for m in PRIVATE_NUM.finditer(t):
        a,b=m.span('val')
        kind='archive' if 'بایگانی' in m['tag'] else 'case' if 'پرونده' in m['tag'] or 'کلاسه' in m['tag'] else 'judgment'
        signals.append(Signal(base+a,base+b,kind,'identifier',129,source='context'))
    for m in PAYEE.finditer(t):
        from persiandeid.core.identity_sections import parse_person
        a,b=m.span('who')
        if parse_person(s[a:b]) and not set(t[a:b].split()) & {'بانکی','سپرده','پس','انداز','جاری','مشترک','صندوق','مقصد','جاری','مذکور','دولتی','تجاری','قضایی','دادگستری','مربوطه','مربوط','اداره','جمهوری','بیت','المال','خزانه'}:
            signals.append(Signal(base+a,base+b,'person','payee_hint',58,True))
    for m in PERSON_TITLE.finditer(t):
        a=m.end()
        if t[a:a+1] in ('«','"'):a+=1
        prefix=PREFIX.match(t,a)
        if prefix:a=prefix.end()
        b=person_end(raw,a,min(a+80,len(raw)))
        if b<=a or label(s[a:b]) or ORG.match(t,a) or compact(s[a:b]) in STOP|EMPTY:continue
        if len(s[a:b].split())<2:continue
        signals.append(Signal(base+a,base+b,'person','name_context',76,True))
    for m in ORGANIZATION.finditer(t):
        bound=ORG_END.search(t,m.end())
        limit=bound.start() if bound else len(s)
        cut=ORG_TAIL.search(t,m.end(),limit)
        a,b=strip(s,m.start(),cut.start() if cut else limit)
        if b<=m.end() or len(t[a:b].split())>9 or compact(s[m.end():b]) in EMPTY|STOP:continue
        signals.append(Signal(base+a,base+b,'org','org_context',81,True))
    for m in NEAR_PLACE.finditer(t):
        a,b=m.span(1)
        if A_NOT_VALUE.match(t,a) or m[1].split()[0] in STOP or m[1].split()[0] in ('مورد','مرکز','حال','خصوص','محل','قانون','دفتر','شرکت','زمان','روز','اثر','صورتی','آن','جلسه','عدم','مرحله','جریان'):continue
        if len(m[1].split())>1 and m[1].split()[1] in STOP|{'اقامت','واقع','مسئول','مراجعه','تغییر','حضور','اعلام','مبادرت','حین','ساکن','سکونت','تشکیل'}:b=a+len(m[1].split()[0])
        signals.append(Signal(base+a,base+b,'address','place',55,True))
    return signals

def vertical_labels(pieces,starts):
    # Adjacent plain paragraphs (or lines) such as a label followed by the value.
    for i,caption in enumerate(pieces[:-1]):
        tag=label(caption) or ('role' if compact(caption).strip(':') in ('طرفقرارداد','معترضثالث','کارشناسمنتخب','شخصاول') else '')
        if tag not in ('role','person','first','family','father','address','incident','org'):continue
        v=pieces[i+1].strip()
        if not v or len(v)>170 or label(v) or ':' in v or v.startswith('['):continue
        if tag in ('role','first','family','father','person') and non_person_value(v):continue
        if tag in ('incident','address') and A_NOT_VALUE.match(pretty(v)):continue
        j=pieces[i+1].find(v)
        a=starts[i+1]+j
        if tag in ('incident','address'):
            yield Signal(a,a+len(v),'address','incident' if tag=='incident' else 'address_context',88,True)
        elif ORG.match(v) or tag=='org':
            yield Signal(a,a+len(v),'org','org_context',83,True)
        elif len(v)<=65 and person_end(v,0,len(v))==len(v):
            yield Signal(a,a+len(v),'person','label_name',83,tag=='role' and len(v.split())==1)


# Conservative hints are review-only. A familiar forename, locality or family
# suffix is never enough to remove text without a decision.
GIVEN=set('''رضا علی امیر محمد احمد محمود مجید امین امیررضا حسن حسین مهدی فرهاد حمید هادی اسماعیل احسان امید بهرام بابک سپهر
امیرحسین امیرعلی امیرعباس محسن سعید سجاد پیمان مصطفی سید کیان کیوان کامران کاوه کیارش سامان آرش آرمان
سینا یاسر رضا آرین آبتین فرزاد علیرضا عباس امیرمحمد امیرحسن محمدحسین محمدرضا سروش ایمان داود رسول پارسا اشکان
نگار نیما سیاوش سهیل مریم زهرا نیلوفر لیلا آتنا مهتاب پریسا سارا نازنین مونا پریا الهام فاطمه مهسا نرگس ناهید
مهناز محدثه سحر آوا باران شهرزاد رؤیا رویا یاسمن ریحانه آیدا آزاده نسرین فریبا سمیرا ندا زینب مژگان شبنم افسانه شقایق
رها روشنک کیمیا بهار نرگس ستاره سپیده تینا فاطمه مائده مریم نیایش معصومه مریم زهرا ترانه زهره نیکی هانیه الناز پریناز'''.split())
SUFFIX=re.compile(r'^.{2,}(?:زاده|نژاد|نیا|پور|فر|وند|یان|زاد|راد|منش|دوست|جو|خواه|لو|بخش|پناه|کیا|سرشت|پرور|هاشمی|خانی|فرد|نشان|مقدم)$')
CITY=set('''تهران کرج مشهد اصفهان شیراز تبریز اهواز قم کرمانشاه سنندج ساری رشت یزد اردبیل کرمان بندرعباس زنجان قزوین اراک همدان
ارومیه بوشهر یاسوج زاهدان گرگان بجنورد ایلام شهرکرد خرم‌آباد خرمآباد بیرجند سمنان کاشان کرمان ملایر بابل آبادان قشم کیش
ساوه ورامین شهریار نیشابور لاهیجان بندرانزلی نجف‌آباد پردیس شهریار پاکدشت گیلان اصفهان خوزستان قزوین البرز مشهد هرمزگان فارس'''.split())
CITY={compact(x) for x in CITY}
EXCLUDE=set('''درخواست تقاضای رسیدگی سند طرف صورت موصوف شرایط مذکور جرم عادی قاضی شکایت هزینه امضا طبق سابق جدید خواستار خواسته ابتدا قرارداد
نامه مبلغ رای نامه اقدام شماره تصمیم مدنی مدرک درخواستی مورد پرداخت گزارش دستور دریافت مدارک انجام شده عمومی وکالت اقرار صادره حال لازم
پیشین حقوقی اصل ماده دوم سوم مرحله فقدان ملزم دادخواست سند قانون موضوع مشترک نظر تغییر مقررات مقرراتی قبول امضا نام انتخاب رای نظریه اول سوم
مکلف دادگاه همان مزبور تحویل احراز مراجعه دادسرا تسلیم محل دادخواست دفاع تقدیم وکیل فوق عدالت توافق مقتضی اعتراض ارجاع اظهار تعهد پرونده زمان جلسه
احترام تحریر مسئول داده ارائه مفاد مطابق ادعا دادنامه سایر محترم امکان سازش مدنی ثبتی مورد قانونی به‌موجب دادگاه طرفین فرزند مجهول'''.split())
STOP.update(EXCLUDE|{'مدعی','منکر','پایه','تسخیری','مقابل','محترم','محکوم','مبنی','علم','درباره','منظور','تعیین','بیان','بدون','ضمن','شهر','استان','مدارک','روستا','تلفن','شماره','خیابان','سمت','اهل','شناسه'})
def loose(s,base):
    words=list(TOKEN.finditer(s))
    for j,m in enumerate(words):
        v=compact(m[0])
        if v in CITY:
            before=pretty(s[max(0,m.start()-32):m.start()])
            if re.search(r'(?:\b(?:در|به|از|مقیم|اهل|واقع|محل|مقصد|شهر|استان|نشانی|آدرس|ساکن|دادگستری|دادگاه|اقامتگاه|روستای|شهرستان)|شعبه\s*\d*)[\s:،]+$',before):
                yield Signal(base+m.start(),base+m.end(),'address','place',70,True)
        if j+1>=len(words) or v in STOP|ROLES or len(v)<2:continue
        n=words[j+1]
        if not re.fullmatch(r'[ \t]{1,6}',s[m.end():n.start()]):continue
        last=compact(n[0])
        if last in STOP|ROLES|EMPTY or len(last)<2 or len(last)>25:continue
        if v not in GIVEN and not (SUFFIX.fullmatch(last) and '\u200c' in n[0]):continue
        if v in ('شرکت','سازمان','موسسه','قانون','طبق','مدنی','بانک','مؤسسه','خیابان','دانشگاه','گروه'):continue
        following=pretty(s[n.end():n.end()+28])
        if v in GIVEN and (SUFFIX.fullmatch(last) or last.endswith('ی') or '\u200c' in n[0] or
            re.match(r'[\s،]+(?:با|علیه|در|به|دادخواست|نسبت|حاضر|درخواست|مراجعه|تقاضا|اعلام|خواستار|مکلف|وجه|متعهد|امضا|اقدام|اقرار|مبلغ|فرزند|متولد|بابت|از|طرف|مقیم)\b',following)):
            yield Signal(base+m.start(),base+n.end(),'person','name_hint',53,True)
        elif SUFFIX.fullmatch(last) and '\u200c' in n[0]:
            yield Signal(base+m.start(),base+n.end(),'person','name_hint',45,True)
    for m in re.finditer(r'(?<!\w)([آ-ی]+)\s+(?:از|علیه)\s+([آ-ی]+)\s+(?:شکایت|اقامه\s*دعوی|دادخواست)',s):
        if m[1] in GIVEN and m[2] in GIVEN:
            for i in (1,2):yield Signal(base+m.start(i),base+m.end(i),'person','name_hint',55,True)



SPLIT_FIELD=re.compile(r'(?<!\w)(نام(?:\s*خانوادگی)?|فامیل)\s*[:：]\s*$')
def linked_sources(text, signals, seeds, families):
    """Expand vertical and consecutive first/family fields. Do not mix parties.
    Ambiguous introductions supply review suggestions only, never automatic deletion.
    """
    primary={(a,b) for _,a,b,k,*_ in seeds}
    soft=[]
    pending=None
    pending_family=None
    for hit in sorted(signals,key=lambda h:(h.a,h.b)):
        if hit.field!='person' or hit.source not in ('context','legal_context'):continue
        a,b=hit.a,hit.b
        value=text[a:b]
        words=value.split()
        if not words or len(words)>5 or '\n' in value or any(compact(v) in STOP|ROLES for v in words):continue
        if hit.rule=='label_name' and not hit.review and len(words)>=2 and (a,b) not in primary:
            seeds.append((value,a,b,'person'))
            primary.add((a,b))
        if hit.rule in ('name_context','co_party','label_name') and hit.review and len(words)>1:
            if len(compact(value))>=6 and not re.search(r'[،؛:0-9۰-۹]',value):
                soft.append((value,a,b,'person'))
        if hit.rule not in ('name_context','label_name') or hit.review:continue
        tag=SPLIT_FIELD.search(pretty(text[max(0,a-34):a]))
        if not tag:continue
        field='first' if compact(tag[1])=='نام' else 'family'
        if field=='first':
            if pending_family and 0<=a-pending_family[2]<=44 and re.fullmatch(
                    r'[،,؛;\t |]*\n?[،,؛;\t |]*نام[ \t]*[:：][ \t]*',pretty(text[pending_family[2]:a])):
                seeds.append((value+' '+pending_family[0],a,b,'person',pending_family[1],pending_family[2]))
                pending=None
            else:pending=(value,a,b)
            pending_family=None
        else:
            families.append(value)
            pending_family=(value,a,b)
            if pending and 0<=a-pending[2]<=44 and re.fullmatch(
                    r'[،,؛;\s|]*(?:نام\s*خانوادگی|فامیل)\s*[:：]\s*',pretty(text[pending[2]:a])):
                seeds.append((pending[0]+' '+value,pending[1],pending[2],'person',a,b))
                pending=None
                pending_family=None
    full,aliases=links(text,seeds,families)
    if soft:
        proposed,_=links(text,soft)
        sources={(a,b) for _,a,b,_ in soft}
        for h in proposed:
            if h.rule=='linked' and (h.a,h.b) not in sources:
                full.append(Signal(h.a,h.b,'person','repeat_hint',66,True,source='link'))
            elif h.rule=='surname' and len(compact(text[h.a:h.b]))>=4:
                full.append(h)
    return full,aliases
