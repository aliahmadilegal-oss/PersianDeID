"""Offline Windows package check. No input documents or browser required."""
import sys
from hashlib import sha256
from pathlib import Path
from io import BytesIO

from pypdf import PdfReader, PdfWriter
from persiandeid.core.intake import ingest_bytes
from persiandeid.studio.print_word import html_view, render_pdf
from persiandeid.studio.studio_host import browsers, make_server
from persiandeid.studio.studio_review import StudioReview, Workspace, configuration


def check(export_pdf=False):
    root = Path(__file__).resolve().parents[2]
    manifest = root / 'MANIFEST.sha256'
    if (root / 'runtime/pythonw.exe').is_file():
        if sys.platform == 'win32' and (not sys.flags.isolated or
                Path(sys.executable).resolve().parent != root / 'runtime'):
            raise RuntimeError('Expected the isolated application runtime')
        entries = manifest.read_text(encoding='utf-8').splitlines()
        if not entries:
            raise RuntimeError('Missing inventory')
        for entry in entries:
            digest, name = entry.split('  ', 1)
            if sha256((root / name).read_bytes()).hexdigest() != digest:
                raise RuntimeError('Package verification failed')
    cfg = configuration()
    review = StudioReview('تلفن: ۰۹۱۲۳۴۵۶۷۸۹، ماده ۲۱۹ قانون مدنی'.encode())
    state = review.configure({}, True)
    if state['fields'] != sorted(cfg['fields']) or len(state['fields']) != 22 or state['auto']:
        raise RuntimeError('Incorrect selection')
    result = review.finish(state)
    expected = 'تلفن: (حذف شده)، ماده ۲۱۹ قانون مدنی'
    blocks = ingest_bytes(review.word, '.docx')['blocks']
    if (result['draft'] != expected or '\n'.join(b['raw_text'] for b in blocks) != expected
            or '۰۹۱۲۳۴۵۶۷۸۹' in html_view(review.word)):
        raise RuntimeError('Word check failed')
    pdf = BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(width=100, height=100)
    writer.write(pdf)
    if len(PdfReader(pdf).pages) != 1:
        raise RuntimeError('PDF library failed')
    if export_pdf:
        document = PdfReader(BytesIO(render_pdf(review.word, browsers())))
        if len(document.pages) != 1 or not document.pages[0].extract_text().strip():
            raise RuntimeError('PDF conversion failed')
    with make_server(Workspace()):
        pass


if __name__ == '__main__':
    check(export_pdf='--export-pdf' in sys.argv)
