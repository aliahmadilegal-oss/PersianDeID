"""PersianDeID extended synthetic benchmark, local models, overlapping word windows."""
import argparse, gc, hashlib, json, os, re, time
from collections import Counter
from pathlib import Path
from persiandeid.core.ner_lab import ROOT, MODELS, LABELS, parse_example, metric, normalize_bio_labels, prediction_spans


def windows(text, tokenizer, limit, overlap=32):
    """Partition on whitespace; validate actual token count in every window."""
    if limit < 8 or overlap < 0:
        raise ValueError('Invalid window settings')
    words = list(re.finditer(r'\S+', text))
    if not words:
        return
    i = 0
    while i < len(words):
        lo, hi, best = i + 1, len(words), i
        while lo <= hi:
            mid = (lo + hi) // 2
            start = 0 if i == 0 else words[i].start()
            end = len(text) if mid == len(words) else words[mid-1].end()
            n = len(tokenizer(text[start:end], truncation=False, verbose=False)['input_ids'])
            if n <= limit:
                best = mid
                lo = mid + 1
            else:
                hi = mid - 1
        if best == i:
            raise ValueError('Single nonspace sequence exceeds model token capacity; refusing truncation')
        start = 0 if i == 0 else words[i].start()
        end = len(text) if best == len(words) else words[best-1].end()
        yield start, end
        if best == len(words):
            break
        i = max(i + 1, best - overlap)


def predict(text, tokenizer, ner, limit, overlap=32, scored=False):
    spans = set()
    count = 0
    for a, b in windows(text, tokenizer, limit, overlap):
        count += 1
        for item in ner(text[a:b]):
            local,_=prediction_spans([item],text[a:b])
            for s,e,label in local:
                span=(a+s,a+e,label)
                if scored:span=(*span,round(float(item.get('score',0)),5))
                spans.add(span)
    return spans, count
