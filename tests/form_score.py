"""Paired, reproducible word and field checks on synthetic complaint forms.
Run with --app path/to/another/checkout for a paired comparison on identical bytes.
No private filings. Persian test forenames include examples from the fa_IR Faker
documentation (see docs/SOURCES.fa.md). Fixtures are generated in memory.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import sys
from form_sample import package, para, table, cell, row
from word_score import WORD

ROOT=Path(__file__).resolve().parents[1]
# Use only these generated identities in the evaluation, never as detector entries.
FORMS=[
    ('بنیامین','نیایش','محمدپارسا','کوهساری','توانگر نیک'),
    ('مهدیس','مائده','النا','سپهرآرا','مهرگان سپید'),
    ('رها','متین','یوسف','سبزکار','رهسپار فر'),
    ('بهار','ياسمين','کيان','شاه‌پسند','سامان‌پور افشار'),
]
def paragraph(values):
    return ''.join(para(t) for t in values)
def broken(values):
    return para(*sum(([v,'\n'] for v in values),[])[:-1])
def fixtures():
    for index,(a,b,c,x,y) in enumerate(FORMS):
        title=['مشخصات متهم','مشخصات مشتکی‌عنه','مشخصات خوانده','مشخصات شاکی'][index]
        first=['۱- '+a,'۲- '+b,'۳- آقای '+c]
        family=[x,y]
        expected=[a,b,c,x,y]
        ending=['','سازنده و مدیر عامل','','موضوع شکایت: تحصیل مال از طریق نامشروع','مطابق ماده ۲۱۹ قانون مدنی']
        lines=[title,*first,*family,*ending]
        # All input layouts share independently marked identity terms.
        yield 'paragraphs',package(paragraph(lines)),expected
        yield 'line_breaks',package(broken(lines)),expected
        yield 'single_cell',package(table(row(cell(paragraph(lines))))),expected
        yield 'across_cells',package(table(row(title,cell(paragraph(first)),cell(paragraph(family)),'سازنده و مدیر عامل'))+paragraph(ending[2:])),expected
        yield 'breaks_in_cells',package(table(row(title,cell(broken(first)),cell(broken(family)),'تاجر'))+paragraph(ending[2:])),expected
        yield 'vertical_rows',package(table(*(row(v) for v in lines))),expected
        yield 'spanning_cells',package(table(row(cell(para(title),3)),row(cell(paragraph(first),2),cell(paragraph(family))),row(cell(para('شرح شکایت'),3)))+paragraph(ending)),expected
        yield 'two_lists',package(paragraph([title,*first,'',*family,'دلایل و منضمات','تصویر مصدق سند'])),expected
        yield 'headers',package(table(row('مشخصات طرفین','نام','نام خانوادگی','شغل'),row('متهم',a,x,'پیمانکار'),row('متهم',b,y,'کارشناس رسمی'))),[a,b,x,y]
    for title in ['مشخصات متهم','مشخصات شاکی','مشخصات خوانده']:
        for tail in [
            ['موضوع شکایت','تحصیل مال از طریق نامشروع'],
            ['شغل','آزاد','مدیر عامل'],
            ['مجهول‌المکان','فاقد سابقه کیفری'],
            ['اینجانب ناشی از عمل مرتکب متضرر شده‌ام.'],
            ['طبق ماده ۲۱۹ قانون مدنی','مطالبه وجه'],
            ['شماره پرونده','۱۲۳۴۵۶۷۸۹','دلایل و مستندات'],
            ['سابقه دار','دو نفر','اخذ','رساند'],
            ['شرح دادخواست','الزام به تنظیم سند رسمی'],
            ['عنوان اتهام','کلاهبرداری','رد مال'],
            ['سمت','سازنده و مدیر عامل'],
        ]:
            yield 'negative',package(paragraph([title,*tail])),[]

def evaluate():
    from persiandeid.studio.studio_review import StudioReview
    from persiandeid.core.intake import ingest_bytes
    total=Counter()
    layouts={}
    for family,src,truth in fixtures():
        c=Counter(forms=1)
        doc=StudioReview(src,'.docx','no-ai')
        state=doc.configure({'fields':['person']},True)
        text=doc.text
        target=bytearray(len(text))
        spans=[]
        for value in truth:
            assert text.count(value)==1,(family,value)
            a=text.index(value)
            b=a+len(value)
            spans.append((a,b))
            target[a:b]=b'\1'*(b-a)
        if not truth:c['negative_forms']+=1
        for mode in ('auto','with_review'):
            mask=bytearray(len(text))
            choices={i['id']:('REMOVE' if mode=='with_review' else 'KEEP') for i in doc.items if i['action']=='REVIEW'}
            if any(choices.get(i['id'],i['action'])=='REMOVE' for i in doc.items):
                result=doc.finish({**state,'choices':choices})
                parsed=ingest_bytes(doc.word,'.docx')
                assert '\n'.join(b['raw_text'] for b in parsed['blocks'])==result['draft']
                for h in doc.active:mask[h.a:h.b]=b'\1'*(h.b-h.a)
                c[mode+'_readbacks']+=1
            if mode=='auto':
                c['target_phrases']+=len(spans)
                c['target_words']+=sum(bool(sum(target[m.start():m.end()])) for m in WORD.finditer(text))
            for a,b in spans:
                c[mode+'_covered_phrases']+=int(all(mask[a:b]))
            clean=True
            for m in WORD.finditer(text):
                a,b=m.span()
                if any(target[a:b]):
                    assert all(target[a:b])
                    if all(mask[a:b]):c[mode+'_correct_words']+=1
                    else:c[mode+'_missed_words']+=1; clean=False
                elif any(mask[a:b]):
                    c[mode+'_extra_words']+=1
                    clean=False
            c[mode+'_clean_forms']+=int(clean)
        layouts.setdefault(family,Counter()).update(c)
        total.update(c)
    return dict(total=total,layouts=layouts)
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--app',type=Path,default=ROOT)
    args=ap.parse_args()
    sys.path.insert(0,str(args.app.resolve()))
    print(json.dumps(evaluate(),indent=2,sort_keys=True))
