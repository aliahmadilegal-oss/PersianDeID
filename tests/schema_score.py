"""Paired synthetic checks for populated earlier rows. No user records.

The producer knows the expected strings, the production engine does not.
--app ... selects the version to measure on the same fixtures.
"""
import argparse, json, sys
from pathlib import Path
from collections import Counter
from column_samples import layout, FAMILIES, OCCUPATION
from form_sample import package,table,row,cell,para
from form_score import paragraph

HERE=Path(__file__).resolve().parent
def prior(which,other='شغل',last='نشانی',boundary=True):
    wide=which==2
    n=7 if wide else 6
    # Each layout has 24 paragraphs before the next party, including prior data.
    return [row(cell(para('')*5,n)),row(cell(para('')*6,n)),
        row('سمت','نام',cell(para(other),1+wide),last,cell(para('تلفن'),2)),
        row('مشخصات شاکی','ریحانه',cell(para('آزاد'),1+wide),'خیابان سرو','',''),
        row('آدرس' if boundary else '',cell(para('خیابان سوم') if boundary else para(''),n-1))]

def difficult(which,other='شغل',last='نشانی',boundary=True,numbered=True,job=OCCUPATION,names=FAMILIES):
    return layout(which,numbered,names=names,job=job,prefix_rows=prior(which,other,last,boundary))

def inputs():
    for which in (1,2):
        for other in ('شغل','تلفن','کد ملی','عنوان','شماره پرونده','نشانی'):
            for boundary in (False,True):
                for numbered in (False,True):
                    job=OCCUPATION if numbered else 'پیمانکار و مدیرعامل'
                    values=FAMILIES if boundary else ('دریاکنار','نوآیین نژاد')
                    yield which,difficult(which,other,'آدرس',boundary,numbered,job,values),values,job
def tally():
    from persiandeid.studio.studio_review import StudioReview, FIELDS, MASK
    from persiandeid.core.intake import ingest_bytes
    counts=Counter()
    for which,raw,targets,job in inputs():
        d=StudioReview(raw,'.docx','no-ai')
        s=d.configure({'fields':list(FIELDS)},True)
        choices={i['id']:'REMOVE' for i in d.items if i['action']=='REVIEW'}
        r=d.finish(dict(s,choices=choices))
        parsed=ingest_bytes(d.word,'.docx')['blocks']
        actual=[b['raw_text'] for b in parsed]
        assert '\n'.join(actual)==r['draft']
        assert d.lines[24]=='مشخصات متهم'
        counts['forms']+=1
        counts['word_readbacks']+=1
        before=counts['fully_proposed']
        for value in targets:
            assert d.lines.count(value)==1
            j=d.lines.index(value)
            parts=[i for i in d.items if i['block']==j and i['kind']=='person' and i['action'] in ('REMOVE','REVIEW')]
            counts['target_occurrences']+=1
            found=any(i['start']==0 and i['end']==len(value) for i in parts)
            counts['fully_proposed']+=found
            counts['review_occurrences']+=found and any(i['action']=='REVIEW' for i in parts)
            counts['masked_as_person']+=found and actual[j]==MASK
        intact=actual[d.lines.index(job)]==job
        counts['occupation_preserved']+=intact
        counts['both_and_occupation']+=(counts['fully_proposed']==before+2 and intact)
        counts['first_list_masked']+=all(MASK in actual[j] for j in range(25,28 if which==1 else 27))
    return dict(counts)
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--app',type=Path,default=HERE.parent)
    args=ap.parse_args()
    sys.path.insert(0,str(args.app.resolve()))
    print(json.dumps(tally(),indent=2,sort_keys=True))
