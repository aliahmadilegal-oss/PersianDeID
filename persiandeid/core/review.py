"""Local PersianDeID decision + review + text reconstruction pilot. No publication clearance."""
import argparse
from collections import Counter
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parent
AUTO_IDS = {'NATIONAL_ID','POSTAL_CODE','PHONE','MOBILE','CASE_ID','JUDGMENT_ID','ARCHIVE_ID','BANK_ACCOUNT','BANK_CARD','IBAN','ORGANIZATION_ID','REGISTRATION_ID','BIRTH_CERTIFICATE_ID','VEHICLE_PLATE','EMAIL'}
PRESERVE = {'PRESERVE_AMOUNT','PRESERVE_LAW_ARTICLE'}


def classify(evidence):
    regex = [e for e in evidence if e['engine']=='regex']
    types = {t for e in regex for t in e['types']}
    anchored = {t for e in regex if e['basis']=='surface_label' for t in e['types']}
    typed = {e['type'] for e in evidence if e['engine'] in ('ner','legal_context')}
    if any(e['engine']=='legal_review' for e in evidence):
        return 'REVIEW','advisory_flag'
    if types & {'REVIEW_DATE','PROPERTY_REGISTRATION'}:
        return 'REVIEW','context_sensitive'
    if anchored & PRESERVE:
        if anchored & AUTO_IDS or typed or any(e['basis'] in ('mobile_prefix','iban_prefix') or 'EMAIL' in e['types'] for e in regex):
            return 'REVIEW','conflicting_evidence'
        return 'KEEP','explicit_legal_value'
    if typed:
        # Names, organizations and locations may be relevant to the legal analysis.
        return 'REVIEW','entity_context'
    if len(anchored & AUTO_IDS)==1 and not anchored-PRESERVE-AUTO_IDS:
        return 'REMOVE','explicit_identifier'
    if len(anchored & AUTO_IDS)>1:
        return 'REVIEW','ambiguous_identifier'
    # Exact patterns, but no explicit field: retain for manual review.
    return 'REVIEW','unresolved_candidate'


def plan(document, report):
    blocks=document['blocks']; result=[]
    rows=report['private_evidence_blocks']
    if len(rows)!=len(blocks): raise ValueError('Missing evidence blocks')
    for i,(block,row) in enumerate(zip(blocks,rows)):
        if row['block_id']!=i+1: raise ValueError('Block mismatch')
        raw=block['raw_text']; groups=[]
        for g in row['groups']:
            a,b=g['raw_span']
            if not (isinstance(a,int) and isinstance(b,int) and 0<=a<b<=len(raw)):
                raise ValueError('Invalid span')
            action,reason=classify(g['evidence'])
            kinds=[]
            for e in g['evidence']:
                if e['engine']=='regex':
                    if e['basis']=='surface_label': kinds.insert(0,e['types'][0])
                    elif len(e['types'])==1: kinds.append(e['types'][0])
                elif e['engine'] in ('ner','legal_context'): kinds.append(e['type'])
            groups.append({'start':a,'end':b,'action':action,'reason':reason,'kind':kinds[0] if kinds else 'UNKNOWN_NUMBER'})
        clusters=[]
        for g in sorted(groups,key=lambda x:(x['start'],x['end'])):
            if clusters and g['start']<clusters[-1][-1]:
                items,end=clusters[-1]; items.append(g); clusters[-1]=(items,max(end,g['end']))
            else: clusters.append(([g],g['end']))
        for items,end in clusters:
            actions={g['action'] for g in items}
            # Any conflicting or uncertain overlap goes to review, never silently kept.
            action=next(iter(actions)) if len(actions)==1 else 'REVIEW'
            if len(items)>1 and action=='REMOVE': action='REVIEW'
            result.append({'kind':items[0]['kind'],'id':f'R{len(result)+1:05d}','block':i,'start':items[0]['start'],'end':end,'action':action,'reason':'+'.join(sorted({g['reason'] for g in items}))})
    return result


def render(document, items, choices=None, preview=False):
    choices=choices or {}; by_block={}
    for item in items:
        action=item['action']
        if action=='REVIEW':
            action=choices.get(item['id'])
            if action not in ('REMOVE','KEEP'):
                if not preview: raise ValueError('Unresolved review items')
                action='PENDING'
        if action not in ('REMOVE','KEEP','PENDING'): raise ValueError('Invalid action')
        if action!='KEEP': by_block.setdefault(item['block'],[]).append((item['start'],item['end'], '[نیازمند بررسی]' if action=='PENDING' else '[حذف شد]'))
    output=[]
    for i,block in enumerate(document['blocks']):
        text=block['raw_text']
        for a,b,replacement in sorted(by_block.get(i,[]),reverse=True): text=text[:a]+replacement+text[b:]
        output.append(text)
    return '\n'.join(output)+'\n'
