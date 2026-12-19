"""Local regression tests for PersianDeID.cmd. Synthetic memory-only paths."""
import unittest
import json
import re
from threading import Thread
from http.client import HTTPConnection
from pathlib import Path
from persiandeid.studio.studio_host import Workspace, make_server, ROOT
from persiandeid.studio.studio_review import configuration
from persiandeid.core.fields import Review,InputError
from test_desktop import pdf_sample,docx_sample

TEXT='خواهان: سارا نمونه، شماره تماس: +98 912 345 6789\nکد ملی: ۱۲۳۴۵۶۷۸۹۰\nمبلغ: ۲۵۰٬۰۰۰ ریال، تاریخ ۱۴۰۴/۰۸/۱۲، ماده ۲۱۹\nتلفن: ۰۲۱-۸۸۷۷۶۶۵۵'
class WebTests(unittest.TestCase):
    def setUp(self):
        self.app=Workspace()
        self.doc=self.app.start(TEXT.encode(),'.txt','no-ai',{'fields':['phone']})
        self.key={'session':self.doc['session'],'batch':1}
    def update(self,fields=None,**others):
        if fields is not None:others['fields']=fields
        r=self.app.update('configure',dict(self.key,**others))
        self.key['batch']=r['batch']
        return r
    def finish(self,**others):return self.app.update('finish',dict(self.key,**others))
    def test_default_and_opt_out(self):
        opts=configuration()
        default=self.app.start(TEXT.encode(),'.txt','no-ai',{})
        self.assertEqual(default['fields'],sorted(opts['fields']))
        self.assertEqual(default['fields'],opts['presets']['all'])
        self.assertNotIn(opts['numbers'],default['fields'])
        self.assertFalse(default['auto'])
        self.assertEqual([x['action'] for x in default['items'] if x['kind']=='phone'],['REMOVE']*2)
        active=[f for f in default['fields'] if f!='phone']
        narrower=self.app.update('configure',dict(default,fields=active))
        for kind,action in [('date','REVIEW'),('amount','REVIEW'),('law','KEEP'),('phone','KEEP')]:
            rows=[x['action'] for x in narrower['items'] if x['kind']==kind]
            self.assertTrue(rows,kind)
            self.assertEqual(set(rows),{action})
        empty=self.app.start(TEXT.encode(),'.txt','no-ai',{'fields':[]})
        self.assertEqual(empty['fields'],[])
        self.assertFalse(any(x['action']=='REMOVE' for x in empty['items']))
    def test_phone_preset(self):
        cfg=configuration()
        self.assertEqual(len(cfg['fields']),22)
        self.assertEqual(self.doc['fields'],['phone'])
        self.assertEqual(self.doc['totals']['phone'],2)
        self.assertEqual(self.finish()['draft'],TEXT.replace('+98 912 345 6789','(حذف شده)').replace('۰۲۱-۸۸۷۷۶۶۵۵','(حذف شده)'))
    def test_field_change(self):
        r=self.update(['national'])
        selected={x['id']:'REMOVE' for x in r['items'] if x['action']=='REVIEW'}
        self.assertEqual(len(selected),1)
        with self.assertRaisesRegex(InputError,'pending'):self.finish(blank=True)
        self.assertEqual(self.finish(blank=True,choices=selected)['draft'],TEXT.replace('۱۲۳۴۵۶۷۸۹۰','(حذف شده)'))
        self.update(['phone','national'])
        self.assertEqual(self.finish(choices=selected)['report']['removed_count'],3)
        self.update(['numbers'])
        draft=self.finish(choices=selected)['draft']
        self.assertIn('ماده ۲۱۹',draft)
        self.assertNotRegex(draft.replace('۲۱۹',''),r'\d')
        self.update([])
        with self.assertRaises(InputError):self.finish()
    def test_automatic_review(self):
        r=self.update(auto=True)
        with self.assertRaises(InputError):self.finish()
        pending={x['id']:'KEEP' for x in r['items'] if x['action']=='REVIEW'}
        self.assertTrue(pending)
        out=self.finish(choices=pending)['draft']
        self.assertNotIn('سارا نمونه',out);self.assertIn('۲۱۹',out)
    def test_undo_keep(self):
        ids=[x['id'] for x in self.doc['items'] if x['kind']=='phone']
        self.assertIn('+98',self.finish(choices={ids[0]:'KEEP'})['draft'])
        self.assertNotIn('+98',self.finish()['draft'])
    def test_manual(self):
        r=self.finish(manual=[[0,0,6]])
        self.assertTrue(r['draft'].startswith('(حذف شده)'))
        self.assertNotIn('خواهان',r['draft'])
        with self.assertRaises(InputError):self.finish(manual=[[1,8,11]])
        with self.assertRaises(ValueError):self.finish(manual=[[0,1,999]])
    def test_word_and_report(self):
        r=self.finish()
        out=self.app.update('word',dict(self.key,ticket=r['ticket']))
        self.assertEqual(Review(out,'.docx').text,r['draft'])
        self.assertNotIn('سارا',json.dumps(r['report'],ensure_ascii=False))
        self.app.update('discard',dict(self.key,ticket=r['ticket']))
        with self.assertRaises(InputError):self.app.update('word',dict(self.key,ticket=r['ticket']))
    def test_empty_startup(self):
        src=(ROOT/'studio.js').read_text(encoding='utf-8')
        markup=(ROOT/'studio.html').read_text(encoding='utf-8')
        ids=re.findall(r'\bid="([\w-]+)"',markup)
        self.assertEqual(len(ids),len(set(ids)))
        self.assertFalse(set(re.findall(r"\$\('([\w-]+)'\)",src))-set(ids)-{'nothing'})
        for element in ('toggle','speeds','replay','skip','repeat','demoBtn','play','pause','restart'):
            self.assertNotIn(element,ids)
        self.assertNotIn('openDemo(',src.split('async function init()')[-1])
        self.assertIn('resetUI()',src.split('async function init()')[-1])
        self.assertNotIn('data-rate',markup)
        self.assertNotIn('type="video"',markup)
        for button in ('fieldBtn','fieldsDialog','startBtn','barFill','percent'):
            self.assertIn(button,ids)
        self.assertNotIn("api('demo'",src)
        self.assertNotIn("api('analyze'",src.split('async function init()')[-1])
        self.assertIn('B Titr',(ROOT/'studio.css').read_text(encoding='utf-8'))
    def test_stale(self):
        old=dict(self.key)
        self.update(['national'])
        with self.assertRaises(InputError):self.app.update('finish',old)
        self.app.clear()
        with self.assertRaises(InputError):self.finish()
    def test_pdf_docx(self):
        for ext,source in (('.pdf',pdf_sample('phone: 09123456789')),('.docx',docx_sample())):
            r=self.app.start(source,ext,'no-ai',{'fields':['phone']})
            out=self.app.update('finish',r)
            self.assertEqual(out['report']['removed'],{'phone':1})
            self.assertIn('(حذف شده)',out['draft'])
    def test_unchanged_on_failure(self):
        with self.assertRaises(InputError):self.app.start(b'bogus','.docx','no-ai',{})
        self.assertEqual(self.finish()['report']['removed_count'],2)
    def test_masked_parts_of_alphanumeric_fields(self):
        text='ایمیل: example42@legal.invalid'
        r=self.app.start(text.encode(),'.txt','no-ai',{'fields':['numbers']})
        self.assertEqual(r['protected'],[[0,7,len(text)]])
        result=self.app.update('finish',r)
        self.assertEqual(result['draft'],'ایمیل: example(حذف شده)@legal.invalid')
    def test_protocol(self):
        app=Workspace()
        srv=make_server(app,token='unit-testing-only')
        Thread(target=srv.serve_forever,kwargs={'poll_interval':.01},daemon=True).start()
        self.addCleanup(srv.server_close);self.addCleanup(srv.shutdown)
        def req(method,path,content=b'',headers=None):
            c=HTTPConnection('127.0.0.1',srv.server_port,timeout=4)
            c.request(method,path,content,headers or {})
            resp=c.getresponse();data=resp.read();c.close()
            return resp.status,data
        auth={'X-PersianDeID-Token':'unit-testing-only'}
        self.assertEqual(req('GET','/bad')[0],404)
        self.assertEqual(req('POST','/config')[0],403)
        self.assertEqual(req('POST','/clear',headers=dict(auth,Origin='https://other.invalid'))[0],403)
        self.assertEqual(req('GET','/unit-testing-only')[0],200)
        self.assertEqual(req('POST','/config',headers=auth)[0],200)
        self.assertIsNone(app.session)
        for asset in ('/studio.css','/studio.js','/spider.js','/persiandeid.svg','/noto.woff2'):
            self.assertEqual(req('GET',asset)[0],200)
        status,body=req('POST','/analyze',TEXT.encode(),{**auth,'X-PersianDeID-Ext':'.txt','X-PersianDeID-Options':'{"fields":["national"]}'})
        self.assertEqual(status,200)
        data=json.loads(body)
        args={'session':data['session'],'batch':1}
        self.assertEqual(req('POST','/finish',json.dumps(args),auth)[0],400)
        yes={x['id']:'REMOVE' for x in data['items'] if x['action']=='REVIEW'}
        self.assertEqual(json.loads(req('POST','/finish',json.dumps(dict(args,choices=yes)),auth)[1])['report']['removed'],{'national':1})
        opts=dict(args,fields=['phone'])
        self.assertEqual(req('POST','/configure',json.dumps(opts),auth)[0],200)
        args['batch']=2
        result=json.loads(req('POST','/finish',json.dumps(args),auth)[1])
        self.assertEqual(result['report']['removed'],{'phone':2})
        args['ticket']=result['ticket']
        blob=req('POST','/word',json.dumps(args),auth)[1]
        self.assertEqual(Review(blob,'.docx').text,result['draft'])
        self.assertEqual(req('POST','/clear',headers=auth)[0],200)
        self.assertIsNone(app.session)
        self.assertEqual(req('POST','/demo',headers=auth)[0],404)
        self.assertIsNone(app.session)
