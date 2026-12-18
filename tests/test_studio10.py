"""Public fictitious phrases only. Exercise the Studio pipeline and re-read Word."""
import json
import unittest
from persiandeid.core.context08 import label
from persiandeid.core.fields import Hit
from form_sample import package, row, table, para, cell
from persiandeid.core.intake import ingest_bytes, InputError
from persiandeid.studio.studio_review import StudioReview, configuration, MASK, Workspace
from persiandeid.core.repeat_check import word_repeats, merge_marks
from word_score import score

def start(source, fields=('person','org','address')):
    data,ext=(source,'.docx') if isinstance(source,bytes) else (source.encode(),'.txt')
    d=StudioReview(data,ext)
    key=d.configure({'fields':list(fields)},True)
    return d,key

def complete(d,key,manual=None,kept=()):
    choices={i['id']:('KEEP' if j in kept else 'REMOVE' if i['action']=='REVIEW' else i['action'])
             for j,i in enumerate(d.items)}
    return d.finish(dict(key,choices=choices,manual=manual or []))

class TestWordBoundaries(unittest.TestCase):
    def test_phrase_preset(self):
        self.assertEqual(set(configuration()['presets']['words']),{'person','org','project','address'})
    def test_narrative(self):
        for text in ['خسارت اینجانب ناشی از عمل مرتکب است.',
                     'اینجانب خریدار یک واحد آپارتمان از خوانده هستم.',
                     'اینجانب مستنداً به ماده ۲۱۹ قانون مدنی تقاضای رسیدگی دارم.',
                     'خوانده علی‌رغم ابلاغ قانونی در جلسه حاضر نشد.',
                     'تغییر نشانی باید به دفتر دادگاه اطلاع داده شود.',
                     'به نام خدا','نشانی مجهول‌المکان است.']:
            with self.subTest(sentence=text):
                d,_=start(text)
                self.assertFalse([x for x in d.items if x['kind'] in {'person','address','org'}])
    def test_prefix_and_list(self):
        d,k=start('خواندگان: ۱- شهین جمالی ۲- لیلا صادقی\nخواهان: آقای فرهاد منصوری، فرزند صادق')
        r=complete(d,k)
        self.assertEqual(r['draft'],f'خواندگان: ۱- {MASK} ۲- {MASK}\nخواهان: آقای {MASK}، فرزند {MASK}')
        self.assertNotIn('شهین',json.dumps(r['report'],ensure_ascii=False))
    def test_repeated_full_name_from_adjacent_fields(self):
        d,k=start('نام: مینا\nنام خانوادگی: نیک‌نهاد\nامضای مينا نيك نهاد ذیل سند است.')
        out=complete(d,k)
        self.assertEqual(out['draft'],f'نام: {MASK}\nنام خانوادگی: {MASK}\nامضای {MASK} ذیل سند است.')
    def test_separate_docs(self):
        start('نام و نام خانوادگی: وردان هامون')
        other,_=start('امضای وردان هامون پیوست است.')
        self.assertFalse(other.items)
    def test_table_and_clause(self):
        data=package(table(row('مشخصات طرفین','نام و نام خانوادگی','نشانی'),
                     row('خواهان',cell(para('شهلا',' بهشتی')),'کرج، کوچه باغ، پلاک ۳، به خواسته مطالبه وجه'))+
                     para('تجدیدنظرخوانده: پوریا یگانه'))
        d,k=start(data)
        out=complete(d,k)
        self.assertEqual(out['report']['writer'],'structured')
        self.assertIn('به خواسته مطالبه وجه',out['draft'])
        self.assertNotIn('شهلا',out['draft'])
        self.assertNotIn('پوریا',out['draft'])
        self.assertNotIn('کرج',out['draft'])
        self.assertEqual(out['draft'],'\n'.join(b['raw_text'] for b in ingest_bytes(d.word,'.docx')['blocks']))
    def test_address_end(self):
        d,k=start('اقامتگاه قانونی: مشهد، بلوار سرو، پلاک ۷ وفق ماده ۲۱۹ قانون مدنی')
        self.assertEqual(complete(d,k)['draft'],f'اقامتگاه قانونی: {MASK} وفق ماده ۲۱۹ قانون مدنی')
    def test_representative(self):
        d,k=start('تجدیدنظرخواه: شرکت سامان غرب به نمایندگی مهران قاسمی')
        self.assertEqual(complete(d,k)['draft'],f'تجدیدنظرخواه: {MASK} به نمایندگی {MASK}')
    def test_unselected_names(self):
        d,k=start('واخواه: شهره خوش‌نویس\nتلفن ۰۹۱۲۱۲۳۴۵۶۷',['phone'])
        self.assertIn('شهره خوش‌نویس',complete(d,k)['draft'])
    def test_text_preset_does_not_remove_other_numbers(self):
        d,k=start('واخواه: رها یوسفی\nتلفن ۰۹۱۲۱۲۳۴۵۶۷\nماده ۲۱۹ قانون مدنی')
        self.assertEqual(complete(d,k)['draft'],f'واخواه: {MASK}\nتلفن ۰۹۱۲۱۲۳۴۵۶۷\nماده ۲۱۹ قانون مدنی')
    def test_manual_repeat_kept(self):
        d,k=start('آبنوس\nآبنوس\nآبنوسک')
        item=complete(d,k,[[0,0,5]])
        self.assertEqual(item['report']['repeated_values'],1)
        self.assertEqual([item['draft'][a:b] for a,b,tag in item['marks']],['آبنوس'])
        self.assertFalse(complete(d,k,[[0,0,5],[1,0,5]])['marks'])
    def test_substring_is_not_repeat(self):
        for text in ['علیه','متعالی','علی‌رضا','علیرضا','علیزاده']:
            self.assertEqual(word_repeats('علی',[Hit(0,3,'person')],text),(0,[]))
    def test_no_join_across_paragraphs(self):
        value='کیان نیک‌نهاد'
        h=Hit(0,len(value),'person')
        self.assertEqual(word_repeats(value,[h],'کیان\nنیک نهاد'),(0,[]))
        text='🔷 كيان نيك نهاد'
        n,marks=word_repeats(value,[h],text)
        self.assertEqual(n,1)
        self.assertEqual(text[marks[0][0]:marks[0][1]],'كيان نيك نهاد')
    def test_ner_title_with_prose(self):
        def fake(key,blocks,path):
            return [{(0,10,'PERSON'),(11,15,'PERSON')}],{}
        d=StudioReview('خانم مهتاب ناشی از'.encode(),'.txt','peyma',runner=fake)
        d.configure({'fields':['person']},True)
        self.assertFalse(any('خانم' in d.text[h.a:h.b] or 'ناشی' in d.text[h.a:h.b] for h in d.pool))
    def test_combine_marks(self):
        self.assertEqual(merge_marks([[1,4,'org']],[[2,6,'person'],[7,9,'manual']]),[[1,6,'org'],[7,9,'manual']])
    def test_scoring_covers_misses(self):
        c=score(['[[PERSON|وردان هامون]]','به نام خدا'])['automatic_only']
        self.assertEqual(c['target_words_not_fully_removed'],2)
        self.assertEqual(c['other_words_touched'],0)
        self.assertIsNone(c['word_precision_pct'])

if __name__=='__main__':unittest.main()
