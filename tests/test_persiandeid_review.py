import unittest
from persiandeid.core.review import classify, plan, render

def ev(t,b='surface_label'):
    return {'engine':'regex','types':[t],'basis':b}
def group(a,b,e): return {'raw_span':[a,b],'evidence':e}
def setup(groups,text='abcdefghij'):
    return {'blocks':[{'raw_text':text}]},{'private_evidence_blocks':[{'block_id':1,'groups':groups}]}
class TestReview(unittest.TestCase):
    def test_explicit_id(self): self.assertEqual(classify([ev('NATIONAL_ID')])[0],'REMOVE')
    def test_checksum_not_proof(self): self.assertEqual(classify([ev('NATIONAL_ID','shape_only'),{'engine':'algorithm','checks':[{'status':'pass'}]}])[0],'REVIEW')
    def test_invalid_id(self): self.assertEqual(classify([ev('NATIONAL_ID'),{'engine':'algorithm','checks':[{'status':'fail'}]}])[0],'REMOVE')
    def test_amount(self): self.assertEqual(classify([ev('PRESERVE_AMOUNT'),ev('NATIONAL_ID','shape_only')])[0],'KEEP')
    def test_conflict(self): self.assertEqual(classify([ev('PRESERVE_AMOUNT'),ev('NATIONAL_ID')])[0],'REVIEW')
    def test_person(self): self.assertEqual(classify([{'engine':'ner','type':'PERSON'}])[0],'REVIEW')
    def test_overlap(self):
        d,r=setup([group(1,5,[ev('NATIONAL_ID')]),group(3,8,[ev('PRESERVE_AMOUNT')])]); p=plan(d,r)
        self.assertEqual((p[0]['start'],p[0]['end'],p[0]['action']),(1,8,'REVIEW'))
    def test_pending_blocked(self):
        d,r=setup([group(1,3,[ev('NATIONAL_ID','shape_only')])]); p=plan(d,r)
        with self.assertRaises(ValueError): render(d,p)
        self.assertNotIn('bc',render(d,p,preview=True))
    def test_user_keep(self):
        d,r=setup([group(1,3,[ev('NATIONAL_ID','shape_only')])]); p=plan(d,r)
        self.assertEqual(render(d,p,{p[0]['id']:'KEEP'}),'abcdefghij\n')
    def test_user_remove(self):
        d,r=setup([group(1,3,[ev('NATIONAL_ID','shape_only')]),group(6,8,[ev('NATIONAL_ID')])]); p=plan(d,r)
        self.assertEqual(render(d,p,{p[0]['id']:'REMOVE'}),'a[حذف شد]def[حذف شد]ij\n')
    def test_bad_span(self):
        d,r=setup([group(1,100,[ev('NATIONAL_ID')])]);
        with self.assertRaises(ValueError): plan(d,r)
    def test_generic_role(self): self.assertEqual(classify([{'engine':'legal_review'}])[0],'REVIEW')
if __name__=='__main__': unittest.main()
