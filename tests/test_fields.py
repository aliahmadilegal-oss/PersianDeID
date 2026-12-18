"""Regression tests use artificial documents only and never start a browser."""
import io,json,re,unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
from persiandeid.core.fields import Review, InputError,FIELDS,NUMBERS,get_document
from persiandeid.core.common import OffsetMap
from persiandeid.studio.export import word_bytes,save_new
from test_desktop import docx_sample,pdf_sample
from unittest.mock import patch

def review(text):return Review(text.encode('utf-8'))
SAMPLE='خواهان: نازنین نمونه‌فر، تلفن: ۰۹۱۲ ۳۴۵ ۶۷۸۹، کد ملی: ۰۰۷۴۳۲۱۸۵۶\nشماره پرونده: ۱۴۰۵۹۹۰۰۰۱۰۰۰۳۱۴۵۲\nتاریخ ۱۴۰۴/۰۸/۱۲، ماده ۲۱۹، مبلغ ۱۲۳٬۰۰۰ ریال، ایمیل: a0@b.invalid'
class FieldsTests(unittest.TestCase):
    def test_phone_alone(self):
        r=review(SAMPLE);out,report=r.verify()
        self.assertEqual(out,SAMPLE.replace('۰۹۱۲ ۳۴۵ ۶۷۸۹','[حذف شد]'))
        self.assertEqual(report['removed'],{'phone':1});self.assertFalse(report['remaining_selected'])
        self.assertEqual(r.text,SAMPLE)
    def test_mobile_variants(self):
        values=['۰۹۱۲۳۴۵۶۷۸۹','٠٩١٢٣٤٥٦٧٨٩','0912-345-6789','+98 912 345 6789',
            '0098 912 345 6789','+۹۸ (۰) ۹۱۲ ۳۴۵ ۶۷۸۹','۰۹۱۲\u200c۳۴۵\u200f۶۷۸۹',
            '(+98) 912 345 6789','0912  345   67 89','989123456789','۰۹۱۲–٣٤٥–6789']
        for value in values:
            with self.subTest(value=value):
                r=review('الف '+value+' ب')
                self.assertEqual(r.view().text,'الف [حذف شد] ب')
    def test_landlines(self):
        for value in ['۰۲۱-۸۸۷۷۶۶۵۵','(021) 8877 6655','+98 21 8877 6655','۰۳۱۳۱۲۳۴۵۶۷','0098 (21) 1234 5678']:
            self.assertEqual(review(value).view().text,'[حذف شد]',value)
        self.assertEqual(review('تلفن ثابت: ۸۸۷۷ ۶۶۵۵').view().text,'تلفن ثابت: [حذف شد]')
        self.assertEqual(review('شماره تماس: 9121234567').view().text,'شماره تماس: [حذف شد]')
    def test_multiple(self):
        text='☎ ۰۹۱۲۳۴۵۶۷۸۹ و +98 912 345 6789، ۰۲۱-۸۸۷۷۶۶۵۵\nتلفن: 12345678'
        r=review(text);self.assertEqual(r.counts['phone'],4)
        self.assertEqual(r.verify()[0].count('[حذف شد]'),4)
    def test_exclusion(self):
        text='شناسه ملی: ۰۹۱۲۳۴۵۶۷۸۹، شماره حساب: ۰۹۱۲۳۴۵۶۷۸۹، شماره پرونده: ۰۹۱۲۳۴۵۶۷۸۹، مبلغ ۰۹۱۲۳۴۵۶۷۸۹ ریال\nشماره کارت: 0912 3456 7890 1234'
        r=review(text);self.assertEqual(r.view().text,text)
        self.assertEqual(r.counts['phone'],0)
    def test_digits_independent(self):
        text='تاریخ ۱۴۰۴/۰۸/۱۲، ماده ۲۱۹، مبلغ ۱۲۳٬۰۰۰ ریال. بند 3 یا ٤؟ ایمیل: a1@b.invalid'
        r=review(text);r.choose({NUMBERS})
        self.assertNotRegex(r.verify()[0],r'\d')
        self.assertIn('ماده',r.view().text);self.assertIn('a[حذف شد]@b.invalid',r.view().text)
        r.choose({NUMBERS,'date','amount','email'})
        self.assertNotRegex(r.view().text,r'\d');self.assertNotIn('@',r.view().text)
    def test_categories(self):
        samples={
            'phone':'تلفن: ۰۹۱۲۳۴۵۶۷۸۹','national':'کد ملی: ۱۲۳۴۵۶۷۸۹۰','person':'خواهان: علی نمونه',
            'email':'ایمیل: sample@example.invalid','address':'نشانی: شهر نمونه، خیابان سرو، پلاک ۴',
            'postal':'کد پستی: ۱۲۳۴۵-۶۷۸۹۰','case':'شماره پرونده: ۱۴۰۲/۳۳/۴۵۶',
            'judgment':'شماره دادنامه: ۱۲۳۴۵۶','archive':'شماره بایگانی: ۰۱۲۳۴۵۶',
            'card':'شماره کارت: ۶۱۰۴-۰۰۰۰-۰۰۰۰-۱۲۳۴','account':'شماره حساب: ۰۱۲۳۴۵۶۷۸۹.۳۴۵.۱۲۳',
            'iban':'شبا: IR820540102680020817909002','birth':'شماره شناسنامه: ۴۱',
            'org':'خوانده: شرکت نارون','project':'نام پروژه: نسترن آبی','orgid':'شناسه ملی: ۱۴۰۱۲۳۴۵۶۷۸','plate':'پلاک: ۱۲ ب ۳۴۵ ایران ۶۷',
            'property':'پلاک ثبتی: ۲۷/۱۴','unknown':'ناشناس: ۱۱۲۲۳۳۴۴۵۵',
            'date':'تاریخ: ۱۴۰۴/۰۸/۱۲','amount':'مبلغ: ۲۵۰٬۰۰۰','law':'ماده ۲۱۹'}
        self.assertEqual(set(FIELDS),set(samples))
        for k,text in samples.items():
            with self.subTest(field=k):
                r=review(text);r.choose({k})
                self.assertEqual(r.counts[k],1,(text,r.hits))
                self.assertEqual(r.view().text,text.split(':')[0]+': [حذف شد]' if k!='law' else 'ماده [حذف شد]')
    def test_adjacent_labels(self):
        r=review('نام: علی احمدی تلفن: ۰۹۱۲۱۲۳۴۵۶۷');r.choose({'person'})
        self.assertEqual(r.view().text,'نام: [حذف شد] تلفن: ۰۹۱۲۱۲۳۴۵۶۷')
    def test_empty_choice(self):
        r=review(SAMPLE);r.preset('none')
        self.assertEqual(r.view().text,SAMPLE)
        with self.assertRaises(InputError):r.verify()
    def test_blank(self):
        r=review('09121234567');r.replacement=''
        self.assertEqual(r.verify()[0],'')
    def test_switch(self):
        r=review(SAMPLE);r.choose({'national','email'})
        self.assertEqual(r.view().text,SAMPLE.replace('۰۰۷۴۳۲۱۸۵۶','[حذف شد]').replace('a0@b.invalid','[حذف شد]'))
        r.preset('phone');self.assertEqual(r.view().text.count('[حذف شد]'),1)
        r.preset('id');self.assertIn('۱۴۰۴/۰۸/۱۲، ماده ۲۱۹، مبلغ ۱۲۳٬۰۰۰',r.view().text)
    def test_undo_and_reset(self):
        r=review('😀 مکان فرضی و ۰۹۱۲۳۴۵۶۷۸۹')
        r.modify(2,6);self.assertEqual(r.view().text,'😀 [حذف شد] فرضی و [حذف شد]')
        r.modify(2,6);r.choose({'phone'});r.undo();self.assertIn('مکان',r.view().text)
        r.modify(2,6);r.undo();self.assertIn('مکان',r.view().text)
        r.modify(2,6);r.preset('none');self.assertEqual(r.view().text,r.text)
    def test_kept_exception(self):
        r=review('۰۹۱۲۳۴۵۶۷۸۹، ۰۹۱۲۳۴۵۶۷۸۹')
        r.modify(0,11);out,stats=r.verify()
        self.assertEqual(stats['remaining_selected'],{'phone':1});self.assertEqual(out,'۰۹۱۲۳۴۵۶۷۸۹، [حذف شد]')
        r.undo();self.assertEqual(r.view().text.count('[حذف شد]'),2)
    def test_guard_overlaps(self):
        r=review('شماره تماس: 09123234567')
        with self.assertRaises(InputError):r.modify(0,len(r.text))
    def test_mask_and_stats(self):
        r=review(SAMPLE)
        for part in ('نازنین','۰۰۷۴۳۲۱۸۵۶','۶۷۸۹','b.invalid'):
            self.assertNotIn(part,r.view('private').text)
            self.assertNotIn(part,json.dumps(r.verify()[1],ensure_ascii=False))
    def test_offsets(self):
        s='😀 علی 🤝 ۰۹۱۲۳۴۵۶۷۸۹';om=OffsetMap(s)
        for i in range(len(s)+1):
            x=len(s[:i].encode('utf-16-le'))//2
            self.assertEqual(om.native(i),x);self.assertEqual(om.python(x),i)
    def test_reconstructed_word(self):
        s='😀 الف & <ب>\tپ\n\nتلفن ۰۹۱۲۳۴۵۶۷۸۹\nهزینه ۱۲ ریال'
        r=Review(word_bytes(s),'.docx')
        txt,report=r.verify();b=word_bytes(txt)
        self.assertEqual(Review(b,'.docx').text,txt)
        with ZipFile(io.BytesIO(b)) as z:
            self.assertEqual(len(z.namelist()),3)
            self.assertNotIn('۰۹۱۲۳۴۵۶۷۸۹',z.read('word/document.xml').decode())
    def test_inputs(self):
        r=Review(docx_sample(),'.docx')
        self.assertEqual(r.view().text,'شماره پرونده: ۱۲۳۴۵۶۷۸۹۰۱۲۳۴۵۶۷۸\nتلفن: [حذف شد]')
        r=Review(pdf_sample('phone: 09123456789'),'.pdf');self.assertIn('[حذف شد]',r.verify()[0])
        with self.assertRaises(InputError):Review(pdf_sample(),'.pdf')
    def test_no_network(self):
        with patch('socket.socket',side_effect=AssertionError),patch('webbrowser.open',side_effect=AssertionError):
            self.assertEqual(Review.sample().verify()[1]['removed_count'],3)
    def test_new_files_only(self):
        with TemporaryDirectory() as temp:
            root=Path(temp);src=root/'سند خصوصی.txt';src.write_text(SAMPLE,encoding='utf-8')
            r=Review.file(src);text,report=r.verify()
            with self.assertRaises(InputError):save_new(src,src,text,report)
            for ext in ('.txt','.docx','.json'):
                dest=root/('new'+ext);save_new(dest,src,text,report,ext=='.json')
                if ext!='.json': self.assertEqual(Review.file(dest).text,text)
                else:self.assertEqual(json.loads(dest.read_text(encoding='utf-8')),report)
                with self.assertRaises(InputError):save_new(dest,src,text,report,ext=='.json')
            self.assertEqual(src.read_text(encoding='utf-8'),SAMPLE)
    def test_unlabelled_repeat_warning(self):
        from persiandeid.core.common import caution
        r=review('کد ملی: ۱۲۳۴۵۶۷۸۹۰\nتکرار بدون برچسب 1234567890')
        r.choose({'national'})
        output,report=r.verify()
        self.assertEqual(report['repeated_values'],1)
        self.assertTrue(caution(report))
        self.assertIn('1234567890',output)
    def test_number_id_preset(self):
        r=review(SAMPLE);r.preset('id')
        self.assertIn('نازنین',r.view().text);self.assertIn('a0@',r.view().text)
        self.assertNotIn('۰۰۷۴۳۲۱۸۵۶',r.view().text)
        self.assertEqual(len(r.decisions()),3)
    def test_many_words(self):
        from persiandeid.core.repeat_check import repeated_count
        from persiandeid.core.fields import Hit
        words=[f'a{i:03d}' for i in range(150)]
        s=' '.join(words)
        hits=[Hit(i*5,i*5+4,'manual') for i in range(150)]
        self.assertEqual(repeated_count(s,hits,' '.join(words[::3])),50)
