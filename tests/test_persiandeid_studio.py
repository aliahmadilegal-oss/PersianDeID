import unittest,tempfile
from pathlib import Path
from persiandeid.studio.session import Studio
from persiandeid.core.verify import verify
from persiandeid.core.review import render
from persiandeid.core.unified import analyze_document
class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.src=Path(self.tmp.name)/'demo.txt'; self.src.write_text('کد ملی: ۱۲۳۴۵۶۷۸۹۰\nخواهان: سارا نمونه‌فر\nمبلغ: ۱۵۰۰۰۰۰۰ ریال',encoding='utf-8')
        self.st=Studio(Path(self.tmp.name)); self.out=self.st.analyze(self.src,'no-ai')
        self.choices={x['id']:'REMOVE' for x in self.out['items'] if x['action']=='REVIEW'}
    def test_review_and_verify(self):
        r=self.st.finish(self.out['session'],self.choices); self.assertTrue(r['report']['decisions_complete']); self.assertFalse(r['report']['publication_cleared']); self.assertNotIn('۱۲۳۴۵۶۷۸۹۰',r['draft']); self.assertIn('۱۵۰۰۰۰۰۰',r['draft'])
    def test_stale(self):
        with self.assertRaises(ValueError): self.st.finish('wrong',self.choices)
    def test_extra_choice(self):
        with self.assertRaises(ValueError): self.st.finish(self.out['session'],{**self.choices,'fake':'KEEP'})
    def test_source_unchanged(self):
        self.st.finish(self.out['session'],self.choices); self.assertIn('۱۲۳۴۵۶۷۸۹۰',self.src.read_text(encoding='utf-8'))
    def test_pending(self):
        if self.choices:
            with self.assertRaises(ValueError): self.st.finish(self.out['session'],{})
    def test_repeated(self):
        doc={'blocks':[{'raw_text':'secret secret'}],'warnings':[]}; items=[{'id':'R1','block':0,'start':0,'end':6,'action':'REMOVE'}]; d=render(doc,items)
        r,_,ids=verify(doc,items,{},d,Path('.'),'no-ai'); self.assertEqual(r['removed_literal_remaining'],1); self.assertEqual(ids,['R1'])
    def test_tamper(self):
        _,doc,items,mode=self.st.session
        with self.assertRaises(ValueError): verify(doc,items,self.choices,'modified',Path('.'),mode)
    def test_empty(self):
        self.src.write_text('',encoding='utf-8')
        with self.assertRaises(ValueError): self.st.analyze(self.src,'no-ai')
        self.assertIsNone(self.st.session)
if __name__=='__main__': unittest.main()
