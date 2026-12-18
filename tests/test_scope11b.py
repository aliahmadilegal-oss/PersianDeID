"""Synthetic regressions for stale captions, role boundaries and diagnostics."""
import unittest, json
from test_studio08 import review, decisions, finish, ingest_bytes
from schema_score import difficult, prior, layout, FAMILIES, OCCUPATION, row, cell, para, package, table, paragraph
from persiandeid.studio.studio_review import MASK
from check_form import check
from persiandeid.core.table_scope import occupation

class TestGridScope(unittest.TestCase):
    def test_populated_prefix(self):
        for n in (1,2):
            for key in ('شغل','کد ملی','شماره پرونده','نشانی'):
                with self.subTest(n=n,key=key):
                    x=check(difficult(n,key))
                    self.assertEqual(x['status'],'pass')
                    self.assertTrue(x['target_cell_confirmed'] and x['cell_map_unchanged'])
                    self.assertTrue(x['adjacent_unchanged'])
                    self.assertEqual([t['with_review_words'] for t in x['targets']],[1,2])
                    self.assertEqual([t['automatic_words'] for t in x['targets']],[0,0])
                    self.assertEqual([t['span'] for t in x['targets']],[n,n])
                    self.assertEqual([t['line'] for t in x['targets']],[30-n,31-n])
                    self.assertTrue(all(t['section_cell']==1 for t in x['targets']))
                    self.assertTrue(any(v['reason']=='occupation' for v in x['diagnostics']['role_row']))
    def test_title_not_reclassified_after_removal(self):
        d=review(difficult(1))
        f=finish(d)
        self.assertIn('آقای '+MASK,f['draft'])
        self.assertFalse(f['marks'])
        self.assertNotIn('person',f['report']['remaining_selected'])
    def test_genuine_schema_survives_address(self):
        raw=package(table(row('سمت','نام','نام خانوادگی','نام پدر','شغل','تلفن'),
            row('خواهان','سارا','نوبهاران','مهران','آزاد','۰۹۱۲۱۲۳۴۵۶۷'),
            row('آدرس',cell(para('خیابان سوم'),5)),
            row('خوانده','یوسف','فرخزاد','سجاد','معلم','۰۹۱۲۱۲۳۴۵۶۷')))
        d=review(raw)
        self.assertEqual([v for v,_ in decisions(d,'person')],['سارا','نوبهاران','مهران','یوسف','فرخزاد','سجاد'])
        text=finish(d)['draft']
        for v in ['معلم','آزاد']:self.assertIn(v,text)
        for v in ['خیابان سوم','۰۹۱۲۱۲۳۴۵۶۷']:self.assertNotIn(v,text)
    def test_coordinate_independence(self):
        for count in (0,2,6):
            prefix=[row(cell(para(''),8)) for _ in range(count)]
            header=row('ردیف','عنوان',cell(para('نام'),2),'شغل','نشانی','کد ملی','تلفن')
            party=row('۴','مشخصات خوانده',cell(para('۱- ندا')+para('۲- شهاب'),2),
                      cell(paragraph(FAMILIES)),OCCUPATION,'','')
            data=package(table(row('موضوع شکایت'))+table(*prefix,header,party))
            d=review(data)
            for v in FAMILIES:self.assertIn((v,'REVIEW'),decisions(d,'person'))
            self.assertIn(OCCUPATION,finish(d)['draft'])
    def test_bidi_artifacts(self):
        hidden=['\u200fنیکوآیین\u200e','\u202bپاینده\u200f مهر\u202c']
        d=review(difficult(2,names=hidden))
        self.assertEqual(len([i for i in d.items if i['rule']=='section_cell']),2)
        f=finish(d)
        self.assertFalse(any(v in f['draft'] for v in ('نیکوآیین','پاینده')))
        self.assertIn(OCCUPATION,f['draft'])
    def test_prior_job_header_is_respected(self):
        raw=difficult(1,names=('دندانپزشک','خبرنگار'))
        d=review(raw)
        out=finish(d)['draft']
        self.assertTrue(all(v in out for v in ('دندانپزشک','خبرنگار',OCCUPATION)))
        self.assertEqual(check(raw)['status'],'inspect')
    def test_occupation_full_phrase_required(self):
        for t in ('سازنده و مدیر عامل','پیمانکار و مدیرعامل','مدیر\u200cعامل','مدیر پروژه'):
            self.assertTrue(occupation(t))
        for t in ('مدیرعامل شرکت سرو','مدیرعامل آقای کیان رنجبر','مهندس ۰۹۱۲۱۲۳۴۵۶۷','سازنده، خیابان گل پلاک ۲'):
            self.assertFalse(occupation(t))
        d=review(difficult(1,job='مدیرعامل ۰۹۱۲۱۲۳۴۵۶۷'))
        self.assertNotIn('۰۹۱۲۱۲۳۴۵۶۷',finish(d)['draft'])
    def test_no_cell_text_in_diagnostics(self):
        r=check(difficult(2))
        text=json.dumps(r,ensure_ascii=False)
        self.assertFalse(any(v in text for v in (*FAMILIES,OCCUPATION,'خیابان','شاکی','آدرس')))
        self.assertTrue(all(ord(c)<128 for c in text))
    def test_unrelated_lines_cannot_pass(self):
        self.assertNotEqual(check(difficult(1),[26,27])['status'],'pass')
    def test_word_output_presence_and_user_override(self):
        for n in (1,2):
            d=review(difficult(n))
            choices={i['id']:('KEEP' if i['block']==30-n else 'REMOVE') for i in d.items if i['action']=='REVIEW'}
            f=finish(d,choices=choices)
            self.assertIn(FAMILIES[1],f['draft'])
            self.assertNotIn(FAMILIES[0],f['draft'])
            self.assertIn(FAMILIES[1],[f['draft'][a:b] for a,b,k in f['marks']])
            self.assertIn(OCCUPATION,f['draft'])
    def test_no_all_fields_dependency(self):
        for fields in [['person'],['org','address','person'],['phone']]:
            d=review(difficult(2),{'fields':fields})
            acts=[i['action'] for i in d.items if i['rule']=='section_cell']
            self.assertEqual(acts,['REVIEW' if 'person' in fields else 'KEEP']*2)
