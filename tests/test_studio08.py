"""Synthetic regression tests for the production 0.8 Studio flow."""
import unittest,io,json,os,re,hashlib
from unittest.mock import patch
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
from xml.etree import ElementTree as ET
from form_sample import sample,package,table,row,cell,para,W
from persiandeid.studio.studio_review import StudioReview,Workspace,InputError,FIELDS
from persiandeid.core.intake import ingest_bytes
from persiandeid.core.ner_extended import predict,windows
from persiandeid.core.ner_lab import normalize_bio_labels
from persiandeid.core.runtime_info import ModelError,REVISIONS,check_meta
from persiandeid.core.word_layout import verify_docx
from persiandeid.bench.evaluation import (find_files,evaluate,digest,annotation_input,metrics,case,version,load_index,
                        validate_gold)
from persiandeid.bench.evaluation_window import write_labels

ALL={'fields':list(FIELDS)}
def review(data,options=ALL,mode='no-ai',runner=None):
    doc=StudioReview(data if isinstance(data,bytes) else data.encode(),'.docx' if isinstance(data,bytes) else '.txt',mode,runner=runner)
    doc.configure(options,True)
    return doc
def decisions(doc,kind=None):
    return [(doc.text[h.a:h.b],i['action']) for h,i in zip(doc.pool,doc.items) if kind is None or h.field==kind]
def finish(doc,review='REMOVE',**kw):
    options=dict(session=doc.sid,batch=doc.batch,choices={item['id']:review for item in doc.items if item['action']=='REVIEW'})
    options.update(kw)
    return doc.finish(options)
def make_shape(data):
    def render(k):
        rows=[]
        for i,n in enumerate(data['table_shapes'][k]):
            cells=[cell(para('سند')) for _ in range(n)]
            if i==0 and k==0 and len(data['table_shapes'])>data['sequence'].count('tbl'):
                cells[0]=cell(render(1)+para('پایان'))
            rows.append(row(*cells))
        return table(*rows)
    content=[];j=0
    for x in data['sequence']:
        if x=='tbl':content.append(render(j));j+=1
        else:content.append(para('ماده ۲۱۹، تلفن: ۰۹۱۲۱۲۳۴۵۶۷'))
    if data['textboxes']:
        content.append('<w:p><w:r><w:drawing><w:txbxContent>'+para('متن در کادر')+'</w:txbxContent></w:drawing></w:r></w:p>')
    return package(''.join(content))

class FormTests(unittest.TestCase):
    def test_paired_cases(self):
        data=sample();copy=digest(data)
        d=review(data)
        self.assertEqual(len(decisions(d,'person')),18)
        self.assertEqual(len(decisions(d,'law')),7)
        self.assertEqual(sum(v=='REVIEW' for _,v in decisions(d)),3)
        self.assertTrue(all(a=='KEEP' for _,a in decisions(d,'law')+decisions(d,'row')))
        with self.assertRaisesRegex(InputError,'pending'):finish(d,choices={})
        result=finish(d);r=result['report'];draft=result['draft']
        self.assertEqual(r['removed_count'],27)
        self.assertEqual(r['writer'],'structured')
        self.assertEqual(r['remaining_selected'],{})
        for v in ('سارا','فروغ','نیک','نوبهار','کیوان','کامران','سهراب','مهتاب','سروش','مهران','پاکزاد','سامان','فرهمند','سرو','کوچه','ایران ۶۷','میدان سپید','۰۹۱۲','۱۱۱۱۱۱۱۱۱۱'):
            self.assertNotIn(v,draft);self.assertNotIn(v,json.dumps(r,ensure_ascii=False))
        self.assertIn('ماده ۲۱۹ و مواد ۱۰، ۲۲۰ و ۲۲۱ قانون مدنی و بند ۲ تبصره ۳، مصوب ۱۳۰۷.',draft)
        self.assertIn('۱- (حذف شده)\n۲- (حذف شده)',draft)
        self.assertIn('نام پدر',draft)
        self.assertFalse(r['publication_cleared']);self.assertEqual(copy,digest(data))
        word=ZipFile(io.BytesIO(d.word)).read('word/document.xml').decode()
        for tag in ('w:tbl','w:gridSpan','w:bidiVisual','w:vMerge','w:b/','w:br'):self.assertIn(tag,word)
        self.assertEqual(word.count('<w:tr>'),6)
        self.assertEqual(word.count('<w:tc>'),32)
    def test_run_map(self):
        d=ingest_bytes(sample(),'.docx')
        b=next(p for p in d['blocks'] if p['raw_text']=='نیک‌روش')
        self.assertEqual([(p['start'],p['end'],p['run']) for p in b['runs']],[(0,3,1),(3,7,2)])
        self.assertIn('/t[',b['runs'][1]['node'])
        self.assertEqual((b['source']['row'],b['source']['col']),(2,2))
        self.assertTrue(b['section_id'])
    def test_run_boundary_manual(self):
        d=review(package(para('😀 مورد',' محر','مانه',' دنباله')))
        self.assertEqual(finish(d,manual=[[0,2,14]])['draft'],'😀 (حذف شده) دنباله')
    def test_multiple_edits_one_run(self):
        d=review(package(para('الف ۰۹۱۲۱۲۳۴۵۶۷ ب ۰۹۱۲۱۲۳۴۵۶۸ پ')))
        self.assertEqual(finish(d)['draft'],'الف (حذف شده) ب (حذف شده) پ')
    def test_name_splits_in_cell(self):
        d=review(package(table(row('نام و نام خانوادگی','نام پدر','نشانی'),
            row('۱- امیر امیری ۲- سارا رضایی','سامان و داود','خ. سروش ک. سرو پ. ۳'))))
        out=finish(d)['draft']
        for n in ('امیر','سارا','سامان','داود','سروش'):self.assertNotIn(n,out)
        self.assertIn('۲-',out)
    def test_linked(self):
        d=review(sample())
        result=finish(d,linked=True)
        t=result['draft'];matches=re.findall(r'به طرفیت (\[شخص \d+\])',t)
        self.assertEqual(len(matches),1);self.assertGreaterEqual(t.count(matches[0]),3)
        self.assertNotIn('کیوان',str(result['report']))
    def test_adjacent_and_nested_tables(self):
        sub=table(row('نام پدر','فرهاد'),row('نشانی','خیابان سمن پلاک ۳'))
        main=table(row('نام و نام خانوادگی','نگین سحرخیز'),row(cell(sub+para(''),2)))
        d=review(package(main));out=finish(d)
        self.assertEqual(d.engines['structure']['tables'],2)
        self.assertNotIn('فرهاد',out['draft']);self.assertNotIn('نگین',out['draft'])
        self.assertEqual(out['report']['writer'],'structured')
        self.assertEqual(ZipFile(io.BytesIO(d.word)).read('word/document.xml').count(b'<w:tbl>'),2)
    def test_company_and_representative(self):
        d=review(package(table(row('خوانده','شرکت سرو آبی به نمایندگی خانم ستاره آزاده'))))
        self.assertIn(('شرکت سرو آبی','REMOVE'),decisions(d,'org'))
        self.assertIn(('ستاره آزاده','REMOVE'),decisions(d,'person'))
        self.assertIn('به نمایندگی',finish(d)['draft'])
    def test_bad_merge_fallback(self):
        data=package(table(row(cell(para('تلفن ۰۹۱۲۱۲۳۴۵۶۷'),merge='continue'))))
        d=review(data);r=finish(d)
        self.assertEqual(r['report']['writer'],'fallback');self.assertTrue(r['warning'])
    def test_external_parts(self):
        junk='SENSITIVE-DONT-COPY'
        extra={'docProps/core.xml':junk,'docProps/thumbnail.jpeg':junk,'word/comments.xml':junk,
          'customXml/item1.xml':junk,'word/media/img.png':junk,'word/embeddings/object.dat':junk,
          'word/_rels/document.xml.rels':'<Relationships><Relationship TargetMode="External" Target="'+junk+'"/></Relationships>'}
        for k in ('header1','footer1','footnotes','endnotes'):
            extra['word/'+k+'.xml']='<w:hdr xmlns:w="'+W+'">'+para('شماره تماس: ۰۹۱۲۱۲۳۴۵۶۷')+'</w:hdr>'
        body='<w:p><w:r><w:drawing><w:txbxContent>'+para('۰۹۱۲۱۲۳۴۵۶۷')+'</w:txbxContent></w:drawing></w:r>'
        body+='<w:r><w:rPr><w:vanish/></w:rPr><w:t>'+junk+'</w:t></w:r><w:del><w:r><w:delText>'+junk+'</w:delText></w:r></w:del></w:p>'
        d=review(package(body,extra));r=finish(d)
        self.assertEqual(r['report']['removed_count'],5)
        for k in ('comments','thumbnail','hidden','revisions','metadata','custom_xml','embedded','external','image_not_read','textbox_inline'):
            self.assertIn('docx_'+k,d.warnings)
        with ZipFile(io.BytesIO(d.word)) as z:
            self.assertEqual(len(z.namelist()),3)
            for v in z.namelist():
                self.assertNotIn(junk.encode(),z.read(v));self.assertNotIn('۰۹۱۲'.encode(),z.read(v))
    def test_refuse_different_preview(self):
        doc=review(sample());d=finish(doc)
        with self.assertRaisesRegex(InputError,'writer'):verify_docx(doc.word,d['draft']+'۱')
    def test_all_structural_signatures(self):
        # Generate shapes from parameters, never from an archive fingerprint file.
        shapes = []
        for i in range(68):
            tables = [[1 + ((i + r) % 6) for r in range(1 + i % 7)]]
            if i % 3 == 0:
                tables.append([2, 1])
            shapes.append(dict(sequence=['p', 'tbl'] + ['p'] * (i // 14),
                               table_shapes=tables, textboxes=bool(i % 2)))
        self.assertEqual(len(shapes),68)
        for i,shape in enumerate(shapes):
            with self.subTest(i=i):
                doc=review(make_shape(shape));out=finish(doc)
                self.assertEqual(out['report']['writer'],'structured')
                self.assertIn('ماده ۲۱۹',out['draft']);self.assertNotIn('۰۹۱۲',out['draft'])
                self.assertEqual(doc.engines['structure']['tables'],len(shape['table_shapes']))
                if shape['textboxes']:self.assertIn('متن در کادر',out['draft'])

class SemanticTests(unittest.TestCase):
    def test_legal_digits_and_private(self):
        preserved='مطابق مواد ۲۱۹، 220 و ٢۲۱ قانون مدنی، بند ۴، تبصره ۲ جزء ۳، ماده ۹ ق. آ. د. م. مصوب ۱۳۷۹ و رأی وحدت رویه شماره ۷۳۳ مورخ ۱۳۹۳/۷/۱۵'
        private=' و دادنامه شماره ۱۲۳۴۵۶ و پرونده کلاسه ۱۴۰۲/۱۲۳ و بایگانی ۱۲۳۴۵۶۷'
        for opts in (ALL,{'fields':['numbers']},{'auto':True}):
            d=review(preserved+private,opts);t=finish(d)['draft']
            self.assertIn(preserved,t);self.assertNotRegex(t[len(preserved):],r'\d')
    def test_law_over_unknown(self):
        d=review('طبق ماده ۱۲۳۴۵۶۷۸۹۰ و ماده ۱۹۰')
        self.assertIn(('۱۲۳۴۵۶۷۸۹۰','REVIEW'),decisions(d))
        self.assertIn(('۱۹۰','KEEP'),decisions(d))
    def test_protect_law_even_when_alone(self):
        d=review('ماده ۲۱۹ قانون مدنی',{'fields':['law']})
        self.assertEqual(decisions(d),[('۲۱۹','KEEP')])
    def test_plates(self):
        for n in ('۱۲ ب ۳۴۵ ایران ۶۷','۱۲ب۳۴۵۶۷','12A345-IR67','۱۲-الف-۳۴۵-۶۷','۲۳ ج ۹۱۲ ایران ۷۷'):
            with self.subTest(n=n):self.assertEqual(finish(review('پلاک خودرو '+n))['draft'],'پلاک خودرو (حذف شده)')
        self.assertFalse(decisions(review('مواد ۱۲ و ۳۴۵ و تاریخ ۱۴۰۴/۰۷/۱۴'),'plate'))
    def test_location_and_address(self):
        text='تهران، خ. آزادی، ک. گل، پ. ۴، ط. ۲، واحد ۶'
        d=review('نشانی: '+text+'، کد پستی ۵۵۵۵۵۶۶۶۶۶\nمحل وقوع حادثه: میدان سپید، مقابل پل شرقی.')
        self.assertIn((text,'REMOVE'),decisions(d));self.assertIn(('میدان سپید، مقابل پل شرقی','REVIEW'),decisions(d))
    def test_name_boundaries(self):
        t='به وکالت از امیر سحرخیز و به طرفیت مهتاب مرادی فرزند علی در خصوص فسخ قرارداد.'
        self.assertEqual(finish(review(t))['draft'],'به وکالت از (حذف شده) و به طرفیت (حذف شده) فرزند (حذف شده) در خصوص فسخ قرارداد.')
    def test_aliases(self):
        d=review('خواهان: کیان ماه‌نشان\nکيان ماه نشان و ماه‌نشان و ماه‌نشام و ناماه‌نشانک')
        self.assertIn(('کيان ماه نشان','REMOVE'),decisions(d))
        self.assertIn(('ماه‌نشان','REVIEW'),decisions(d));self.assertIn(('ماه‌نشام','REVIEW'),decisions(d))
        self.assertIn('ناماه‌نشانک',finish(d)['draft'])
    def test_invalid_does_not_disappear(self):
        d=review('کد ملی: ۱۱۱۱۱۱۱۱۱۱ تلفن: ۰۹۱۲۱۲۳۴۵۶۷')
        self.assertEqual(d.items[0]['reason'],'invalid')
        self.assertIn('۱۱۱۱۱۱۱۱۱۱',finish(d,'KEEP')['draft'])
        self.assertNotIn('۱۱۱۱۱۱۱۱۱۱',finish(d)['draft'])
    def test_legal_amount_and_date(self):
        d=review('مبلغ ۳۰۰۰۰۰۰۰۰ ریال و تاریخ ۱۴۰۴/۰۸/۱۲ و ماده ۲۱۹')
        self.assertEqual(decisions(d,'amount'),[('۳۰۰۰۰۰۰۰۰','REVIEW')])
        self.assertEqual(decisions(d,'date'),[('۱۴۰۴/۰۸/۱۲','REVIEW')])
    def test_no_false_auto_on_roles(self):
        text='خواهان و خوانده در جلسه حاضر شدند. دادگاه عمومی حقوقی صالح است. مورث در این سند نامشخص است.'
        self.assertNotIn('REMOVE',[x[1] for x in decisions(review(text))])
    def test_disabled_fields(self):
        d=review(sample(),{'fields':['phone']});r=finish(d)
        self.assertEqual(r['report']['removed'],{'phone':2});self.assertIn('سارا',r['draft'])
    def test_tags_after_save(self):
        d=review(sample());r=finish(d,linked=True)
        self.assertEqual(r['report']['remaining_fields'],{})

class Engines(unittest.TestCase):
    def test_no_ai(self):
        with patch('persiandeid.core.unified.run_model',side_effect=AssertionError):
            r=review('خواهان: علی شایان، تلفن ۰۹۱۲۱۲۳۴۵۶۷')
            self.assertEqual(r.engines['peyma']['status'],'skipped')
            self.assertGreater(r.engines['legal_context']['evidence'],0)
            self.assertGreater(r.engines['algorithm']['evidence'],0)
    def test_fail_closed(self):
        def failed(*args):raise RuntimeError('PRIVATE')
        with self.assertRaises(ModelError) as caught:review('نام خصوصی',mode='union',runner=failed)
        self.assertNotIn('PRIVATE',str(caught.exception))
        self.assertEqual(caught.exception.trace['peyma']['status'],'failed')
    def test_bad_alignment(self):
        with self.assertRaises(ModelError):review('سلام',mode='peyma',runner=lambda *a:([{(0,10,'PERSON')}],{}))
    def test_ner_role_and_coverage(self):
        def fake(key,blocks,path):
            return [{(0,6,'PERSON'),(8,17,'PERSON',.7)}],{}
        doc=review('خواهان، نگین احمدی',mode='union',runner=fake)
        self.assertEqual(doc.engines['combined']['status'],'ran')
        self.assertIn(('خواهان','KEEP'),decisions(doc))
        self.assertTrue(any(i['action']=='REVIEW' for i in doc.items))
    def test_chunk_overlap(self):
        s=' '.join(['فرضی']*23+['نشان']+['فرضی']*26)
        tok=lambda text,**kw:{'input_ids':[0]*(2+len(text.split()))}
        def model(t):
            return [{'entity_group':'PER','start':m.start(),'end':m.end(),'score':.8} for m in re.finditer('نشان',t)]
        found,n=predict(s,tok,model,12,3)
        self.assertGreater(n,1);self.assertEqual(found,{(s.index('نشان'),s.index('نشان')+4,'PERSON')})
        with self.assertRaises(ValueError):list(windows('xxxx',lambda *a,**kw:{'input_ids':[1]*15},10))
    def test_metadata(self):
        with TemporaryDirectory() as base:
            root=Path(base);p=root/'peyma';p.mkdir()
            self.assertEqual(check_meta(root,'peyma'),'missing')
            meta={'repo':'HooshvareLab/bert-fa-base-uncased-ner-peyma','revision':REVISIONS['peyma'][:8]}
            m=p/'persiandeid_model_revision.json';m.write_text(json.dumps(meta))
            self.assertEqual(check_meta(root,'peyma'),'revision')
            meta['revision']=REVISIONS['peyma'];m.write_text(json.dumps(meta))
            self.assertEqual(check_meta(root,'peyma'),'incomplete')
    def test_alias_labeling(self):
        m=normalize_bio_labels(dict(enumerate(['O','B-pers','I_PERS','B-org','I-ORG','B-loc','I_location'])))
        self.assertEqual(m[1],'B-PERSON')
    def test_progress(self):
        stages=[]
        w=Workspace()
        w.start(sample(),'.docx','no-ai',ALL,notify=lambda k,i,n:stages.append((k,i,n)))
        self.assertEqual(stages[0][0],'parser');self.assertEqual(stages[-1][0],'decision')
        self.assertTrue(any(k=='detection' and i==n>1 for k,i,n in stages))

class LocalEvaluation(unittest.TestCase):
    def test_separation(self):
        with TemporaryDirectory() as base:
            path=Path(base)
            for name in ('01 - Synthetic A','03 - Synthetic B','other','01 - ناشناس'):
                d=path/name;d.mkdir();(d/'ملف محرمانه.docx').write_bytes(sample())
            self.assertEqual([sid for sid,_ in find_files(path)],['C001-D0001'])
            self.assertEqual([sid for sid,_ in find_files(path,'holdout')],['C003-D0001'])
            self.assertEqual(load_index()["reserved"],[3])
            with self.assertRaises(ValueError):evaluate(path,'holdout')
            result=evaluate(path)
            self.assertEqual(result['selected'],1);self.assertFalse(result['accuracy_measured'])
            self.assertNotIn('محرمانه',str(result));self.assertNotIn('کیوان',str(result))
    def test_scoring(self):
        with TemporaryDirectory() as base:
            path=Path(base);folder=path/'01 - Synthetic A';folder.mkdir()
            data=package(para('ماده ۲۱۹ تلفن ۰۹۱۲۱۲۳۴۵۶۷'))
            file=folder/'نمونه.docx';file.write_bytes(data)
            h,t=annotation_input(file);a=t.index('۰');b=t.index('۲')
            record={'sha256':h,'complete':True,'spans':[[a,a+11,'phone','REMOVE'],[b,b+3,'law','KEEP']]}
            gold=path/'labels.json';write_labels(gold,{'C001-D0001':record})
            r=evaluate(path,goldfile=gold);s=r['summary']
            self.assertEqual((s['f1'],s['direct_full_coverage'],s['legal_damage']),(1,1,0))
            self.assertNotIn(h,str(r))
            with self.assertRaises(ValueError):validate_gold(record,'wrong',t)


class AdditionalChecks(unittest.TestCase):
    def test_hidden_style_chains(self):
        invisible='شناسه خصوصی'
        extra={'word/styles.xml':f'<w:styles xmlns:w="{W}"><w:style w:styleId="X"><w:rPr><w:vanish/></w:rPr></w:style><w:style w:styleId="Y"><w:basedOn w:val="X"/></w:style></w:styles>'}
        raw=package(para('شماره تماس: ۰۹۱۲۱۲۳۴۵۶۷')+'<w:p><w:r><w:rPr><w:rStyle w:val="Y"/></w:rPr><w:t>'+invisible+'</w:t></w:r></w:p>',extra)
        d=review(raw)
        self.assertNotIn(invisible,d.text);self.assertIn('docx_hidden',d.warnings)
        self.assertNotIn(invisible,finish(d)['draft'])
    def test_title_and_coparties(self):
        d=review('خواهان: آقای حسن بهنام و پدرام نقشبند و مهناز بختیاری')
        self.assertIn(('پدرام نقشبند','REVIEW'),decisions(d))
        t=finish(d)['draft'];self.assertIn('آقای',t);self.assertNotIn('بختیاری',t)
    def test_review_by_single_field(self):
        d=review('طرف قرارداد: ستاره نقره‌ای',{'fields':['org']})
        self.assertEqual(d.items[0]['action'],'REVIEW')
    def test_rule_does_not_consume_role(self):
        t='خوانده مدعی پرداخت وجه است. وکیل پایه یک دادگستری'
        self.assertFalse(decisions(review(t),'person'))
    def test_merged_address_header(self):
        header='محل اقامت شهرستان، بخش، دهستان، خیابان، کوچه، پلاک'
        d=review(package(table(row('نام',header),row('یونس','یزد خ. باران ک. سبز پ. ۲'))))
        self.assertIn(header,finish(d)['draft'])
    def test_placement_unchanged(self):
        d=review('خواهان: آقای حسن بهنام\nماده ۹ قانون مدنی')
        self.assertIn('آقای (حذف شده)',finish(d)['draft'])
    def test_normalized_duplicate(self):
        from persiandeid.core.fields import Hit
        from persiandeid.core.repeat_check import repeated_count
        self.assertEqual(repeated_count('۰۹۱۲-۱۲۳-۴۵۶۷',[Hit(0,13,'phone')],'تکرار 09121234567'),1)
    def test_repeated_word_outputs(self):
        d=review('خواهان: سارا اصغری\nسارا اصغری و خوانده')
        a=finish(d,linked=True)
        self.assertEqual(a['draft'].count('[شخص ۱]'),2)
        b=finish(d,blank=True)
        self.assertNotIn('سارا',b['draft']);self.assertNotIn('شخص',b['draft'])
    def test_offline_loader_contract_with_test_double(self):
        from types import SimpleNamespace
        from persiandeid.core import unified
        from persiandeid.core.ner_lab import MODELS
        import sys
        calls=[]
        class Tok:
            is_fast=True
            model_max_length=1024
            def __call__(self,s,**kw):return {'input_ids':s.split()}
        class Token:
            @classmethod
            def from_pretrained(cls,p,**kwargs):calls.append(kwargs);return Tok()
        class Net:
            @classmethod
            def from_pretrained(cls,p,**kwargs):
                calls.append(kwargs)
                return SimpleNamespace(config=SimpleNamespace(max_position_embeddings=1024,
                    id2label=dict(enumerate(['O','B-pers','I_PERS','B-org','I-ORG','B-loc','I_location']))),eval=lambda:None)
        def fake(task,**kw):
            self.assertEqual(kw['device'],-1);self.assertEqual(kw['aggregation_strategy'],'simple')
            self.assertEqual(kw['model'].config.id2label[1],'B-PERSON')
            return lambda t:[{'start':0,'end':3,'entity_group':'PERSON','score':.75}]
        libs={'torch':SimpleNamespace(__version__='2.6.0'),'transformers':SimpleNamespace(AutoTokenizer=Token,AutoModelForTokenClassification=Net,pipeline=fake)}
        with TemporaryDirectory() as base,patch.dict(sys.modules,libs),patch.dict(os.environ,{}):
            p=Path(base)/'peyma';p.mkdir()
            (p/'persiandeid_model_revision.json').write_text(json.dumps({'revision':REVISIONS['peyma'],'repo':MODELS['peyma'][0]}))
            self.addCleanup(unified._load_cpu.cache_clear)
            for idx in range(2):
                rows,info=unified.run_model('peyma',[{'normalized_text':'رضا'}],p.parent)
                self.assertEqual(rows,[{(0,3,'PERSON',.75)}]);self.assertEqual(info['token_limit'],512)
                self.assertEqual(info['cached'],bool(idx))
            self.assertEqual(os.environ['HF_HUB_OFFLINE'],'1');self.assertEqual(len(calls),2)
            self.assertTrue(calls[-1]['weights_only'])
            for opt in calls:
                self.assertTrue(opt['local_files_only']);self.assertFalse(opt['trust_remote_code'])

