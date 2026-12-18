import sys,json,unittest,io
from pathlib import Path
from http.client import HTTPConnection
from threading import Thread
from tempfile import TemporaryDirectory
from unittest.mock import patch
from test_studio08 import review,finish,decisions
from persiandeid.studio.studio_host import Workspace,make_server
from persiandeid.studio.studio_review import configuration
from form_sample import sample,para,package
from persiandeid.studio.print_word import html_view,render_pdf,office_app
from persiandeid.bench.evaluation import evaluate
from persiandeid.core.intake import ingest_bytes
from pypdf import PdfReader

class Preview(unittest.TestCase):
    def test_uniform_studio_marker(self):
        source='مثال\nخواهان: آرش نمونه‌پور\nتلفن ۰۹۱۲۱۲۳۴۵۶۷'
        work=Workspace()
        doc=work.start(source.encode(),'.txt','no-ai',{'fields':['person','phone']})
        choices={x['id']:'REMOVE' for x in doc['items'] if x['action']=='REVIEW'}
        self.assertEqual(configuration()['mask'],'(حذف شده)')
        for legacy in ({},{'blank':True},{'linked':True}):
            with self.subTest(legacy=legacy):
                reply=work.update('finish',{**doc,**legacy,'choices':choices,'manual':[[0,0,4]]})
                self.assertEqual(reply['draft'],'(حذف شده)\nخواهان: (حذف شده)\nتلفن (حذف شده)')
                self.assertEqual(reply['report']['replacement'],'mask')
                self.assertEqual(reply['report']['manual_count'],1)
                word=work.update('word',dict(doc,ticket=reply['ticket']))
                actual='\n'.join(b['raw_text'] for b in ingest_bytes(word,'.docx')['blocks'])
                self.assertEqual(actual,reply['draft'])
                self.assertEqual(html_view(word).count('(حذف شده)'),3)
                self.assertNotIn('نمونه‌پور',html_view(word))
    def test_partial(self):
        d=review('خواهان: آرش نمونه‌پور\nآرش ن. پور در جلسه شرکت کرد.')
        self.assertIn(('آرش ن. پور','REVIEW'),decisions(d,'person'))
        self.assertNotIn('آرش',finish(d)['draft'])
        self.assertIn('آرش ن. پور',finish(d,'KEEP')['draft'])
    def test_wrong_initial(self):
        d=review('خواهان: آرش نمونه‌پور\nآرش س. پور در جلسه شرکت کرد.')
        self.assertNotIn('short_family',[i['rule'] for i in d.items])
    def test_address(self):
        for street in ['کوچهٔ','کوچه','کوچۀ']:
            a=street+' سپید، واحد ۲'
            d=review('نشانی: تهران، خیابان بهار، پلاک ۱۰\nارسال مرسوله به '+a+' انجام شد.')
            self.assertIn((a,'REVIEW'),decisions(d,'address'))
            self.assertIn('به (حذف شده) انجام شد.',finish(d)['draft'])
            self.assertFalse(finish(d)['marks'])
            x=finish(d,'KEEP')
            self.assertIn(a,[x['draft'][l:r] for l,r,k in x['marks'] if k=='address'])
    def test_inline_edited_label(self):
        d=review('نشانی: تهران، خیابان سرو، پلاک ۷\nتقاضای رسیدگی به استناد ماده ۲۱۹ قانون مدنی')
        self.assertFalse(finish(d)['report']['remaining_selected'])
        self.assertTrue(decisions(review('نشانی\nتهران بزرگ، خانه هفتم'),'address'))
    def test_print_view(self):
        d=review(sample());finish(d)
        page=html_view(d.word)
        for t in ['<table','rowspan="2"','colspan="6"','۲۱۹','(حذف شده)']:self.assertIn(t,page)
        self.assertNotIn('کیوان',page)
        d=review('شماره تماس ۰۹۱۲۱۲۳۴۵۶۷\n<script>alert(1)</script>')
        finish(d)
        self.assertIn('&lt;script&gt;',html_view(d.word))
        self.assertNotIn('<script>',html_view(d.word))
    def test_aggregate(self):
        with TemporaryDirectory() as tmp:
            sub=Path(tmp)/'01 - Synthetic A';sub.mkdir()
            (sub/'سند.docx').write_bytes(sample())
            out=evaluate(Path(tmp));s=out['summary']
            self.assertEqual(s['either_warning_docs'],s['remaining_docs']+s['repeat_docs']-s['both_warning_docs'])
            self.assertNotIn('کیوان',str(out))
    def test_slots(self):
        srv=make_server(Workspace(),token='testing')
        Thread(target=srv.serve_forever,kwargs={'poll_interval':.01},daemon=True).start()
        self.addCleanup(srv.server_close);self.addCleanup(srv.shutdown)
        def post(slot,path,body=b''):
            con=HTTPConnection('127.0.0.1',srv.server_port,timeout=10)
            con.request('POST','/'+path,body if isinstance(body,bytes) else json.dumps(body),
               {'X-PersianDeID-Token':'testing','X-PersianDeID-File':slot,'X-PersianDeID-Ext':'.txt'})
            res=con.getresponse();data=res.read();con.close()
            return res.status,data
        tickets={}
        for slot,txt in [('1','پرونده اول'),('2','پرونده دوم')]:
            x=json.loads(post(slot,'analyze',(txt+' تماس ۰۹۱۲۱۲۳۴۵۶۷').encode())[1])
            msg={'session':x['session'],'batch':x['batch']}
            y=json.loads(post(slot,'finish',msg)[1]);tickets[slot]=dict(msg,ticket=y['ticket'])
        self.assertEqual(post('2','word',tickets['1'])[0],400)
        for k in ('1','2'):
            blob=post(k,'word',tickets[k])[1]
            text=ingest_bytes(blob,'.docx')['blocks'][0]['raw_text']
            self.assertIn(('اول' if k=='1' else 'دوم'),text);self.assertNotIn('۰۹۱۲',text)
        with patch('persiandeid.studio.print_word.render_pdf',return_value=b'%PDF-fixture') as convert:
            self.assertEqual(post('1','pdf',tickets['2'])[0],400)
            convert.assert_not_called()
            self.assertEqual(post('2','pdf',tickets['2']),(200,b'%PDF-fixture'))
            self.assertEqual(convert.call_args.args[0],blob)
        post('1','clear')
        self.assertEqual(post('1','word',tickets['1'])[0],400)
        self.assertEqual(post('2','word',tickets['2'])[0],200)
        post('2','clear-all')
        self.assertEqual(post('2','word',tickets['2'])[0],400)
    @unittest.skipUnless(office_app(),'Optional LibreOffice')
    def test_real_pdf(self):
        d=review(package(para('PERSIANDEIDCHECK')+para('شماره تماس 09121234567')+para('ENDCHECK')))
        finish(d)
        pdf=render_pdf(d.word,[])
        pages=PdfReader(io.BytesIO(pdf)).pages
        txt=''.join(page.extract_text() for page in pages)
        self.assertIn('PERSIANDEIDCHECK',txt);self.assertIn('ENDCHECK',txt)
        self.assertNotIn('09121234567',txt)
