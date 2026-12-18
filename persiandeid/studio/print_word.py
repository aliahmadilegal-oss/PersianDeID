"""Offline print view from the verified, rebuilt Word package only."""
from pathlib import Path
from io import BytesIO
from html import escape
from zipfile import ZipFile
from xml.etree import ElementTree as ET
import os,subprocess,tempfile,base64,shutil
from persiandeid.core.intake import WORD,InputError

W='{'+WORD+'}'
def html_view(data):
    with ZipFile(BytesIO(data)) as z:
        body=ET.fromstring(z.read('word/document.xml')).find(W+'body')
    def length(x,tag,default=1):
        p=x.find(tag)
        return int(p.get(W+'val',str(default))) if p is not None else default
    def content(node):
        parts=[]
        for x in node:
            if x.tag==W+'p':
                s=''.join(escape(y.text or '') if y.tag==W+'t' else '<br>' if y.tag==W+'br' else '&#9;' if y.tag==W+'tab' else '' for y in x.iter())
                parts.append('<p dir="rtl">'+(s or '&nbsp;')+'</p>')
            elif x.tag==W+'tbl':parts.append(table(x))
        return ''.join(parts)
    def table(node):
        rtl=node.find(W+'tblPr/'+W+'bidiVisual') is not None
        rows=[];live={}
        for tr in node.findall(W+'tr'):
            col=length(tr,W+'trPr/'+W+'gridBefore',0);cells=[];keep={}
            if col:cells.append([col,1,''])
            for tc in tr.findall(W+'tc'):
                span=length(tc,W+'tcPr/'+W+'gridSpan')
                v=tc.find(W+'tcPr/'+W+'vMerge')
                key=(col,span)
                if v is not None and v.get(W+'val')=='continue' and key in live:
                    keep[key]=live[key];keep[key][1]+=1
                else:
                    cell=[span,1,content(tc)];cells.append(cell)
                    if v is not None:keep[key]=cell
                col+=span
            rows.append(cells);live=keep
        return '<table dir="'+('rtl' if rtl else 'ltr')+'">'+''.join('<tr>'+''.join(f'<td colspan="{a}" rowspan="{b}">{c}</td>' for a,b,c in row)+'</tr>' for row in rows)+'</table>'
    font=base64.b64encode((Path(__file__).parent/'assets/NotoNaskhArabic-Regular.ttf').read_bytes()).decode()
    return """<!doctype html><html lang="fa" dir="rtl"><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none';font-src data:;style-src 'unsafe-inline';base-uri 'none'">
<title>PersianDeID</title><style>@font-face{font-family:Fa;src:url(data:font/ttf;base64,"""+font+""")}
@page{size:A4;margin:17mm 15mm}body{margin:0;color:#171717;font:13pt/1.85 Fa,Tahoma,Arial,sans-serif}
p{margin:0 0 5pt;white-space:pre-wrap;overflow-wrap:anywhere;orphans:2;widows:2}
table{width:100%;border-collapse:collapse;table-layout:fixed;margin:6pt 0;font-size:10.5pt}
td{border:.6pt solid #676e74;vertical-align:top;padding:4pt}td p{margin:0}tr{break-inside:avoid}
</style><body>"""+content(body)+'</body></html>'

def office_app():
    if os.name=='nt':
        for var in ('ProgramFiles','ProgramFiles(x86)'):
            if os.environ.get(var):
                exe=Path(os.environ[var])/'LibreOffice/program/soffice.com'
                if exe.is_file():return exe
                if exe.with_suffix('.exe').is_file():return exe.with_suffix('.exe')
    else:
        exe=shutil.which('soffice')
        if exe:return Path(exe)
    return None

def render_pdf(data,browsers):
    from pypdf import PdfReader
    from pypdf.errors import PdfReadError
    office=office_app()
    for app in ([office] if office else [])+browsers:
        if not app.is_file():continue
        try:
            with tempfile.TemporaryDirectory(prefix='persiandeid-print-',ignore_cleanup_errors=True) as folder:
                base=Path(folder).resolve()
                pdf=base/'clean.pdf'
                if app==office:
                    doc=base/'clean.docx'
                    doc.write_bytes(data)
                    cmd=[str(app),'-env:UserInstallation='+(base/'user').as_uri(),
                         '--headless','--nologo','--nodefault','--norestore','--convert-to','pdf:writer_pdf_Export',
                         '--outdir',str(base),str(doc)]
                else:
                    src=base/'clean.html'
                    src.write_text(html_view(data),encoding='utf8')
                    cmd=[str(app),'--headless','--disable-background-networking','--disable-sync',
                        '--disable-extensions','--no-default-browser-check','--no-first-run',
                        '--disable-features=msEdgeFirstRunExperience,msEdgeSignin,Translate',
                        '--user-data-dir='+str(base/'profile'),'--no-pdf-header-footer','--print-to-pdf-no-header',
                        '--print-to-pdf='+str(pdf),src.as_uri()]
                proc=subprocess.run(cmd,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                        timeout=65,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
                if proc.returncode or not pdf.exists():continue
                raw=pdf.read_bytes()
                if not raw.startswith(b'%PDF-') or b'%%EOF' not in raw[-256:]:continue
                check=PdfReader(BytesIO(raw))
                if len(check.pages)>0 and all(p.get('/Contents') is not None for p in check.pages):return raw
        except (OSError,ValueError,PdfReadError,subprocess.TimeoutExpired):continue
    raise InputError('pdf_output')
