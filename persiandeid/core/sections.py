"""Structural section identifiers and the payment-claim form profile."""
from collections import defaultdict
import re


ROW_PATH = re.compile(r"^(.*?/tbl\[\d+\]/tr\[\d+\])/tc\[\d+\]")
CELL_PATH = re.compile(r"/tc\[\d+\]")
LABEL_SPACING = re.compile(r"[\s\u200c\u200d\u200e\u200f\u202a-\u202e\u2066-\u2069]+")

FORM_LABELS = {
    "مشخصاتطرفین": "party_headers",
    "خواهان": "claimant",
    "خواهانها": "claimant",
    "خوانده": "respondent",
    "خواندگان": "respondent",
    "دلایل": "evidence",
    "دلائل": "evidence",
}


def structural_section(source):
    if "page" in source:
        return "page", source
    if "line" in source:
        return "line", source
    row = ROW_PATH.match(source["xml_path"])
    if row:
        return "table_row", {"part": source["part"], "xml_path": row[1]}
    return "paragraph", source


def first_populated_cell(blocks):
    nonempty = [block for block in blocks if block["normalized_text"].strip()]
    if not nonempty:
        return ""
    cell = CELL_PATH.search(nonempty[0]["source"]["xml_path"])
    if cell is None:
        return ""
    cell_path = nonempty[0]["source"]["xml_path"][:cell.end()]
    return "\n".join(
        block["normalized_text"].strip()
        for block in nonempty
        if block["source"]["xml_path"].startswith(cell_path + "/")
    )


def payment_claim_type(first_cell):
    label = LABEL_SPACING.sub("", first_cell).strip(":：")
    if label in FORM_LABELS:
        return FORM_LABELS[label]
    if label.startswith("وکیل") and len(label) <= 24:
        return "representative"
    if label.startswith(("خواسته", "تعیینخواسته")) and len(label) <= 30:
        return "claim"
    if "منضمات" in label and len(label) <= 30:
        return "evidence"
    if label.startswith(("ریاستمحترم", "شرحدادخواست")):
        return "petition_narrative"
    if "ثبتدادخواست" in label and len(label) <= 35:
        return "filing"
    return None


def label_form_rows(groups, classify_row, required_roles):
    tables = defaultdict(list)
    for section, blocks in groups.values():
        if section["kind"] == "table_row" and section["source"]["part"] == "word/document.xml":
            table_path = section["source"]["xml_path"].rsplit("/", 1)[0]
            role = classify_row(first_populated_cell(blocks))
            tables[table_path].append((section, role))
    for rows in tables.values():
        if required_roles <= {role for _, role in rows}:
            for section, role in rows:
                if role is not None:
                    section["role"] = role


def index_sections(blocks, profile=None):
    """Add document-local block IDs and group blocks by structural source."""
    groups = {}
    for number, block in enumerate(blocks, 1):
        block["block_id"] = f"B{number:04d}"
        kind, source = structural_section(block["source"])
        key = tuple(source.items())
        if key not in groups:
            groups[key] = (
                {
                    "section_id": f"S{len(groups) + 1:04d}",
                    "kind": kind,
                    "source": source,
                    "block_ids": [],
                },
                [],
            )
        section, members = groups[key]
        block["section_id"] = section["section_id"]
        section["block_ids"].append(block["block_id"])
        members.append(block)
    if profile == "payment-claim":
        label_form_rows(groups, payment_claim_type, {"party_headers"})
    elif profile == "criminal-complaint":
        label_form_rows(
            groups, criminal_complaint_type, {"complainant", "accused", "complaint_subject"}
        )
    return [section for section, _ in groups.values()]


def criminal_complaint_type(first_cell):
    label = LABEL_SPACING.sub("", first_cell)
    for prefix, role in (
        ("مشخصاتشاکی", "complainant"),
        ("مشخصاتمتهم", "accused"),
        ("مشخصاتمشتکیعنه", "accused"),
        ("موضوعشکایت", "complaint_subject"),
        ("زمانوقوعجرم", "incident_time"),
        ("تاریخوقوعجرم", "incident_time"),
        ("محلوقوعجرم", "incident_location"),
        ("شرحشکایت", "complaint_narrative"),
        ("ادله", "complaint_evidence"),
        ("دلایلو", "complaint_evidence"),
        ("دلائلو", "complaint_evidence"),
    ):
        if label.startswith(prefix):
            return role
    return None
