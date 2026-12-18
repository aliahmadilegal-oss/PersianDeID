import json
import unittest
from tempfile import TemporaryDirectory
from zipfile import ZipFile
from pathlib import Path
from persiandeid.core.intake import ingest, normalize
from persiandeid.core.unified import merge_evidence, analyze_document, ROOT

class TestUnified(unittest.TestCase):
    def block(self,text):
        n,o=normalize(text)
        return dict(raw_text=text,normalized_text=n,normalized_to_raw=o,source={'line':1})
    def test_all_evidence(self):
        b=self.block('خواهان: نادر نمونه؛ کد ملی: ۱۲۳۴۵۶۷۸۹۰')
        a=b['normalized_text'].index('نادر')
        groups=merge_evidence(b,{'peyma':{(a,a+len('نادر نمونه'),'PERSON')}})
        self.assertEqual({e['engine'] for g in groups for e in g['evidence']},{'regex','algorithm','ner','legal_context'})
    def test_offset(self):
        b=self.block('خواهان:   نادر نمونه')
        a=b['normalized_text'].index('نادر'); groups=merge_evidence(b,{'peyma':{(a,a+len('نادر نمونه'),'PERSON')}})
        self.assertEqual(b['raw_text'][groups[0]['raw_span'][0]:groups[0]['raw_span'][1]],'نادر نمونه')
    def test_overlap_preserved(self):
        b=self.block('نادر نمونه'); g=merge_evidence(b,{'peyma':{(0,4,'PERSON')},'combined':{(0,10,'PERSON')}})
        self.assertEqual(len(g),2)
    def test_same_span_sources(self):
        b=self.block('نادر نمونه'); g=merge_evidence(b,{'peyma':{(0,10,'PERSON')},'combined':{(0,10,'PERSON')}})
        self.assertEqual(len(g),1); self.assertEqual(len(g[0]['evidence']),2)
    def test_invalid_id_retained(self):
        b=self.block('کد ملی: ۱۲۳۴۵۶۷۸۹۰'); g=merge_evidence(b,{})
        self.assertTrue(any(c['type']=='NATIONAL_ID' and c['status']=='fail' for x in g for e in x['evidence'] if e['engine']=='algorithm' for c in e['checks']))
    def test_no_ai_and_no_text(self):
        d=ingest(ROOT/'synthetic_demo.txt')
        def never(*a): raise AssertionError('AI called')
        r=analyze_document(d,ROOT,'no-ai',never)
        self.assertNotIn('نیلوفر',json.dumps(r,ensure_ascii=False)); self.assertNotIn('private_evidence_blocks',r)
        self.assertGreater(r['counts']['regex'],0)
    def test_injected_predictor(self):
        d=ingest(ROOT/'synthetic_demo.txt')
        def fake(key,blocks,model_dir): return [set() for _ in blocks],{'fake':True}
        r=analyze_document(d,ROOT,'union',fake,True)
        self.assertEqual(set(r['model_stats']),{'peyma','combined'}); self.assertEqual(len(r['private_evidence_blocks']),len(d['blocks']))
    def test_docx_parser_integration(self):
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/'synthetic.docx'
            with ZipFile(path,'w') as z:
                z.writestr('word/document.xml','<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>خواهان: نادر نمونه</w:t></w:r></w:p><w:p><w:r><w:t>کد ملی: ۱۲۳۴۵۶۷۸۹۰</w:t></w:r></w:p></w:body></w:document>')
            report=analyze_document(ingest(path),ROOT,'no-ai',details=True)
            self.assertEqual(report['input_format'],'docx')
            self.assertEqual(report['blocks'],2)
            self.assertEqual(report['counts']['legal_context'],1)
            self.assertGreater(report['counts']['regex'],0)
    def test_bad_offsets(self):
        with self.assertRaises(ValueError): merge_evidence(self.block('نام'),{'peyma':{(0,99,'PERSON')}})
    def test_advisory(self):
        g=merge_evidence(self.block('مورث'),{'peyma':{(0,4,'PERSON')}})
        self.assertEqual({e['engine'] for e in g[0]['evidence']},{'ner','legal_review'})
if __name__=='__main__': unittest.main()
