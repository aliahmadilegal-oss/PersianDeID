"""Measure exact review spans and independent Word edits on synthetic forms."""
import sys,argparse,json
from collections import Counter
from pathlib import Path
from employer_cases import form,OCCUPATION,FAMILIES

# Values specified independently of the recognition rules. The first two pairs
# have the reported [19,45) envelope with different internal boundaries.
EXAMPLES=(
    ('رز نو','سپهر نگین'),('سپید رود','نیلوفر'),('نوین بام','ارغوان'),
    ('آفتاب','چهل‌ستون'),('کاوه و پسران','آسمان'),('بهار پیشرو','شهرک ساحلی مهر'),
    ('راه‌ساز آبی','برج ۲'),('هلال فردا','یاس سپید'),
)
def evaluate():
    from persiandeid.studio.studio_review import StudioReview,FIELDS,MASK
    from persiandeid.core.intake import ingest_bytes
    c=Counter()
    for which in (1,2):
        j=31 if which==1 else 29
        for company,project in EXAMPLES:
            def line(o,p):
                return f'{OCCUPATION} شرکت {o} پروژه {p}'
            job=line(company,project)
            d=StudioReview(form(which,job),'.docx','no-ai')
            state=d.configure({'fields':list(FIELDS)},True)
            assert d.lines[j]==job
            found=[i for i in d.items if i['block']==j and i['action']!='KEEP']
            wanted={'org':company,'project':project}
            matches={}
            for kind,value in wanted.items():
                a=job.index(value)
                hits=[i for i in found if i['kind']==kind and (i['start'],i['end'])==(a,a+len(value)) and i['action']=='REVIEW']
                c[kind+'_exact_review']+=len(hits)==1
                if len(hits)==1:matches[kind]=hits[0]['id']
            pair=len(found)==2 and len(set(matches.values()))==2
            c['forms']+=1
            c['independent_pairs']+=pair
            c['decisions_required']+=4
            c['word_decisions_tested']+=0
            c['word_decisions_passed']+=0
            c['all_four_passed']+=0
            choices={i['id']:'REMOVE' for i in d.items if i['action']=='REVIEW'}
            draft=d.finish(dict(state,choices=choices))['draft']
            blocks=ingest_bytes(d.word,'.docx')['blocks']
            texts=[b['raw_text'] for b in blocks]
            assert '\n'.join(texts)==draft
            c['title_preserved']+=texts[j].startswith(OCCUPATION+' ')
            c['both_labeled_masks']+=texts[j]==line(MASK,MASK)
            for value in FAMILIES:
                k=d.lines.index(value)
                c['person_occurrences']+=1
                c['person_review_and_masked']+=texts[k]==MASK and any(i['block']==k and i['kind']=='person' and i['action']=='REVIEW'
                    and i['start']==0 and i['end']==len(value) for i in d.items)
            if not pair:continue
            passed=0
            for org,proj in ((0,0),(1,0),(0,1),(1,1)):
                opts=dict(choices)
                opts[matches['org']]='REMOVE' if org else 'KEEP'
                opts[matches['project']]='REMOVE' if proj else 'KEEP'
                reply=d.finish(dict(state,choices=opts))
                actual=ingest_bytes(d.word,'.docx')['blocks']
                goal=texts.copy()
                goal[j]=line(MASK if org else company,MASK if proj else project)
                c['word_decisions_tested']+=1
                def shape(items):
                    return [tuple(b['source'].get(k) for k in ('table','row','col','span','merge')) for b in items]
                passed+=int(reply['report']['writer']=='structured' and reply['draft']=='\n'.join(goal)
                        and [b['raw_text'] for b in actual]==goal and shape(actual)==shape(d.doc['blocks']))
            c['word_decisions_passed']+=passed
            c['all_four_passed']+=passed==4
    return dict(c)
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--app',type=Path,default=Path(__file__).resolve().parents[1])
    sys.path.insert(0,str(parser.parse_args().app.resolve()))
    print(json.dumps(evaluate(),indent=2,sort_keys=True))
