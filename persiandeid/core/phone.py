"""Domestic and international Iranian phone patterns, with raw offset mapping."""
import re

# Preserve every character in the source. Fold only for recognizing a phone.
TRANS = str.maketrans('۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩يك＋', '01234567890123456789یک+')
HIDDEN = re.compile(r'[\u061c\u200b-\u200f\u202a-\u202e\u2066-\u2069\ufeff\u00ad]')
SEP = r'[ \t.\-‐‑‒–—−]{0,3}'
def series(n):
    return rf'[0-9](?:{SEP}[0-9]){{{n-1}}}'

COUNTRY = rf'(?:\+{SEP}98|00{SEP}98|\((?:\+|00)?98\)|98){SEP}(?:(?:\(0\)|0){SEP})?'
AREAS = '11|13|17|21|23|24|25|26|28|31|34|35|38|41|44|45|51|54|56|58|61|66|71|74|76|77|81|83|84|86|87'
CELL = rf'(?:{COUNTRY}|0{SEP})(?:\(9[0-9]{{2}}\){SEP}{series(7)}|9{SEP}{series(9)})'
LAND = rf'(?:{COUNTRY}(?:\((?:{AREAS})\)|(?:{AREAS}))|\(0(?:{AREAS})\)|0{SEP}(?:{AREAS})){SEP}{series(8)}'
LOCAL = rf'(?:(?:{AREAS}){SEP}{series(8)}|9{SEP}{series(9)}|{series(8)}|{series(7)})'
LABEL = r'(?<!\w)(?:(?:شماره|شمارهٔ|شمارهی) *(?:ی *)?)?(?:تلفن(?: *(?:همراه|ثابت|تماس|منزل|محل کار|دفتر))?|موبایل|همراه|تماس|تلفکس|فکس|دورنگار|[Tt]el(?:ephone)?|[Mm]obile|[Pp]hone)(?!\w)[ \t:：=\-–]*(?:به *شماره[ :：]*)?'
TAGGED = re.compile(rf'{LABEL}(?P<value>{CELL}|{LAND}|{LOCAL})(?![0-9])',re.I)
BARE = re.compile(rf'(?<![0-9+])(?:{CELL}|{LAND})(?![0-9])')
GUARD = re.compile(r'(?:کد *ملی|کد *پستی|شناسه *ملی|(?:شماره *)?(?:حساب|ثبت|پرونده|کارت|دادنامه|بایگانی|شناسنامه)|مبلغ|بهای خواسته)[ :：=\-]*$')
MONEY = re.compile(r'^[ \t]*(?:ریال|تومان)(?!\w)')
def phones(text):
    cleaned=[]; loc=[]
    for i,c in enumerate(text.translate(TRANS)):
        if not HIDDEN.fullmatch(c):
            cleaned.append(c); loc.append(i)
    folded=''.join(cleaned)
    seen=set()
    for pat,tagged in ((TAGGED,True),(BARE,False)):
        for m in pat.finditer(folded):
            a,b=m.span('value') if tagged else m.span()
            if (a,b) in seen: continue
            if not tagged and (GUARD.search(folded[max(a-45,0):a]) or MONEY.match(folded[b:b+12])): continue
            value=re.sub(r'[^0-9]','',folded[a:b])
            if value.startswith('0098'): value=value[4:]
            elif len(value)>=12 and value.startswith('98'): value=value[2:]
            value=value.lstrip('0')
            seen.add((a,b))
            kind='MOBILE' if len(value)==10 and value.startswith('9') else 'PHONE'
            # Keep the original field type for the legacy labelled R12 rule.
            if tagged and re.fullmatch(r'(?:\+98|0098|0)?[0-9]{7,11}',folded[a:b]): kind='PHONE'
            yield loc[a],loc[b-1]+1,kind,tagged
