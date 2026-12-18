"""Build a fresh text-only document. Never repack an input DOCX/PDF."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
from xml.sax.saxutils import escape
import json,re,io,os
from persiandeid.core.intake import InputError

CT='''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Default Extension="xml" ContentType="application/xml"/>
<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
</Types>'''
RELS='''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
</Relationships>'''
ROOT='<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'
STYLE='<w:p><w:pPr><w:bidi/><w:spacing w:after="100" w:line="380"/><w:jc w:val="right"/></w:pPr><w:r><w:rPr><w:rFonts w:ascii="Calibri" w:cs="B Titr"/><w:sz w:val="24"/><w:szCs w:val="24"/><w:lang w:bidi="fa-IR"/></w:rPr>'
END='<w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1200" w:right="1320" w:bottom="1200" w:left="1320" w:header="720" w:footer="720" w:gutter="0"/></w:sectPr></w:body></w:document>'

def word_bytes(text):
    if re.search(r'[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]',text): raise InputError('control')
    data=io.BytesIO()
    def para(line):
        return STYLE+'<w:tab/>'.join('<w:t xml:space="preserve">'+escape(v)+'</w:t>' for v in line.split('\t'))+'</w:r></w:p>'
    with ZipFile(data,'w',ZIP_DEFLATED) as z:
        z.writestr('[Content_Types].xml',CT)
        z.writestr('_rels/.rels',RELS)
        z.writestr('word/document.xml',ROOT+''.join(para(line) for line in text.split('\n'))+END)
    return data.getvalue()

def save_new(path,source,txt,report,report_only=False):
    path=Path(path)
    if source is not None and (path.resolve()==Path(source).resolve() or
        (path.exists() and Path(source).exists() and path.samefile(source))):
        raise InputError('same')
    ext=path.suffix.lower()
    if report_only and ext=='.json':
        blob=json.dumps(report,ensure_ascii=False,indent=2).encode()
    elif not report_only and ext=='.txt': blob=txt.encode('utf-8')
    elif not report_only and ext=='.docx': blob=word_bytes(txt)
    else: raise InputError('format')
    try: f=path.open('xb')
    except FileExistsError as e: raise InputError('exists') from e
    try:
        with f:
            f.write(blob)
            f.flush()
            os.fsync(f.fileno())
    except Exception:
        path.unlink(missing_ok=True)
        raise
    return path
