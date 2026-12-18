from io import BytesIO
from zipfile import ZipFile
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import docx
from persiandeid.studio.studio_review import StudioReview
from persiandeid.core.fields import FIELDS
from docx.enum.table import WD_TABLE_DIRECTION
from docx.shared import Pt
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
src=docx.Document()
src.core_properties.author='سازنده محرمانه'
src.sections[0].header.paragraphs[0].text='شماره پرونده ۱۴۰۳/۷/۱۱۱'
src.sections[0].footer.paragraphs[0].text='شماره تماس ۰۹۱۲۱۲۳۴۵۶۷'
src.add_heading('ریاست محترم دادگاه',0)
t=src.add_table(rows=5,cols=7);t.table_direction=WD_TABLE_DIRECTION.RTL
for i,label in enumerate(['مشخصات طرفین','نام','نام خانوادگی','نام پدر','کدملی','شغل','محل اقامت شهرستان، بخش، دهستان، خیابان، کوچه، پلاک']):
    t.cell(0,i).text=label
t.cell(1,0).merge(t.cell(2,0)).text='خواهان'
for i,values in enumerate([['رخشان','فرهمند','مسعود','۰۰۷۴۳۲۱۸۵۶','فرش‌فروش','قم، خ. گل، ک. ابری، پ. ۲'],['یونس','فراهانی','اکبر','۱۲۳۴۵۶۷۸۹۱','آزاد','خ گل کوچه چمن پلاک ۵'],['بهار','کریمی','آریا','۱۲۳۴۵۶۷۸۹۰','معلم','کوچه مهتاب پلاک ۸']],1):
    for j,v in enumerate(values,1):
        par=t.cell(i,j).paragraphs[0]
        par.add_run(v[:2]).bold=True
        par.add_run(v[2:]).italic=True
t.cell(3,0).text='خوانده'
t.cell(4,0).text='خواسته'
t.cell(4,1).merge(t.cell(4,6)).text='مطالبه وجه از بهار کریمی به موجب ماده ۲۱۹ قانون مدنی.'
par=src.add_paragraph('مرحوم ')
par.add_run('سامان فر');par.add_run('همند').bold=True
src.add_comment(par.runs[0],'نکته محرمانه',author='محرمانه')
t2=src.add_table(rows=1,cols=2)
t2.cell(0,0).text='محل وقوع حادثه'
t2.cell(0,1).text='میدان نقره، مقابل ایستگاه'
out=BytesIO();src.save(out);data=out.getvalue()
doc=StudioReview(data,'.docx')
r=doc.configure({'fields':list(FIELDS)},True)
d=doc.finish({**r,'choices':{it['id']:'REMOVE' for it in doc.items if it['action']=='REVIEW'}})
b=docx.Document(BytesIO(doc.word))
print('Word round trip via python-docx',docx.__version__,d['report']['writer'],len(b.tables),'tables,',d['report']['remaining_selected'],d['report']['removed'],d['report']['warnings'])
assert d['report']['writer']=='structured'
assert len(b.tables)==2 and len(b.tables[0].rows)==5
assert 'ماده ۲۱۹' in b.tables[0].cell(4,1).text
assert 'محرمانه' not in str(b.core_properties.author)
assert len(b.comments)==0
assert len(ZipFile(BytesIO(doc.word)).namelist())==3
assert b.tables[0].table_direction==WD_TABLE_DIRECTION.RTL
assert not any(v in d['draft'] for v in ('رخشان','مسعود','بهار کریمی','فراهانی','۰۹۱۲','سامان','فرهمند','نقره','مهتاب','ابری')),d['draft']
assert 'شهرستان، بخش، دهستان، خیابان، کوچه، پلاک' in b.tables[0].cell(0,6).text
assert 'معلم' in d['draft'] and 'آزاد' in d['draft']
assert out.getvalue()==data

