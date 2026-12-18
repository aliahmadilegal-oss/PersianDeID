"""Regression cases for form scope and the consent-based document review."""
from pathlib import Path
import json, tempfile, subprocess, sys, unittest
from test_studio08 import review, finish, decisions, InputError, ingest_bytes, FIELDS
from form_sample import package, table, row, cell, para
from column_samples import layout, FAMILIES, OCCUPATION
from form_score import paragraph
from check_form import check
from persiandeid.studio.studio_review import MASK

class TestColumns(unittest.TestCase):
    def test_exact_grid_and_protected_job(self):
        for which,start,span,job in [(1,29,1,32),(2,28,2,30)]:
            for numbered in (True,False):
                with self.subTest(grid=which,numbered=numbered):
                    data=layout(which,numbered)
                    d=review(data)
                    self.assertEqual(len(d.selected),len(FIELDS))
                    for line,name in enumerate(FAMILIES,start):
                        hits=[i for i in d.items if i['block']==line-1]
                        self.assertEqual(len(hits),1)
                        i=hits[0]
                        self.assertEqual((i['kind'],i['rule'],i['action']),('person','section_cell','REVIEW'))
                        self.assertEqual(d.lines[line-1][i['start']:i['end']],name)
                        self.assertEqual(i['position'],[1,6,3])
                        self.assertEqual(d.doc['blocks'][line-1]['source']['span'],span)
                    self.assertFalse(any(i['block']==job-1 for i in d.items))
                    with self.assertRaises(InputError):d.finish({'session':d.sid,'batch':d.batch})
                    self.assertIsNone(d.word)
                    f=finish(d)
                    self.assertEqual(f['report']['writer'],'structured')
                    self.assertFalse(f['report']['publication_cleared'])
                    lines=f['draft'].split('\n')
                    self.assertEqual(lines[start-1:start+1],[MASK,MASK])
                    self.assertEqual(lines[job-1],OCCUPATION)
                    self.assertIn('موضوع شکایت: تحصیل مال از طریق نامشروع',lines)
                    actual=ingest_bytes(d.word,'.docx')['blocks']
                    self.assertEqual([b['raw_text'] for b in actual],lines)
                    self.assertEqual(actual[start-1]['source']['span'],span)
                    self.assertTrue(all(name not in f['draft'] for name in FAMILIES))
    def test_mixed_parties(self):
        d=review(layout(first=['۱- شرکت سیب سپید','۲- یوسف','۳- آقای بنیامین']))
        for v in FAMILIES:self.assertIn((v,'REVIEW'),decisions(d,'person'))
        self.assertIn(OCCUPATION,finish(d)['draft'])
    def test_explicit_header_restricts_column(self):
        title=[row('سمت','نام','شغل','تابعیت','کد ملی','تلفن')]
        d=review(layout(prefix_rows=title,names=['دندانپزشک','خبرنگار']))
        self.assertFalse([v for v,a in decisions(d,'person') if v in ['دندانپزشک','خبرنگار']])
    def test_dont_inherit_role_after_job(self):
        for tail in ('سازنده و مدیر عامل ساختمان','پیمانکار ساختمان','بی سواد','تحت تعقیب',
                     'کلاهبرداری و تحصیل مال','وکیل پایه یک دادگستری','مدیر شرکت','سابقه‌دار','متواری'):
            with self.subTest(role=tail):
                lines=['مشخصات متهم','۱- مهدیس','۲- یوسف',tail,'گزارش تکمیلی']
                d=review(package(table(row(cell(paragraph(lines))))))
                self.assertFalse([i for i in d.items if i['block']>=3 and i['kind']=='person'])
    def test_no_header_no_propagation(self):
        d=review(package(table(row('اطلاعات',cell(para('۱- مهدیس')+para('۲- یوسف')),cell(paragraph(FAMILIES))))))
        self.assertFalse(any(i['engine']=='identity' for i in d.items))
    def test_explicit_family_homograph(self):
        d=review(package(table(row('نام','نام خانوادگی','شغل'),row('بهنام','آزاد','آزاد'))))
        self.assertIn(('آزاد','REVIEW'),decisions(d,'person'))
        self.assertFalse(any(i['block']==5 for i in d.items))
    def test_selected_fields(self):
        d=review(layout(),{'fields':['address']})
        self.assertTrue(all(a=='KEEP' for v,a in decisions(d,'person')))
        f=finish(d)
        self.assertTrue(all(v in f['draft'] for v in FAMILIES))
        self.assertEqual(f['report']['retained_section_count'],0)
        self.assertFalse(f['marks'])
    def test_retained_section_after_other_edits(self):
        for opts in ({},{'blank':True},{'linked':True}):
            d=review(layout())
            info=finish(d,'KEEP',**opts)
            self.assertEqual(info['report']['retained_section_count'],2)
            self.assertIn('زرد',info['warning'])
            self.assertEqual([info['draft'][a:b] for a,b,k in info['marks']],list(FAMILIES))
            for value in FAMILIES:self.assertNotIn(value,json.dumps(info['report'],ensure_ascii=False))
    def test_independent_decisions(self):
        d=review(layout(2))
        opts={i['id']:('KEEP' if i['block']==28 else 'REMOVE') for i in d.items if i['action']=='REVIEW'}
        f=finish(d,choices=opts)
        self.assertEqual(f['draft'].split('\n')[27:29],[MASK,FAMILIES[1]])
        self.assertEqual([f['draft'][a:b] for a,b,k in f['marks']],[FAMILIES[1]])
    def test_document_local_repetition(self):
        intro='مشخصات متهم\n۱- سارا\n۲- امید\nنیکوآیین\nپاینده مهر\nموضوع شکایت\n'
        tail='در ادامه نيكوآيين و پاینده‌مهر حاضر شدند. نیکوآیینک'
        d=review(intro+tail)
        names=[d.text[h.a:h.b] for h,i in zip(d.pool,d.items) if i['rule']=='section_repeat' and i['action']=='REVIEW']
        self.assertEqual(names,['نيكوآيين','پاینده‌مهر'])
        self.assertIn('نیکوآیینک',finish(d)['draft'])
        d=review(tail)
        self.assertFalse([i for i in d.items if i['engine']=='identity'])
    def test_sections_end(self):
        for end in ('\n\n','موضوع شکایت','آدرس','شغل','دلایل و منضمات'):
            d=review('مشخصات متهم\n۱- یوسف\n۲- امید\n'+end+'\nپاینده مهر')
            self.assertNotIn('پاینده مهر',[v for v,a in decisions(d,'person')])
        d=review(package(table(row('مشخصات متهم',cell(para('۱- یوسف')+para('۲- امید'))))+table(row('پاینده مهر'))))
        self.assertFalse([v for v,a in decisions(d,'person') if v=='پاینده مهر'])
    def test_family_before_first(self):
        tail='وکالت‌نامه ثریا وفامنش پیوست است.'
        d=review('نام خانوادگی: وفامنش\nنام: ثریا\n'+tail)
        self.assertIn(('ثریا وفامنش','REMOVE'),decisions(d,'person'))
        d=review('نام خانوادگی: وفامنش\n\nنام: ثریا\n'+tail)
        self.assertNotIn(('ثریا وفامنش','REMOVE'),decisions(d,'person'))
    def test_empty_form_values(self):
        for v in ('تکمیل نشده','ذکر نشده','وارد نگردیده','مجهول‌الهویه','مشخص نشده است'):
            for title in ('نام و نام خانوادگی','مشخصات متهم'):
                d=review(title+'\n'+v)
                self.assertFalse(decisions(d,'person'))
    def test_separated_names_need_consent(self):
        d=review('اسامی گواهان\nالهه کاویانی و ساسان بیاتی\nموضوع شکایت')
        self.assertEqual(decisions(d,'person'),[('الهه کاویانی','REVIEW'),('ساسان بیاتی','REVIEW')])
        self.assertIn(MASK+' و '+MASK,finish(d)['draft'])
    def test_bounded_payment(self):
        d=review('به حساب هلیا سخنور واریز شد.')
        self.assertIn(('هلیا سخنور','REVIEW'),decisions(d,'person'))
        for v in ('جاری بانک','سپرده مشترک','خزانه دولت','صندوق دادگستری'):
            self.assertFalse(decisions(review('مبلغ به حساب '+v+' واریز شد.'),'person'))
    def test_audit_locates_cells(self):
        for n,start in ((1,29),(2,28)):
            out=check(layout(n))
            self.assertEqual(out['status'],'pass')
            self.assertEqual([t['line'] for t in out['targets']],[start,start+1])
            self.assertTrue(out['adjacent_unchanged'] and out['word_readback'])
            self.assertTrue(all(t['person_all_words_proposed'] for t in out['targets']))
            self.assertFalse(out['publication_cleared'])
        self.assertEqual(check(package(para('سند آزمایشی')))['status'],'layout_not_identified')
        self.assertEqual(check(layout(names=['ناشناس','نامعلوم']))['status'],'inspect')
    def test_local_command_no_identifiers(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)
            paths=[p/('private-name '+str(j)+'.docx') for j in range(3)]
            inputs=[layout(1),layout(1,False),layout(2)]
            for f,src in zip(paths,inputs):f.write_bytes(src)
            command=[sys.executable,'-B','-S','-E',str(Path(__file__).with_name('check_form.py').resolve())]
            r=subprocess.run(command+list(map(str,paths)),cwd=t,capture_output=True,timeout=30)
            self.assertEqual((r.returncode,r.stderr),(0,b''))
            data=json.loads(r.stdout)
            self.assertTrue(len(data['files'])==3 and all(x['source_unchanged'] for x in data['files']))
            report=json.dumps(data,ensure_ascii=False)
            for s in [*FAMILIES,'private-name',OCCUPATION,t,'مهدیس']:self.assertNotIn(s,report)
            self.assertEqual([f.read_bytes() for f in paths],inputs)
            self.assertEqual(set(p.iterdir()),set(paths))
            paths[1].write_bytes(b'bad')
            r=subprocess.run(command+[str(paths[1])],cwd=t,capture_output=True,timeout=30)
            self.assertEqual(r.returncode,2)
            self.assertNotIn(b'private-name',r.stdout+r.stderr)
