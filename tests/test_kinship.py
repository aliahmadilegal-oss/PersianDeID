"""Regression cases for separate, in-memory kinship decisions in PersianDeID."""
import sys,unittest,os,json,subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from test_studio08 import review,finish,decisions
from persiandeid.studio.studio_review import StudioReview,MASK,InputError
from persiandeid.core.intake import ingest_bytes
from form_sample import package,para,table,row
from kinship_score import make,PAIRS,LAYOUTS,NEGATIVES
from check_kinship import check,MODES
from persiandeid.core.context08 import GIVEN

class KinshipTests(unittest.TestCase):
    def test_exact_name_shape_all_layouts(self):
        self.assertNotIn(PAIRS[0][1].split()[0],GIVEN)
        for style,label in enumerate(LAYOUTS):
            with self.subTest(layout=label):
                d=review(make(style))
                self.assertEqual(d.lines[20],'خوانده')
                self.assertEqual(d.lines[22],''.join(PAIRS[0]))
                hits=[(d.lines[22][x['start']:x['end']],x['action']) for x in d.items if x['block']==22]
                self.assertEqual(hits,[(PAIRS[0][1],'REMOVE'),(PAIRS[0][3],'REMOVE')])
                f=finish(d)
                self.assertEqual(f['draft'].splitlines()[22],MASK+' فرزند '+MASK)
                self.assertFalse(f['report']['publication_cleared'])
                self.assertEqual('\n'.join(b['raw_text'] for b in ingest_bytes(d.word,'.docx')['blocks']),f['draft'])
                for j in (20,24,25,33,35,40,46):
                    self.assertEqual(d.lines[j],f['draft'].splitlines()[j])
                res=check(make(style))
                self.assertEqual(res['status'],'pass')
                self.assertEqual(res['independent_word_edits'],dict.fromkeys(MODES,True))
                self.assertTrue(res['word_and_grid_ok'] and res['both_masked_cue_preserved'])

    def test_unknown_names_and_repetition_in_same_document(self):
        person=PAIRS[0][1]
        d=review('خوانده\n\n'+''.join(PAIRS[0])+'\nموضوع درخواست\nامضای '+person+' پیوست است.')
        self.assertIn((person,'REVIEW'),decisions(d,'person'))
        self.assertNotIn(person,finish(d)['draft'])
        self.assertFalse(decisions(review('امضای '+person+' پیوست است.'),'person'))

    def test_variants_keep_delimiters_and_honorifics(self):
        for prefix,person,sep,parent in (*PAIRS,
            ('آقای «','پژمان همایون','» فرزند «','کامبیز'),
            ('','پژمان همایون',' فرزندِ ','کامبیز'),
            ('','پژمان همایون','‌فرزند‌','کامبیز'),
            ('','پژمان\u200e همایون','\u200f فرزند \u200f','کامبیز'),
            ('','پژمان همایون',' فرزند ','علی‌اکبر')):
            suffix='»' if sep.endswith('«') else ''
            raw='خوانده\n\n'+prefix+person+sep+parent+suffix
            d=review(raw)
            self.assertEqual(finish(d)['draft'],raw.replace(person,MASK).replace(parent,MASK),sep)

    def test_unanchored_or_blank_parent_requires_review(self):
        d=review(''.join(PAIRS[0]))
        self.assertIn((PAIRS[0][1],'REVIEW'),decisions(d,'person'))
        with self.assertRaises(InputError):finish(d,choices={})
        for v in ['...','نامشخص','']:
            d=review('خوانده\n'+PAIRS[0][1]+' فرزند '+v)
            self.assertEqual(decisions(d,'person'),[(PAIRS[0][1],'REVIEW')])

    def test_no_automatic_transfer_over_headers(self):
        value=''.join(PAIRS[0])
        for raw in ('خوانده\n\n\n'+value,'خوانده\nموضوع\n'+value,
             package(table(row('خوانده'))+table(row(value)))):
            self.assertIn((PAIRS[0][1],'REVIEW'),decisions(review(raw),'person'))

    def test_person_field_filter_and_other_controls(self):
        txt='خوانده\n\n'+''.join(PAIRS[0])+'، تلفن ۰۹۱۲۱۲۳۴۵۶۷ طبق ماده ۱۳۱۳ قانون مدنی'
        d=review(txt,{'fields':['phone']})
        self.assertEqual(finish(d)['draft'],txt.replace('۰۹۱۲۱۲۳۴۵۶۷',MASK))
        d=review(txt,{'fields':['person']})
        self.assertEqual(finish(d)['draft'],txt.replace(PAIRS[0][1],MASK).replace(PAIRS[0][3],MASK))
        d=review(txt,{'auto':True})
        self.assertEqual([x['action'] for x in d.items if x['kind']=='person'],['REMOVE','REMOVE'])

    def test_legal_words_not_people(self):
        for t in NEGATIVES:
            for src in ('خوانده\n\n'+t,package(table(row('خوانده',t)))):
                with self.subTest(text=t):
                    self.assertFalse(decisions(review(src),'person'))
        for t in ('خواهان اعسار از پرداخت محکوم به را درخواست کرد.','خوانده استشهادیه اعسار را ارائه نمود.',
                    'اینجانب تمایل به پرداخت دارم.','خوانده تمایل ندارد.','خواهان تمایل دارد.'):
            self.assertFalse(decisions(review(t),'person'))
        for v in ('تمایل','اعساری'):
            self.assertIn(v,[x for x,_ in decisions(review('نام خانوادگی: '+v),'person')])

    def test_roles_do_not_enter_mask(self):
        t='دریافت‌کننده وجه شایسته فروزان، فرزند عبدالله، ذیل رسید را امضا کرد.'
        self.assertEqual(finish(review(t))['draft'],t.replace('شایسته فروزان',MASK).replace('عبدالله',MASK))
        for intro in ('خواهان: ','خوانده: ','محکوم علیه: ','نام و نام خانوادگی: '):
            d=review(intro+''.join(PAIRS[0]))
            self.assertEqual(finish(d)['draft'],intro+MASK+' فرزند '+MASK)

    def test_readonly_cli_and_sanitized_failure(self):
        with TemporaryDirectory() as t:
            path=Path(t)/'private source.docx'
            raw=make(3)
            path.write_bytes(raw)
            command=[sys.executable,'-B','-S','-E',str(Path(__file__).with_name('check_kinship.py').resolve())]
            env=dict(os.environ,PERSIANDEID_KINSHIP_INPUT=str(path))
            for opts,expected in [([],0),(['--line','21'],2)]:
                run=subprocess.run(command+opts,env=env,capture_output=True,cwd=t,timeout=25)
                self.assertEqual((run.returncode,run.stderr),(expected,b''))
                v=json.loads(run.stdout)
                self.assertEqual(v['kinship_summary']['status'],'pass' if expected==0 else 'inspect')
                self.assertTrue(v['kinship_summary']['source_unchanged'])
                self.assertTrue(json.dumps(v,ensure_ascii=False).isascii())
                self.assertNotIn('private source',str(v))
                self.assertNotIn(t,str(v))
            self.assertEqual(list(Path(t).iterdir()),[path])
            self.assertEqual(path.read_bytes(),raw)
            path.write_bytes(b'bad')
            run=subprocess.run(command,env=env,capture_output=True,cwd=t,timeout=25)
            self.assertEqual(run.returncode,1)
            self.assertEqual(json.loads(run.stdout),{'status':'check_failed','publication_cleared':False})

    def test_wrong_boundary_is_never_pass(self):
        original=StudioReview.configure
        def wrong(d,options,initial=False):
            state=original(d,options,initial)
            for x in d.items:
                if x['block']==22 and x['start']==0:x['end']-=1
            return state
        with patch.object(StudioReview,'configure',wrong):
            result=check(make(0))
        self.assertEqual(result['status'],'inspect')
        self.assertFalse(result['party_exact'])
        self.assertFalse(result['separate_spans'])
