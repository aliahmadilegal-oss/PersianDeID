"""PersianDeID unified detection pilot. Local evidence only; never edits documents."""
import argparse
from collections import Counter
from pathlib import Path
from functools import lru_cache
import json
import os
import time
from persiandeid.core.intake import ingest
from persiandeid.core import patterns as regex
from persiandeid.core import algorithm as algorithm
from persiandeid.core import legal_context as legal
from persiandeid.core.ner_lab import MODELS, normalize_bio_labels
from persiandeid.core.ner_extended import predict

ROOT = Path(__file__).resolve().parent

def raw_span(block, a, b):
    offsets = block['normalized_to_raw']
    if not 0 <= a < b <= len(offsets):
        raise ValueError('Invalid normalized span')
    return [offsets[a][0], offsets[b-1][1]]


def merge_evidence(block, preds, times=None):
    text = block['normalized_text']
    groups = {}
    def add(a, b, evidence):
        key = (a, b)
        if key not in groups:
            groups[key] = {'normalized_span': [a,b], 'raw_span': raw_span(block,a,b), 'evidence': []}
        groups[key]['evidence'].append(evidence)
    if times is None:times=Counter()
    prev=time.perf_counter()
    hits = regex.detect(block)
    for hit in hits:
        a,b = hit['normalized_span']
        add(a,b,{'engine':'regex', 'rule':hit['rule_id'], 'types':hit['types'], 'basis':hit['evidence']})
    times['regex']+=time.perf_counter()-prev
    prev=time.perf_counter()
    for hit in algorithm.evaluate_block(block,hits):
        a,b = hit['normalized_span']
        add(a,b,{'engine':'algorithm','checks':hit['checks'],'rule_ids':hit['rule_ids']})
    times['algorithm']+=time.perf_counter()-prev
    all_spans = set()
    for key, spans in sorted(preds.items()):
        for entry in sorted(spans):
            a,b,label=entry[:3]
            ev={'engine':'ner','model':key,'type':label}
            if len(entry)>3:ev['score']=entry[3]
            add(a,b,ev)
            all_spans.add((a,b,label))
    prev=time.perf_counter()
    for hit in legal.analyze(text):
        add(hit.start,hit.end,{'engine':'legal_context','rule':hit.rule,'type':hit.label,'role':hit.role})
    for hit in legal.role_flags(text,all_spans):
        # Advisory only. No suppression and no text excerpts.
        add(hit.start,hit.end,{'engine':'legal_review','rule':hit.rule,'type':hit.label})
    times['legal_context']+=time.perf_counter()-prev
    return [groups[k] for k in sorted(groups)]


@lru_cache(maxsize=2)
def _load_cpu(dest,revision):
    # Restrict caching to model resources. Never cache document input or results.
    from transformers import AutoTokenizer, AutoModelForTokenClassification, pipeline
    tokenizer = AutoTokenizer.from_pretrained(dest, local_files_only=True, trust_remote_code=False, use_fast=True)
    if not tokenizer.is_fast:
        raise RuntimeError('Fast tokenizer required')
    model = AutoModelForTokenClassification.from_pretrained(dest, local_files_only=True, trust_remote_code=False, weights_only=True)
    model.config.id2label = normalize_bio_labels(model.config.id2label)
    model.config.label2id = {v:k for k,v in model.config.id2label.items()}
    model.eval()
    limit = min(512,int(model.config.max_position_embeddings), int(tokenizer.model_max_length))
    tokenizer.model_max_length = limit
    ner = pipeline('token-classification', model=model, tokenizer=tokenizer, aggregation_strategy='simple', device=-1)
    return tokenizer,ner,limit


def run_model(key, blocks, model_dir, notify=None):
    from persiandeid.core.runtime_info import REVISIONS, revision_file
    begin=time.perf_counter()
    os.environ.update(HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1', HF_HUB_DISABLE_TELEMETRY='1')
    import torch
    if tuple(map(int,torch.__version__.split('+')[0].split('.')[:2])) < (2,6):
        raise RuntimeError('Use current patched PyTorch >=2.6')
    dest = model_dir / key
    rev = json.loads(revision_file(dest).read_text(encoding='utf-8-sig'))
    if rev['repo'] != MODELS[key][0] or rev['revision']!=REVISIONS[key]:
        raise ValueError('Unexpected model provenance')
    previous=_load_cpu.cache_info().hits
    tokenizer,ner,limit=_load_cpu(dest,rev['revision'])
    cached=_load_cpu.cache_info().hits>previous
    start = time.perf_counter()
    rows = []; windows = 0
    if notify:notify(0)
    for index,block in enumerate(blocks,1):
        spans,n = predict(block['normalized_text'],tokenizer,ner,limit,scored=True)
        if notify:notify(index)
        rows.append(spans); windows += n
    stats = {'provenance':{k:rev[k] for k in ('repo','revision')},'load_seconds':round(start-begin,3),'windows':windows,'seconds':round(time.perf_counter()-start,3),'token_limit':limit}
    stats['cached']=cached
    return rows,stats


def analyze_document(document, model_dir, mode='union', predictor=run_model, details=False):
    keys = {'union':('peyma','combined'),'peyma':('peyma',),'no-ai':()}[mode]
    blocks = document['blocks']
    rows = {}; stats = {}
    for key in keys:
        rows[key], stats[key] = predictor(key,blocks,model_dir)
        if len(rows[key]) != len(blocks):
            raise ValueError('Prediction block count mismatch')
    totals = Counter(); by_type = Counter(); evidence_blocks = []
    for i,block in enumerate(blocks):
        groups = merge_evidence(block,{key:rows[key][i] for key in keys})
        totals['span_groups'] += len(groups)
        for group in groups:
            for ev in group['evidence']:
                totals[ev['engine']] += 1
                if ev['engine'] in ('ner','legal_context'):
                    by_type[ev['type']] += 1
            if len({ev['engine'] for ev in group['evidence'] if ev['engine'] != 'legal_review'}) > 1:
                totals['multi_engine_groups'] += 1
        if details:
            evidence_blocks.append({'block_id':i+1,'source':block['source'],'groups':groups})
    report = {'engine':'PersianDeID Unified Detection v0.1','mode':mode,'input_format':document['input_format'],
              'blocks':len(blocks),'parser_warnings':document['warnings'],'model_stats':stats,
              'counts':dict(totals),'ner_and_legal_type_evidence_counts':dict(by_type),
              'notes':['Detection only; no publication clearance or redaction.',
                       'Evidence counts are not unique persons or accuracy metrics.',
                       'Offsets are block-local, half-open; raw text means extracted text, not original file bytes.',
                       'Cross-block relationships and overlap resolution not implemented.',
                       'Images and hidden content not comprehensively inspected.']}
    if details: report['private_evidence_blocks'] = evidence_blocks
    return report
