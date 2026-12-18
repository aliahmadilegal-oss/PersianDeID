"""PersianDeID NER Lab: synthetic-only comparison, local inference, no corpus access."""
import argparse
import gc
import hashlib
import json
import os
import re
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MODELS = {
    'arman': ('HooshvareLab/bert-fa-base-uncased-ner-arman', '889a2b8'),
    'peyma': ('HooshvareLab/bert-fa-base-uncased-ner-peyma', '8b7b633'),
    'combined': ('HooshvareLab/bert-base-parsbert-ner-uncased', '3d87e20'),
}
LABELS = ('PERSON', 'ORGANIZATION', 'LOCATION')
ALIASES = {'PERS':'PERSON','PER':'PERSON','PERSON':'PERSON','ORG':'ORGANIZATION','ORGANIZATION':'ORGANIZATION','LOC':'LOCATION','LOCATION':'LOCATION'}
MARKER = re.compile(r'\[\[(PERSON|ORGANIZATION|LOCATION)\|([^\[\]]+)\]\]')


def parse_example(marked):
    text = ''
    spans = []
    last = 0
    for m in MARKER.finditer(marked):
        text += marked[last:m.start()]
        start = len(text)
        text += m[2]
        spans.append((start, len(text), m[1]))
        last = m.end()
    text += marked[last:]
    if '[[' in text or ']]' in text:
        raise ValueError('Malformed synthetic annotation')
    return text, set(spans)


def metric(tp, fp, fn):
    p = tp / (tp + fp) if tp + fp else None
    r = tp / (tp + fn) if tp + fn else None
    f = 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else None
    return dict(tp=tp, fp=fp, fn=fn, precision=p, recall=r, f1=f)


def canonical(label):
    label = re.sub(r'^[BI][_-]', '', str(label).upper())
    return ALIASES.get(label)


def normalize_bio_labels(id2label):
    """Normalize label names in memory, preserving token-class IDs and BIO boundaries."""
    result = {}
    for idx, raw in id2label.items():
        name = str(raw).upper()
        if name == 'O':
            result[idx] = 'O'
            continue
        match = re.fullmatch(r'([BI])[-_](.+)', name)
        if not match:
            raise ValueError(f'Unsupported BIO label: {raw!r}')
        prefix, entity = match.groups()
        result[idx] = prefix + '-' + ALIASES.get(entity, entity)
    if len(set(result.values())) != len(result):
        raise ValueError('BIO label normalization creates duplicate labels')
    missing = set(LABELS) - {canonical(label) for label in result.values()}
    if missing:
        raise RuntimeError(f'Model missing required classes {sorted(missing)}; raw labels: {dict(id2label)}')
    for entity in LABELS:
        if not {f'B-{entity}', f'I-{entity}'} <= set(result.values()):
            raise RuntimeError(f'Model missing BIO pair for {entity}')
    return result


def prediction_spans(results, text):
    spans, ignored = set(), Counter()
    for item in results:
        raw_label = item['entity_group']
        label = canonical(raw_label)
        if label is None:
            ignored[str(raw_label)] += 1
            continue
        start, end = item['start'], item['end']
        if not isinstance(start, int) or not isinstance(end, int) or not 0 <= start < end <= len(text):
            raise ValueError('Invalid offsets returned by model')
        spans.add((start, end, label))
    return spans, ignored


def evaluate(examples, predictor):
    counts = {k: Counter() for k in LABELS}
    ignored = Counter()
    missed_examples = 0
    for text, gold in examples:
        pred, other = prediction_spans(predictor(text), text)
        ignored.update(other)
        missed_examples += bool(gold - pred)
        for label in LABELS:
            g = {s for s in gold if s[2] == label}
            p = {s for s in pred if s[2] == label}
            counts[label].update(tp=len(p & g), fp=len(p - g), fn=len(g - p))
    total = sum(counts.values(), Counter())
    return {'micro': metric(total['tp'], total['fp'], total['fn']),
            'per_type': {k: metric(v['tp'],v['fp'],v['fn']) for k,v in counts.items()},
            'examples_with_missed_entity': missed_examples,
            'ignored_other_predictions': dict(ignored)}
