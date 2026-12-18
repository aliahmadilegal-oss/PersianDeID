"""Reconstructed header positions and synthetic job cells. No private inputs.

Two variations can have identical RC2 diagnostics yet require opposite decisions.
All text and phone data are generated for regression use only.
"""
from form_sample import package,table,row,cell,para
from column_samples import FAMILIES,OCCUPATION
from form_score import paragraph

def form(which=1, job=OCCUPATION, role='مشخصات متهم',names=FAMILIES):
    assert which in (1,2)
    span=which
    n=5+span
    def titled(title,w=1):
        return cell(para(title)+para('راهنما'),w)
    # Rows 1-5 follow the available categorical headers and block count.
    # Unreported values are synthetic. Caption lines do not substitute for data.
    earlier=[
        row('مشخصات',titled('نام'),titled('نام خانوادگی',span),titled('نام پدر'),cell(para('کد ملی'),2)),
        row('مشخصات شاکی','هستی',cell(para('رهیاب'),span),'نیما',cell(para(''),2)),
        row('','',cell(para('تلفن'),span),'۰۹۱۲۱۲۳۴۵۶۷','شغل','آزاد'),
        row('آدرس',cell(para('خیابان بهار، کوچه چهارم'),n-1)),
        row(cell(para('')*3,n))]
    primary=['۱- مهدیس','۲- یوسف','۳- آقای بنیامین'][:4-which]
    phones=['۰۹۱۲۱۲۳۴۵۶۸','۰۹۱۲۱۲۳۴۵۶۹']
    if which==1:phones.append('')
    rows=earlier+[
        row(role,cell(paragraph(primary)),cell(paragraph(list(names)+([''] if which==1 else [])),span),
            job,cell(paragraph(phones),2)),
        row('آدرس',cell(para('خیابان سوم، پلاک ۴'),n-1)),
        row(cell(para('')+para('موضوع شکایت: تحصیل مال از طریق نامشروع')+('' if which==1 else para('')),n))]
    if which==2:rows.append(row('دلایل',cell(para('تصویر مصدق سند'),2),cell(para(''),4)))
    return package(table(*rows))
