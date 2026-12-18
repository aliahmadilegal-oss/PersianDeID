"""PersianDeID Algorithm v0.1: local structural validation, never redaction."""
from collections import defaultdict
import re
from persiandeid.core.patterns import DIGITS

SUPPORTED = {'NATIONAL_ID', 'BANK_CARD', 'IBAN', 'IBAN_NUMERIC_PART', 'MOBILE'}


def national_id(value):
    if re.fullmatch(r'[0-9]{3}[ -][0-9]{6}[ -][0-9]',value):
        value=value.replace(' ','').replace('-','')
    if not re.fullmatch(r'[0-9]{10}', value):
        return 'fail', 'format'
    if len(set(value)) == 1:
        return 'fail', 'repeated_digits'
    r = sum(int(c) * (10-i) for i, c in enumerate(value[:9])) % 11
    return ('pass' if int(value[-1]) == (r if r < 2 else 11-r) else 'fail'), 'mod11'


def bank_card(value):
    if not re.fullmatch(r'(?:[0-9]{16}|[0-9]{4}(?:[ -][0-9]{4}){3})', value):
        return 'fail', 'format'
    digits = value.replace(' ', '').replace('-', '')
    if len(set(digits)) == 1:
        return 'fail', 'repeated_digits'
    total = 0
    for i, c in enumerate(reversed(digits)):
        n = int(c) * (2 if i % 2 else 1)
        total += n - 9 if n > 9 else n
    return ('pass' if total % 10 == 0 else 'fail'), 'luhn'


def iban(value, infer_country=False):
    value = re.sub(r'[ \t-]', '', value.upper())
    assumed = bool(re.fullmatch(r'[0-9]{24}', value))
    if assumed and infer_country:
        value = 'IR' + value
    if not re.fullmatch(r'IR[0-9]{24}', value):
        return 'fail', 'format'
    # ISO-style mod 97, IR -> 1827. Check digit range is 02..98.
    if not 2 <= int(value[2:4]) <= 98:
        return 'fail', 'mod97_assumed_ir' if assumed else 'mod97'
    rearranged = value[4:] + '1827' + value[2:4]
    return ('pass' if int(rearranged) % 97 == 1 else 'fail'), ('mod97_assumed_ir' if assumed else 'mod97')


def mobile(value):
    value=value.replace(' ','').replace('-','')
    return ('pass' if re.fullmatch(r'(?:0|\+98|0098)9[0-9]{9}', value) else 'fail'), 'prefix_and_length'


def validate(kind, value):
    value = value.translate(DIGITS)
    if kind == 'NATIONAL_ID': return national_id(value)
    if kind == 'BANK_CARD': return bank_card(value)
    if kind in {'IBAN', 'IBAN_NUMERIC_PART'}: return iban(value, infer_country=True)
    if kind == 'MOBILE': return mobile(value)
    return 'not_checked', 'no_validator'


def evaluate_block(block, hits):
    """One group per exact span; keep every rule and possible type, even failures.
    Overlapping non-identical spans remain independent. No source values returned.
    """
    groups = defaultdict(list)
    for hit in hits:
        groups[tuple(hit['normalized_span'])].append(hit)
    output = []
    text = block['normalized_text']
    for (a,b), items in sorted(groups.items()):
        if not 0 <= a < b <= len(text): raise ValueError('invalid_span')
        types = sorted({t for h in items for t in h['types']})
        checks = []
        for kind in types:
            evidence = [h for h in items if kind in h['types']]
            status, method = validate(kind, text[a:b])
            checks.append({'type':kind, 'status':status, 'method':method,
                           'explicit_label': any(h['evidence']=='surface_label' for h in evidence)})
        output.append({'normalized_span':[a,b], 'raw_span':items[0]['raw_span'],
                       'rule_ids':sorted({h['rule_id'] for h in items}), 'checks':checks})
    return output
