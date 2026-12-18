"""Paired DOCX measurements. Six structural hypotheses, no private document."""
import argparse,json,sys
from collections import Counter
from pathlib import Path
from form_sample import package,table,row,cell,para
HERE=Path(__file__).resolve().parent
# Fictional names. Include ordinary, multi-part and joined names, unseen
# given names, a split parent name, an honorific and list punctuation.
PAIRS=(
    ('','پژمان همایون',' فرزند ','کامبیز'),
    ('','هورام مهربان',' فرزند ','کیومرث'),
    ('','مهرنوش دریا‌مهر',' فرزند ','امیر حسین'),
    ('','بهنود قزل‌باش','، فرزند ','خسرو'),
    ('','بهناز چمن آرا',' فرزند: ','مرتضی'),
    ('','سید پیمان نورپرور',' فرزند ','محمود'),
    ('آقای ','داریوش رهگذر','، فرزند مرحوم ','بهمن'),
    ('۱- ','نوشین آذرنیا',' فرزند ','علی‌اکبر'),
)
NEGATIVES=('اعسار','اعسار از پرداخت محکوم به','استشهادیه اعسار','استشهادیه اعسار از هزینه دادرسی',
    'تمایل','تمایل به پرداخت وجود دارد','درخواست اعسار','حکم اعسار','حضانت فرزند مشترک',
    'حق ملاقات فرزند با مادر','هزینه درمان فرزند بیمار','نفقه فرزند صغیر','حقوق قانونی فرزند تحت تکفل',
    'فرزند مشترک طرفین','تقسیط محکوم‌به','مجهول المکان','وکیل یا نماینده','کودک تحت تکفل')
LAYOUTS=('paragraphs','runs','soft_breaks','blank_cell','stacked_rows','one_cell')
def make(style=0,pair=PAIRS[0]):
    """Displayed lines 13, 21, 23, 25 and 26 reproduce the reported geometry.
    Row/column coordinates and all values are hypothetical.
    """
    prefix,person,sep,parent=pair
    before=['']*12+['خواهان','','پریسا','نیک‌رفتار','امیر','سارا','نوآذر','کیان']
    line=prefix+person+sep+parent
    tail=['','مجهول المکان','وکیل یا نماینده']+['']*7+[
        'خواهان اعسار از پرداخت هزینه دادرسی را درخواست کرد.','',
        'اینجانب استشهادیه اعسار را ارائه نمودم.']+['']*4+[
        'درخواست اعسار به استناد ماده ۱۳۱۳ قانون مدنی و اعسار از پرداخت هزینه دادرسی']+['']*5+['اینجانب تمایل به پرداخت دارم.']
    span=para(prefix,person[:2],person[2:],sep[:3],sep[3:],parent)
    payload=[
        para('خوانده')+para('')+para(line),
        para('خوانده')+para('')+span,
        para('خوانده','\n','\n',line),
        table(row('خوانده','',cell(span))),
        table(row('خوانده',''),row(cell(span))),
        table(row(cell(para('خوانده')+para('')+span))),
    ][style]
    return package(''.join(map(para,before))+payload+''.join(map(para,tail)))

def evaluate():
    from persiandeid.studio.studio_review import StudioReview,FIELDS,MASK
    from persiandeid.core.intake import ingest_bytes
    c=Counter()
    for style in range(len(LAYOUTS)):
        for pair in PAIRS:
            prefix,person,sep,parent=pair
            doc=StudioReview(make(style,pair),'.docx','no-ai')
            state=doc.configure({'fields':list(FIELDS)},True)
            assert doc.lines[20]=='خوانده' and doc.lines[22]==''.join(pair)
            assert doc.lines[24:26]==['مجهول المکان','وکیل یا نماینده']
            orig=doc.lines[22]
            found=[x for x in doc.items if x['block']==22 and x['kind']=='person' and x['action']!='KEEP']
            def exact(v,actions):
                return any(x['action'] in actions and (x['start'],x['end'])==(orig.index(v),orig.index(v)+len(v)) for x in found)
            c['forms']+=1
            auto={'REMOVE'}
            both={'REMOVE','REVIEW'}
            c['exact_party_auto']+=exact(person,auto)
            c['exact_parent_auto']+=exact(parent,auto)
            c['exact_party_with_review']+=exact(person,both)
            c['exact_parent_with_review']+=exact(parent,both)
            c['separate_spans']+=len(found)==2 and exact(person,both) and exact(parent,both)
            choices={i['id']:'REMOVE' for i in doc.items if i['action']=='REVIEW'}
            f=doc.finish(dict(state,choices=choices))
            blocks=ingest_bytes(doc.word,'.docx')['blocks']
            text='\n'.join(b['raw_text'] for b in blocks)
            assert text==f['draft']
            lines=text.split('\n')
            def shape(bb):
                return [tuple(b['source'].get(k) for k in ('table','row','col','span','merge')) for b in bb]
            c['word_readback']+=f['report']['writer']=='structured' and shape(blocks)==shape(doc.doc['blocks'])
            c['exact_masked_line']+=lines[22]==prefix+MASK+sep+MASK
            c['context_unchanged']+=all(doc.lines[j]==lines[j] for j in (20,24,25,33,35,40,46))
    for phrase in NEGATIVES:
        for raw in (package(para('خوانده')+para('')+para(phrase)),package(table(row('خوانده',phrase)))):
            doc=StudioReview(raw,'.docx','no-ai')
            doc.configure({'fields':list(FIELDS)},True)
            c['control_documents']+=1
            c['controls_with_person_false_positive']+=any(x['kind']=='person' and x['action']!='KEEP' for x in doc.items)
    return dict(c)
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--app',type=Path,default=HERE.parent)
    sys.path.insert(0,str(parser.parse_args().app.resolve()))
    print(json.dumps(evaluate(),indent=2,sort_keys=True))
