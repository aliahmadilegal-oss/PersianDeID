"""PersianDeID document intake and Persian text normalization."""
import io
from pathlib import Path
import re
import xml.etree.ElementTree as ET
from zipfile import BadZipFile, ZipFile

from persiandeid.core.sections import index_sections


WORD = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
MC = "http://schemas.openxmlformats.org/markup-compatibility/2006"
WORD_NAMESPACES = {WORD, "http://purl.oclc.org/ooxml/wordprocessingml/main"}
PART_PATTERN = re.compile(r"word/(header\d*|footer\d*|footnotes|endnotes)\.xml")
PERSIAN_CHARACTERS = str.maketrans(
    "يك0123456789٠١٢٣٤٥٦٧٨٩",
    "یک۰۱۲۳۴۵۶۷۸۹۰۱۲۳۴۵۶۷۸۹",
)
INLINE_SPACING = re.compile(r"[ \t\u00a0\u1680\u2000-\u200a\u202f\u205f\u3000]+")
LINE_BREAKS = re.compile(r"\r\n|[\r\v\u0085\u2028\u2029]")
NORMALIZATION_PATTERN = re.compile(
    f"{INLINE_SPACING.pattern}|{LINE_BREAKS.pattern}|.", re.DOTALL
)


class InputError(ValueError):
    """An input could not be processed."""


def normalize(text):
    """Return normalized text and the half-open raw interval for each character."""
    characters = []
    ranges = []
    for match in NORMALIZATION_PATTERN.finditer(text):
        value = match.group()
        if INLINE_SPACING.fullmatch(value):
            characters.append(" ")
        elif LINE_BREAKS.fullmatch(value):
            characters.append("\n")
        else:
            characters.append(value.translate(PERSIAN_CHARACTERS))
        ranges.append(match.span())
    return "".join(characters), ranges


def word_name(node):
    namespace, _, name = node.tag.rpartition("}")
    return name if namespace[1:] in WORD_NAMESPACES else None


def word_children(node):
    if node.tag == f"{{{MC}}}AlternateContent":
        # Pick one representation so a textbox is not read twice.
        chosen = next(iter(node), None)
        return () if chosen is None else (chosen,)
    return node


def read_docx(path,warnings):
    from persiandeid.core.word_layout import read_layout
    for src,raw,_ in read_layout(path,warnings).blocks:yield src,raw


def read_pdf(path, warnings):
    try:
        from pypdf import PdfReader
        from pypdf.errors import PdfReadError
    except ImportError as error:
        raise InputError("install pypdf to read PDF documents") from error

    warnings.add("pdf_reading_order_unverified")
    try:
        with (path.open("rb") if isinstance(path, Path) else path) as stream:
            reader = PdfReader(stream)
            if reader.is_encrypted:
                raise InputError("encrypted PDF")
            for page_number, page in enumerate(reader.pages, 1):
                content = page.extract_text()
                if not content.strip():
                    warnings.add(f"pdf_no_text_page:{page_number}")
                yield {"page": page_number}, content
    except PdfReadError as error:
        raise InputError("invalid or unsupported PDF") from error


def read_text(path, warnings):
    try:
        with (path.open(encoding="utf-8-sig", newline="") if isinstance(path, Path)
              else io.TextIOWrapper(path,encoding="utf-8-sig",newline="")) as source:
            for number, line in enumerate(source, 1):
                yield {"line": number}, line.removesuffix("\n").removesuffix("\r")
    except UnicodeError as error:
        raise InputError("TXT must use UTF-8") from error


READERS = {".docx": read_docx, ".pdf": read_pdf, ".txt": read_text}


def ingest(path, profile=None):
    """Read ordered text blocks without modifying the source document."""
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix not in READERS:
        raise InputError("supported inputs: DOCX, PDF, TXT")
    return _load(path, suffix, profile)


def ingest_bytes(data, suffix):
    if suffix not in READERS:
        raise InputError('unsupported input')
    return _load(io.BytesIO(data), suffix, None, limited=True)


def _load(path, suffix, profile, limited=False):
    warnings = set()
    blocks = []
    count = 0
    layout=None
    if suffix=='.docx':
        from persiandeid.core.word_layout import read_layout
        layout=read_layout(path,warnings)
        records=layout.blocks
    else:records=((src,value,[]) for src,value in READERS[suffix](path,warnings))
    for source, raw_text,runs in records:
        count += len(raw_text)
        if limited and (len(blocks) >= 25000 or count > 1200000 or len(raw_text)>180000):
            raise InputError('large')
        normalized_text, ranges = normalize(raw_text)
        blocks.append({
            "source": source,"runs":runs,
            "raw_text": raw_text,
            "normalized_text": normalized_text,
            "normalized_to_raw": ranges,
        })
    if not any(block["raw_text"].strip() for block in blocks):
        warnings.add("no_text")
    return {
        "input_format": suffix[1:],"layout":layout.tree if layout else None,
        "blocks": blocks,
        "warnings": sorted(warnings),
        "sections": index_sections(blocks, profile),
    }
