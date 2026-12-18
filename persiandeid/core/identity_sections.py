"""Bounded identity sections for Persian forms. No shared entity list.

Position math is in Unicode code points in the canonical text. A direct field
has priority. Inferred columns, single surnames and weak repeats are reviewed.
"""
from collections import Counter
from dataclasses import dataclass
import re
from persiandeid.core.context08 import (Signal, compact, pretty, strip, label, PREFIX, STOP, ROLES,
                       GIVEN, EMPTY, TOKEN, ORG, CITY, non_person_value)
from persiandeid.core.intake import InputError

NAMES={'role','first','family','father','person'}
BULLET=re.compile(r'^(?:\s*\(?([0-9]{1,3})\s*[-–—‑−ـ.،):/]\s*|\s*[•●▪*–—-]\s*)')
ORDINAL=re.compile(r'(?:ردیف)?(?:اول|دوم|سوم|چهارم|پنجم|ششم|هفتم|هشتم|نهم|دهم|یکم|\d{1,3})$')
LABEL_EDGE=re.compile(r'[:：|=]')
EXTRA_ROLES={'متهمین','متهمان','مشتکیعنهم','مشتکیعنها','شاکیان','شاکیه','مدعیخصوصی',
             'طرفشکایت','طرفینشکایت','خواندگان','خواهانان','اشخاص','گواهان','شهود','مطلعین',
             'محکومعلیهم','محکومین','شکات','طرفینپرونده','طرفیندعوا','وراث'}
HEADER_WORDS={'نامونامخانوادگی','ناموفامیل','اسامی','هویت','مشخصات','مشخصاتهویتی'}
BARRIERS=set('''خلاصه دادسرا دادگاه موضوع شکایت شکواییه دفاع اتهام محاکمه پرونده خواسته دلایل ادله دفاعیات گردشکار وکیل
سکونت اقامت نشانی آدرس خیابان بلوار کوچه میدان پلاک آپارتمان منزل ساختمان واحد شهر استان شهرستان روستا
دادستان ریاست شعبه دادگاهها مرجع مقام کلانتری استشهادیه تصویر مصدق رونوشت ضمیمه هزینه دادرسی ضمانت متن
محترم رسیدگی اقامه محکومیت مشتکی دادنامه صدور اجرا اعتراض معترض اظهارات امضا امضاء مهر ابلاغ صورتجلسه
شرح گزارش احتراما التماس قرار برگ اظهارنامه تنظیم رسمی تعهد حکم تحصیل مال غیر کلاهبرداری اتهامات
عادی قانونی فاقد دارای شاغل تبعه تابعیت ایرانی ملی پستی فرزند شماره اطلاعات آقای آقا خانم تلفن همراه
اعتبار رسید حکم سوابق سایر مشخصات مجازات ساکن شغل نشانی بزه جرم کد تاریخ ساعت سن محل وقوع
طبق مستند مستنداً وفق مورد تقاضای خواهشمند سابقه سابقه‌دار نفر اشخاص اصل سند کلاسه مدارک یادشده
اینجانبان اینجانبه بهداشتی تماس مالکین ذیل تقاضامندم اخذ رساند مجهول مجهول‌المکان ممنوع‌الخروج متواری زن مرد
شرکت کارخانه کارگاه مؤسسه موسسه اداره سازمان موسسات دفتر بانک فروشنده فروشگاه دانشگاه خدمات مهندسی مشاغل
خودرو قرارداد اجاره رسیدگی تحت جبران خسارت بازنشسته خانه‌دار آزاد کارگر کارمند تاجر شاغل مدیر پیمانکار سازنده
فعلا پیوست بازداشت زندانی مجرد متاهل متأهل فوت متوفی گواهی انحصار انکار ثالث فرد افراد رسمی
و از با به در را برای که تا این آن هر یک دو سه چهار پنج شش هفت هشت نه ده ردیف دارد بوده اول دوم سوم'''.split())
BARRIERS={compact(t) for t in BARRIERS}|STOP|EMPTY|ROLES|EXTRA_ROLES|CITY
SAFE_NAME=re.compile(r'[آاأإء-غف-یۀؤئـًٌٍَُِّْٔ]+(?:[\u200c\u200d-][آاأإء-غف-یۀؤئـًٌٍَُِّْٔ]+)*')
INTRO=re.compile(r'^(?:مشخصات|اسامی|هویت|نامونامخانوادگی|ناموفامیل)(?:هویتی|کامل)?')

def heading(v):
    if not v or len(v)>96:return ''
    c=compact(v).replace('ٔ','').strip('،:：-.() /|[]')
    if not c:return ''
    if c in HEADER_WORDS-{'مشخصات','هویت','اسامی'}:return 'person'
    core=INTRO.sub('',c)
    who=ORDINAL.sub('',core)
    if who and who in ROLES|EXTRA_ROLES:return 'role'
    if c in ('مشخصاتطرفین','مشخصاتاشخاص','اسامیطرفین','اسامیشهود'):return 'role'
    return label(c)

def line_items(blocks, pieces, starts):
    """Preserve layout boundaries even with inner soft breaks or document parts."""
    for block,part,base in zip(blocks,pieces,starts):
        src=block['source']
        zone=(src.get('part',''),src.get('table',0),src.get('page',0),src.get('in_textbox',False))
        coord=(src.get('row',0),src.get('col',0),src.get('span',1))
        offset=0
        for line in part.split('\n'):
            v=line.strip()
            yield zone,coord,base+offset+len(line)-len(line.lstrip()),v,block.get('_edited_caption',False)
            offset+=len(line)+1

# Preserve the source offsets. These invisible marks only affect the match view.
FORMAT_AS_SPACE=str.maketrans({c:' ' for c in '\u061c\u200b\u200e\u200f\u202a\u202b\u202c\u202d\u202e\u2060\u2066\u2067\u2068\u2069\ufeff'})
FORMAT_DROP={k:None for k in FORMAT_AS_SPACE}
def parse_person(value):
    """A suggested span must occupy an entire short field, not a clause."""
    if len(value)>96 or non_person_value(value):return None
    t=pretty(value).translate(FORMAT_AS_SPACE)
    bullet=BULLET.match(t)
    a,b=strip(t,bullet.end() if bullet else 0,len(t))
    prefix=PREFIX.match(t,a,b)
    if prefix:a=prefix.end()
    a,b=strip(t,a,b)
    if a>=b or ORG.match(t,a,b):return None
    raw=value[a:b].translate(FORMAT_DROP)
    tokens=raw.split()
    if not 1<=len(tokens)<=5 or len(raw)>74 or not all(SAFE_NAME.fullmatch(w) for w in tokens):return None
    canon=tuple(compact(w).replace('ٔ','') for w in tokens)
    for i,w in enumerate(canon):
        # Some common nouns also form the suffix of a compound family name.
        suffix=i>0 and i==len(canon)-1 and w in {'مهر','آزاد','اصل'}
        if len(w)<2 or len(w)>30 or (w in BARRIERS and not suffix):return None
    if len(set(canon))==1 and len(canon)>1:return None
    return a,b,bullet,prefix,canon

@dataclass
class Scope:
    kind:str
    coord:tuple
    count:int=0
    blank:int=0
    crossed:int=0
    free:int=0
    numbered:int=0
    confirmed:int=0
    def move(self,coord):
        """One inference into an adjacent column. Never wander across tables."""
        if coord==self.coord:return True
        old,col,width=self.coord
        row,target,_=coord
        if row==old:
            if target!=col+width:return False
            if self.count:
                if self.crossed or not (self.numbered or self.confirmed>=2):return False
                self.crossed+=1
                self.free=0
        else:
            if row!=old+1 or self.crossed:return False
            if not (col<=target<col+width or target==0 and self.numbered and not self.crossed):
                return False
            if target!=col and self.count:
                if self.crossed:return False
                self.crossed+=1
        self.coord=coord
        return True

def repeated_phrases(text, known, skip):
    """Revisit whole multi-word or distinctive single-word mentions in this file."""
    if not known:return
    maxlen=max(map(len,known))
    recent=[]
    last=0
    for m in TOKEN.finditer(text):
        if not re.fullmatch(r'[ \t\u200c\u200d\u200e\u200f]*',text[last:m.start()]):recent=[]
        last=m.end()
        if (m.start() and text[m.start()-1].isalnum()) or (last<len(text) and text[last].isalnum()):
            recent=[]
            continue
        key=compact(m[0])
        if not key or key in STOP|ROLES:
            recent=[]
            continue
        recent=(recent+[(key,m.start())])[-6:]
        word=''
        for fragment,start in reversed(recent):
            word=fragment+word
            if len(word)>maxlen:break
            if word in known and (start,last) not in skip:
                yield Signal(start,last,'person','section_repeat',52,True,source='identity')
                break

def coordinated_names(v):
    """Only inside an active section. Reject mixed lists and role phrases."""
    if len(v)>160 or non_person_value(v):return []
    sep=list(re.finditer(r'[،,؛;]|(?<=\s)و(?=\s)',v))
    if not 1<=len(sep)<=4:return []
    positions=[0]+[m.end() for m in sep]
    ends=[m.start() for m in sep]+[len(v)]
    parts=[]
    for a,b in zip(positions,ends):
        value=parse_person(v[a:b])
        if not value:return []
        x,y,bullet,prefix,words=value
        if bullet:return []
        parts.append((x+a,y+a,words))
    if any(m[0]=='و' for m in sep) and not all(len(k)>=2 for _,_,k in parts):return []
    return parts

def scan_sections(blocks,pieces,starts,signals,text,grid):
    """Find unlabelled continuations with explicit opening and stopping rules."""
    state=None
    last_zone=None
    occupied={(s.a,s.b) for s in signals}
    explicit_names={(s.a,s.b) for s in signals if s.field=='person' and s.source=='structure' and not s.review}
    known=set()
    stats=Counter()
    added=[]
    last_cell=None
    for zone,coord,origin,v,edited in line_items(blocks,pieces,starts):
        if zone!=last_zone:
            state=None
            last_cell=None
            last_zone=zone
        if not v:
            if state:
                state.blank+=1
                if state.blank>1:state=None
            continue
        # A labelled column in a later row outranks a list inferred from its neighbour.
        tag=heading(v)
        tail=0
        if not tag and len(v)<=150:
            cut=LABEL_EDGE.search(v)
            if cut and heading(v[:cut.start()]) in NAMES:
                tag=heading(v[:cut.start()])
                tail=cut.end()
        row,col,width=coord
        cell_key=zone[1],row,col
        cell=grid.cells.get(cell_key) if row else None
        new_cell=last_cell!=cell_key
        last_cell=cell_key
        if tag:
            if tag not in NAMES or edited and not tail:
                state=None
                continue
            state=Scope(tag,coord)
            stats['headings']+=1
            if not tail:continue
            v=v[tail:]
            origin+=tail
        if not tag and cell:
            if cell.effective and cell.effective not in NAMES:
                state=None
                continue
            if cell.adjacent and new_cell and not cell.effective:
                state=Scope('role',coord,crossed=1,numbered=2)
        if not state:continue
        if not state.move(coord) or state.count>=80:
            state=None
            continue
        value=parse_person(v)
        if not value:
            segments=coordinated_names(v)
            if not segments or state.free>=6:
                state=None
                continue
            for a,b,parts in segments:
                pos=(origin+a,origin+b)
                if pos not in occupied:
                    added.append(Signal(*pos,'person','section_group',79,True,source='identity'))
                    occupied.add(pos)
                    stats['section_group']+=1
                phrase=''.join(parts)
                if len(parts)>1 and len(phrase)>=6:known.add(phrase)
            if len(added)>20000:raise InputError('large')
            state.count+=len(segments)
            state.free+=1
            state.blank=0
            continue
        a,b,bullet,prefix,parts=value
        if bullet:
            state.free=0
            state.numbered+=1
        elif not prefix:
            state.free+=1
            if state.free>6:
                state=None
                continue
        state.blank=0
        state.count+=1
        a+=origin
        b+=origin
        if not state.crossed and (a,b) in explicit_names:state.confirmed+=1
        # A role by itself is weak evidence. Require confirmation for an
        # unlabelled continuation, even if its ending resembles a surname.
        explicit=bool(bullet and (prefix or parts[0] in GIVEN) and 2<=len(parts)<=4 and not state.crossed)
        rule='section_list' if bullet else ('section_cell' if state.crossed else 'section_line')
        if (a,b) not in occupied or explicit:
            added.append(Signal(a,b,'person',rule,88 if explicit else 79,not explicit,source='identity'))
            stats[rule]+=1
            occupied.add((a,b))
        if bullet and bullet[1]:
            x,y=bullet.span(1)
            if (origin+x,origin+y) not in occupied:
                added.append(Signal(origin+x,origin+y,'row','row_number',180,source='protection'))
        phrase=''.join(parts)
        if len(phrase)>=6 and (len(parts)>1 or (not bullet and (state.numbered>=2 or state.confirmed>=2) and phrase not in GIVEN)):
            known.add(phrase)
        if len(added)>20000:raise InputError('large')
    for candidate in repeated_phrases(text,known,occupied):
        added.append(candidate)
        stats['section_repeat']+=1
        if len(added)>20000:raise InputError('large')
    return added,dict(stats)
