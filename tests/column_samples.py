"""Reconstructed grid geometry only. All document text is synthetic."""
from form_sample import row, table, cell, para, package
from form_score import paragraph
FAMILIES=('نیکوآیین','پاینده مهر')
OCCUPATION='سازنده و مدیر عامل'
def layout(which=1, numbered=True, names=FAMILIES, first=None, job=OCCUPATION, prefix_rows=None):
    assert which in (1,2)
    a=which==1
    n=6 if a else 7
    if first is None:
        first=['مهدیس','یوسف','آقای بنیامین'][:3 if a else 2]
        if numbered:first=[str(j)+'- '+v for j,v in enumerate(first,1)]
    # Only the length before row 6 is known. No assumed column labels in rows 1–5.
    rows=prefix_rows or [row(cell(para('')*k,n)) for k in (4,5,5,5,5)]
    rows=rows+[
        row('مشخصات متهم',cell(paragraph(first)),cell(paragraph(list(names)+([''] if a else [])),1 if a else 2),
            job,cell(para('')*(3 if a else 2),2)),
        row('آدرس',cell(para('خیابان سرو، کوچه باغ، پلاک ۴'),n-1)),
        row(cell(para('')+para('موضوع شکایت: تحصیل مال از طریق نامشروع')+('' if a else para('')),n))]
    if not a:rows.append(row('دلایل',cell(para('تصویر مصدق سند'),2),cell(para(''),4)))
    return package(table(*rows))
