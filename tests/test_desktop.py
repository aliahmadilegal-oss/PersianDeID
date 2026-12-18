"""Offline fixtures only. No access to the user's documents or real NER weights."""
from io import BytesIO
import json
from pathlib import Path
import unittest
from zipfile import ZipFile

from persiandeid.studio.session import Studio, ROOT
from persiandeid.core.intake import ingest_bytes, InputError
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject


def pdf_sample(text=None):
    out=BytesIO()
    pdf=PdfWriter()
    page=pdf.add_blank_page(290,200)
    if text:
        n=NameObject
        font=DictionaryObject({n('/Type'):n('/Font'),n('/Subtype'):n('/Type1'),n('/BaseFont'):n('/Helvetica')})
        page[n('/Resources')]=DictionaryObject({n('/Font'):DictionaryObject({n('/F1'):pdf._add_object(font)})})
        stream=DecodedStreamObject()
        stream.set_data(('BT /F1 12 Tf 10 100 Td ('+text+') Tj ET').encode('ascii'))
        page[n('/Contents')]=pdf._add_object(stream)
    pdf.write(out)
    return out.getvalue()


def docx_sample():
    out=BytesIO()
    with ZipFile(out,'w') as z:
        for part,text in [('document','شماره پرونده: ۱۲۳۴۵۶۷۸۹۰۱۲۳۴۵۶۷۸'),('header1','تلفن: ۰۹۰۰۰۰۰۰۰۰۰')]:
            z.writestr('word/'+part+'.xml','<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:p><w:r><w:t>'+text+'</w:t></w:r></w:p></w:document>')
    return out.getvalue()


class DesktopTests(unittest.TestCase):
    def setUp(self):
        self.app=Studio(Path('models-none'))

    def sample(self,text):
        return self.app.start(ingest_bytes(text.encode(),'.txt'),'no-ai')

    def test_manual_unicode(self):
        line='😀 شهر سبز'
        r=self.sample(line)
        out=self.app.finish(r['session'],{},[[0,2,5]])
        self.assertEqual(out['draft'],'😀 [حذف شد] سبز\n')
        self.assertEqual(out['report']['manual_spans'],1)

    def test_manual_overlaps(self):
        r=self.sample('کد ملی: ۱۲۳۴۵۶۷۸۹۰')
        for span in ([[0,8,10]],[[0,-1,6]],[[0,0,100]],[[1,1,3]],[[True,0,2]], [[0,0,2],[0,1,4]]):
            with self.assertRaises(ValueError):
                self.app.finish(r['session'],{},span)

    def test_docx_in_memory(self):
        doc=ingest_bytes(docx_sample(),'.docx')
        r=self.app.start(doc,'no-ai')
        self.assertEqual([x['kind'] for x in r['items']],['CASE_ID','PHONE'])
        d=self.app.finish(r['session'],{})['draft']
        self.assertEqual(d.count('[حذف شد]'),2)
        self.assertNotIn('۰۹۰۰۰۰۰۰۰۰۰',d)

    def test_textual_pdf(self):
        r=self.app.start(ingest_bytes(pdf_sample('Email: sample@example.invalid'),'.pdf'),'no-ai')
        self.assertIn('pdf_reading_order_unverified',r['warnings'])
        self.assertEqual(r['items'][0]['kind'],'EMAIL')
        self.assertNotIn('example.invalid',self.app.finish(r['session'],{})['draft'])

    def test_image_only_pdf(self):
        with self.assertRaises(InputError):
            self.app.start(ingest_bytes(pdf_sample(),'.pdf'),'no-ai')

    def test_demo(self):
        r=self.app.analyze(ROOT/'demo.txt','no-ai')
        self.assertEqual(len(r['items']),21)
        choices={x['id']:'REMOVE' for x in r['items'] if x['action']=='REVIEW'}
        out=self.app.finish(r['session'],choices)
        self.assertEqual(out['report']['removed_groups'],18)
        self.assertEqual(out['report']['removed_literal_remaining'],0)
        self.assertNotIn('نمونه‌فر',out['draft'])
        self.assertNotIn('example@',out['draft'])
        self.assertIn('۸۵۰٬۰۰۰٬۰۰۰',out['draft'])

    def test_automatic_override(self):
        r=self.sample('کد ملی: 0123456789\nمبلغ: ۱۲۳۴ ریال')
        out=self.app.finish(r['session'],{'R00001':'KEEP','R00002':'REMOVE'})
        self.assertIn('0123456789',out['draft'])
        self.assertNotIn('۱۲۳۴',out['draft'])
        self.assertGreater(out['report']['rescan_review_or_remove'],0)
        self.assertNotIn('0123456789',json.dumps(out['report'],ensure_ascii=False))

    def test_extra_patterns(self):
        r=self.sample('شماره همراه: 0912-345-6789\nکد ملی: ۱۲۳-۴۵۶۷۸۹-۰\nایمیل: test@demo.invalid.')
        self.assertEqual([x['kind'] for x in r['items']],['MOBILE','NATIONAL_ID','EMAIL'])
        self.assertEqual(self.app.finish(r['session'],{})['draft'].count('[حذف شد]'),3)

    def test_repr_input(self):
        t='عبارت <b>آزمایش</b>'
        self.assertEqual(self.sample(t)['lines'],[t])
        with self.assertRaises(InputError):
            ingest_bytes(b'\xff\xff','.txt')
        with self.assertRaises(InputError):
            ingest_bytes(b'1234','.docx')
        with self.assertRaises(InputError):
            ingest_bytes(b'1234','.doc')

