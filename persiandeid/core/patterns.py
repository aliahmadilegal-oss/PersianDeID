"""PersianDeID Regex Engine v0.1: candidates only; never redacts or validates IDs."""
from dataclasses import dataclass
from persiandeid.core.phone import phones
import re

DIGITS = str.maketrans('۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩يك', '01234567890123456789یک')
LEFT, RIGHT = r'(?<![0-9])', r'(?![0-9])'

@dataclass(frozen=True)
class Rule:
    id: str
    types: tuple[str, ...]
    pattern: str
    evidence: str = 'shape_only'

# Generic shapes deliberately carry ambiguous entity types, not assertions.
RULES = [
    Rule('R01', ('NATIONAL_ID','POSTAL_CODE','BANK_ACCOUNT','UNKNOWN_NUMBER'), LEFT+r'[0-9]{10}'+RIGHT),
    Rule('R02', ('MOBILE','ORGANIZATION_ID','UNKNOWN_NUMBER'), LEFT+r'[0-9]{11}'+RIGHT),
    Rule('R04', ('CASE_ID','JUDGMENT_ID','UNKNOWN_NUMBER'), LEFT+r'[0-9]{18}'+RIGHT),
    Rule('R05', ('BANK_CARD','UNKNOWN_NUMBER'), LEFT+r'[0-9]{16}'+RIGHT),
    Rule('R06', ('BANK_CARD','UNKNOWN_NUMBER'), LEFT+r'[0-9]{4}(?:[ \-][0-9]{4}){3}'+RIGHT),
    Rule('R07', ('IBAN_NUMERIC_PART','UNKNOWN_NUMBER'), LEFT+r'[0-9]{24}'+RIGHT),
    Rule('R08', ('IBAN',), r'(?<!\w)IR[ \t]*(?:[0-9][ \t\-]*){23}[0-9](?![0-9])', 'iban_prefix'),
    Rule('R09', ('EMAIL',), r'(?<![\w.+-])[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}(?![\w-]|\.[A-Za-z])'),
]
# Surface-label anchors only; this is not the independent Legal Context Engine.
LABELS = [
    ('R10','NATIONAL_ID',r'(?:کد|شماره)[ \u200c]*ملی',r'[0-9]{10}'),
    ('R11','POSTAL_CODE',r'کد[ \u200c]*پستی',r'[0-9]{10}'),
    ('R13','CASE_ID',r'شماره[ \u200c]*پرونده',r'[0-9]{18}'),
    ('R14','JUDGMENT_ID',r'شماره[ \u200c]*دادنامه',r'[0-9]{18}'),
    ('R15','ARCHIVE_ID',r'(?:شماره[ \u200c]*)?بایگانی',r'[0-9]{6,7}'),
    ('R16','BANK_ACCOUNT',r'شماره[ \u200c]*حساب(?:[ \u200c]*بانکی)?',r'[0-9]{9,13}'),
    ('R17','BANK_CARD',r'شماره[ \u200c]*کارت(?:[ \u200c]*بانکی)?',r'(?:[0-9]{4}(?:[ \-][0-9]{4}){3}|[0-9]{16})'),
    ('R18','IBAN',r'(?:شماره[ \u200c]*)?شبا',r'(?:IR[ \t]*)?[0-9]{24}'),
    ('R19','ORGANIZATION_ID',r'شناسه[ \u200c]*ملی',r'[0-9]{11}'),
    ('R20','REGISTRATION_ID',r'شماره[ \u200c]*ثبت',r'[0-9]{6}'),
    ('R21','PROPERTY_REGISTRATION',r'پلاک[ \u200c]*ثبتی',r'[0-9]{1,6}(?:[ \t]*/[ \t]*[0-9]{1,6})?'),
    ('R22','BIRTH_CERTIFICATE_ID',r'شماره[ \u200c]*شناسنامه',r'[0-9]{1,10}'),
    ('R23','PRESERVE_AMOUNT',r'مبلغ|بهای[ \u200c]*خواسته',r'[0-9]+(?:[ /,،٬٫.]+[0-9]+)*'),
    ('R24','PRESERVE_LAW_ARTICLE',r'ماده',r'[0-9]{1,4}'),
    ('R25','REVIEW_DATE',r'تاریخ',r'(?:[0-9]{4}/[0-9]{1,2}/[0-9]{1,2}|[0-9]{1,2}/[0-9]{1,2}/[0-9]{4})'),
    ('R27','EMAIL',r'ایمیل|پست[ \u200c]*الکترونیک(?:ی)?|e-?mail',r'[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}(?![\w-]|\.[A-Za-z])'),
    ('R28','NATIONAL_ID',r'(?:کد|شماره)[ \u200c]*ملی',r'[0-9]{3}[ \-][0-9]{6}[ \-][0-9]'),
    # Conventional personal vehicle plate candidate; actual corpus layout is unverified.
    ('R26','VEHICLE_PLATE',r'(?:شماره[ \u200c]*)?پلاک(?:[ \u200c]*خودرو)?',r'[0-9]{2}[ \t]*[آ-ی][ \t]*[0-9]{3}[ \t]*(?:ایران[ \t]*)?[0-9]{2}'),
]
for rid, entity, label, value in LABELS:
    RULES.append(Rule(rid,(entity,),r'(?<!\w)(?:'+label+r')(?!\w)[ \t:：]*(?P<value>'+value+r')(?![0-9])', 'surface_label'))
COMPILED = [(r, re.compile(r.pattern,re.I)) for r in RULES]

def detect(block):
    """Produce evidence records with half-open normalized and raw spans; no raw values."""
    text=block['normalized_text'].translate(DIGITS)
    offsets=block['normalized_to_raw']
    if len(text)!=len(offsets):
        raise ValueError('offset_mapping_mismatch')
    out=[]
    for rule, pattern in COMPILED:
        for match in pattern.finditer(text):
            a,b=match.span('value') if 'value' in pattern.groupindex else match.span()
            out.append({'rule_id':rule.id,'types':list(rule.types),'evidence':rule.evidence,
                        'normalized_span':[a,b],'raw_span':[offsets[a][0],offsets[b-1][1]]})
    for a,b,kind,tagged in phones(text):
        out.append({'rule_id':'R12' if tagged else 'R03','types':[kind],
                    'evidence':'surface_label' if tagged else 'mobile_prefix' if kind=='MOBILE' else 'area_prefix',
                    'normalized_span':[a,b], 'raw_span':[offsets[a][0],offsets[b-1][1]]})
    return sorted(out,key=lambda h:(h['normalized_span'][0],h['normalized_span'][1],h['rule_id']))
