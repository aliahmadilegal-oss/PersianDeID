"""Public synthetic checks. All test documents are built in memory."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from employer_cases import form,OCCUPATION,FAMILIES
from test_studio08 import review,finish
from persiandeid.studio.studio_review import MASK,InputError,StudioReview
from persiandeid.core.fields import PRESETS
from persiandeid.core.intake import ingest_bytes
from check_form import check,main
from compound_audit import CASES
from compound_score import EXAMPLES

def job(idx=0):
    org,project=EXAMPLES[idx]
    return OCCUPATION+' شرکت '+org+' پروژه '+project

def parts(d,j):
    return [(x['kind'],d.lines[j][x['start']:x['end']],x['action']) for x in d.items if x['block']==j]

class CompoundReview(unittest.TestCase):
    def test_repeated_guidance_is_not_a_name(self):
        for which in (1,2):
            d=review(form(which,job()))
            self.assertTrue(all(not parts(d,j) for j in (2,4,6)))
            self.assertEqual(parts(d,10),[('person','رهیاب','REVIEW')])
            self.assertEqual(parts(d,11),[('person','نیما','REVIEW')])
            text=finish(d)['draft']
            self.assertEqual(text.count('راهنما'),3)
            self.assertEqual(text.splitlines()[9:12],[MASK]*3)
            self.assertEqual(len([s for s in d.items if s['rule']=='section_cell']),2)

    def test_guidance_not_a_global_exclusion(self):
        from form_sample import package,table,row,cell,para
        raw=package(table(row(cell(para('نام خانوادگی')+para('راهنما')))))
        self.assertIn('راهنما',[v for _,v,_ in parts(review(raw),1)])

    def test_exact_zero_shapes(self):
        for which in (1,2):
            for idx in (0,1):
                with self.subTest(layout=which,pair=idx):
                    raw=form(which,job(idx))
                    d=review(raw)
                    j=31 if which==1 else 29
                    self.assertEqual(len(d.lines[j]),45)
                    self.assertEqual(d.lines[j].index('شرکت'),19)
                    self.assertEqual(parts(d,j),[('org',EXAMPLES[idx][0],'REVIEW'),('project',EXAMPLES[idx][1],'REVIEW')])
                    audit=check(raw)
                    self.assertEqual(audit['status'],'inspect')
                    self.assertFalse(audit['adjacent_unchanged'])
                    self.assertFalse(audit['publication_cleared'])
                    self.assertEqual(audit['boundaries']['status'],'pass')
                    self.assertEqual(audit['boundaries']['cases'],dict.fromkeys(CASES,True))
                    self.assertTrue(audit['boundaries']['title_unchanged'])
                    self.assertTrue(all(v['section_cell']==v['person_review']==1 and not v['automatic_words'] for v in audit['targets']))

    def test_independent_selection(self):
        self.assertIn('project',PRESETS['words'])
        self.assertNotIn('project',PRESETS['id'])
        for fields,expected in [(['org'],job().replace('رز نو',MASK)),(['project'],job().replace('سپهر نگین',MASK)),
                (['phone'],job()),(['org','project'],OCCUPATION+' شرکت '+MASK+' پروژه '+MASK)]:
            d=review(form(1,job()),{'fields':fields})
            self.assertEqual([x[-1] for x in parts(d,31)],['REVIEW' if k in fields else 'KEEP' for k in ('org','project')])
            value=finish(d)['draft']
            self.assertEqual(value.splitlines()[31],expected)
            self.assertEqual(ingest_bytes(d.word,'.docx')['blocks'][31]['raw_text'],expected)
            self.assertTrue(all(v in value for v in FAMILIES))

    def test_cannot_silently_accept(self):
        for options in ({'auto':True},{'fields':['org','project']}):
            d=review(form(1,job()),options)
            self.assertTrue(all(a=='REVIEW' for _,_,a in parts(d,31)))
            for kind in ('org','project'):
                choices={i['id']:'REMOVE' for i in d.items if i['action']=='REVIEW' and i['kind']!=kind}
                with self.assertRaises(InputError):finish(d,choices=choices)
                self.assertIsNone(d.word)

    def test_private_preview_covers_only_kept_name(self):
        for keep in ('org','project',None):
            d=review(form(2,job()))
            decisions={x['id']:('KEEP' if x['kind']==keep else 'REMOVE') for x in d.items if x['action']=='REVIEW'}
            f=finish(d,choices=decisions)
            tags=[(k,f['draft'][a:b]) for a,b,k in f['marks'] if a>=f['draft'].index(OCCUPATION)]
            self.assertEqual(tags,[(keep,{'org':'رز نو','project':'سپهر نگین'}[keep])] if keep else [])

    def test_generic_and_named_employer(self):
        for label in ('',' شرکت',' شرکت خصوصی',' شرکت ساختمانی',' شرکت سهامی خاص',' گروه صنعتی'):
            v=OCCUPATION+label
            d=review(form(1,v))
            self.assertFalse(parts(d,31))
            self.assertEqual(finish(d)['draft'].splitlines()[31],v)
        for label in ('شرکت ساختمانی سرو سپید','شرکت «آمایش پروژه شرق»','شرکت پروژه سازان سپید'):
            d=review(form(2,OCCUPATION+' '+label))
            self.assertEqual(parts(d,29),[('org',label,'REVIEW')])

    def test_quoted_and_shifted(self):
        for label in ['پروژه','پروژهٔ','پروژه‌ی','پروژه:']:
            text='پیمانکار و مدیرعامل شرکت «آزمایشی ساحل» '+label+' «راه‌ساز آبی»'
            d=review(form(1,text))
            self.assertEqual(parts(d,31),[('org','آزمایشی ساحل','REVIEW'),('project','راه‌ساز آبی','REVIEW')])
            self.assertEqual(finish(d)['draft'].splitlines()[31],text.replace('آزمایشی ساحل',MASK).replace('راه‌ساز آبی',MASK))

    def test_adjacent_fields_not_swallowed(self):
        for extra,expected in [(' تلفن ۰۹۱۲۱۲۳۴۵۶۷',('phone','۰۹۱۲۱۲۳۴۵۶۷')),
                (' طبق ماده ۲۱۹',('law','۲۱۹')),(' به آدرس خیابان سرو',('address','خیابان سرو')),
                (' به نمایندگی آقای حسین بهروزی',('person','حسین بهروزی'))]:
            d=review(form(1,job()+extra))
            self.assertEqual([(k,v) for k,v,_ in parts(d,31)],[('org','رز نو'),('project','سپهر نگین'),expected])
            if expected[0]=='phone':
                self.assertTrue(finish(d)['draft'].splitlines()[31].endswith('تلفن '+MASK))

    def test_two_compounds_and_generic_mentions(self):
        d=review(form(1,job()+' و شرکت گندم زار پروژه نوشین'))
        self.assertEqual([v for _,v,_ in parts(d,31)],['رز نو','سپهر نگین','گندم زار','نوشین'])
        for t in ('مدیر پروژه','پروژه عمرانی در دست اجرا است','نام پروژه را گزارش کنید','پروژه: نامشخص','نام پروژه:'):
            self.assertNotIn('project',[i['kind'] for i in review(t).items])
        self.assertEqual(parts(review('نام پروژه: نسترن آبی'),0),[('project','نسترن آبی','REVIEW')])

    def test_oracle_does_not_trust_production(self):
        original=StudioReview.configure
        def wrong_bound(d,options,initial=False):
            state=original(d,options,initial)
            for x in d.items:
                if x['kind']=='project':x['start']-=1
            return state
        with patch.object(StudioReview,'configure',wrong_bound):
            result=check(form(1,job()))['boundaries']
        self.assertEqual(result['status'],'inspect')
        self.assertFalse(result['project_review'])
        self.assertEqual(result['variants_passed'],0)
        self.assertFalse(check(form(1,job()+' نو'))['boundaries']['source_shape_matches'])

    def test_distinct_inputs_read_only_and_private(self):
        with TemporaryDirectory() as folder:
            p=Path(folder)
            files=[p/('بررسی خصوصی '+str(q)+'.docx') for q in range(3)]
            inputs=[form(1,job(0)),form(1,job(1)),form(2,job(0))]
            for path,data in zip(files,inputs):path.write_bytes(data)
            report=main([str(path) for path in files])
            self.assertTrue(report['boundary_summary']['three_form_pass'])
            self.assertEqual(report['boundary_summary']['variants_passed'],12)
            self.assertEqual(report['summary']['only_masks'],6)
            self.assertEqual(report['summary']['passed'],0)
            self.assertEqual(report['summary']['sources_unchanged'],3)
            self.assertFalse(main([str(files[k]) for k in (0,0,2)])['boundary_summary']['three_form_pass'])
            self.assertTrue(json.dumps(report,ensure_ascii=False).isascii())
            self.assertNotIn(str(p),json.dumps(report))
            self.assertEqual([path.read_bytes() for path in files],inputs)
            self.assertEqual(set(p.iterdir()),set(files))
