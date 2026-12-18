"""Entirely synthetic form used for a paired 0.7/0.8 regression."""
from io import BytesIO
from zipfile import ZipFile, ZIP_DEFLATED
from xml.sax.saxutils import escape

W="http://schemas.openxmlformats.org/wordprocessingml/2006/main"
def para(*texts):
    return '<w:p><w:pPr><w:bidi/></w:pPr>'+''.join('<w:r><w:rPr><w:b/></w:rPr><w:t xml:space="preserve">'+escape(t)+'</w:t></w:r>' if t!='\n' else '<w:r><w:br/></w:r>' for t in texts)+'</w:p>'
def cell(body,span=1,merge=''):
    return '<w:tc><w:tcPr><w:gridSpan w:val="%d"/>'%span+('<w:vMerge w:val="%s"/>'%merge if merge else '')+'</w:tcPr>'+body+'</w:tc>'
def row(*cells):return '<w:tr>'+''.join(c if c.startswith('<w:tc>') else cell(para(c)) for c in cells)+'</w:tr>'
def table(*rows):
    return '<w:tbl><w:tblPr><w:bidiVisual/></w:tblPr>'+''.join(rows)+'</w:tbl>'
def package(body,extras=None):
    b=BytesIO()
    with ZipFile(b,'w',ZIP_DEFLATED) as z:
        z.writestr('word/document.xml','<w:document xmlns:w="'+W+'"><w:body>'+body+'</w:body></w:document>')
        for name,xml in (extras or {}).items():z.writestr(name,xml)
    return b.getvalue()

def sample():
    body=table(row('مشخصات طرفین','نام','نام خانوادگی','نام پدر','کد ملی','تلفن','نشانی'),
      row(cell(para('خواهان'),merge='restart'),cell(para('۱- سارا','\n','۲- فروغ')),cell(para('نیک','‌روش')+para('روشن‌دل')),cell(para('کامران','\n','سهراب')),'۰۰۷۴۳۲۱۸۵۶','۰۹۱۲۳۴۵۶۷۸۹','تهران، خ سرو، ک نگین، پ ۲۴، ط ۳'),
      row(cell(para(''),merge='continue'),'مهتاب','نوبهار','مهران','۱۱۱۱۱۱۱۱۱۱','۰۲۱-۸۸۷۷۶۶۵۵','خیابان آذر، کوچه چمن، پلاک ۴'),
      row('خوانده','کیوان','پاکزاد','سروش','','','خ بهار ک گل پ ۷'),
      row('خواسته',cell(para('تقسیم ترکه مرحوم سامان فرهمند به طرفیت کیوان پاکزاد.'),6)),
      row('دلایل',cell(para('گواهی انحصار وراثت سامان فرهمند، تصویر کارت سارا نیک روش.'),6)))
    body+=para('مطابق ماده ۲۱۹ و مواد ۱۰، ۲۲۰ و ۲۲۱ قانون مدنی و بند ۲ تبصره ۳، مصوب ۱۳۰۷.')+para('پلاک خودرو ۱۲-ب-۳۴۵ ایران ۶۷، محل وقوع حادثه: میدان سپید، مقابل مجتمع گلستان.')+para('کیوان پاکزاد و سارا نيک‌روش در جلسه حاضر شدند.')
    return package(body)
