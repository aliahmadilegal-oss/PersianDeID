"""Private draft verification. No publication clearance."""
from collections import Counter
from persiandeid.core.review import render, plan
from persiandeid.core.intake import normalize
from persiandeid.core.unified import analyze_document


def normalized(s):
    return normalize(s)[0].casefold()


def verify(document, items, choices, draft, models_dir, mode, analyzer=analyze_document):
    expected_ids={x['id'] for x in items if x['action']=='REVIEW'}
    if set(choices)!=expected_ids or any(v not in ('KEEP','REMOVE') for v in choices.values()):
        raise ValueError('Unresolved or invalid decisions')
    if render(document,items,choices)!=draft:
        raise ValueError('Draft differs from review plan')
    removed=[]
    for x in items:
        if x['action']=='REMOVE' or choices.get(x['id'])=='REMOVE':
            raw=document['blocks'][x['block']]['raw_text'][x['start']:x['end']]
            if raw.strip(): removed.append((x['id'],normalized(raw)))
    norm=normalized(draft)
    remaining=[i for i,value in removed if value in norm]
    # Fresh extraction blocks from the reconstructed TXT, never original container bytes.
    blocks=[]
    for i,line in enumerate(draft.splitlines(),1):
        text,offsets=normalize(line)
        blocks.append({'raw_text':line,'normalized_text':text,'normalized_to_raw':offsets,'source':{'line':i}})
    reconstructed={'blocks':blocks,'input_format':'txt','warnings':[]}
    rescanned=analyzer(reconstructed,models_dir,mode,details=True)
    candidates=plan(reconstructed,rescanned)
    flagged=[]
    for x in candidates:
        if x['action']=='KEEP': continue
        line=blocks[x['block']]['raw_text']; a,b=x['start'],x['end']
        flagged.append({'line':x['block']+1,'action':x['action'],'reason':x['reason'],'text':line[a:b]})
    report={'engine':'PersianDeID Verification v0.4','mode':mode,'decisions_complete':True,
            'render_matches_plan':True,'removed_groups':len(removed),'removed_literal_remaining':len(remaining),
            'rescan_candidates':dict(Counter(x['action'] for x in candidates)),
            'rescan_review_or_remove':len(flagged),'source_parser_warning_count':len(document.get('warnings',[])),
            'publication_cleared':False,'notes':['TXT reconstruction only; source layout and hidden content not exported.',
              'Repeated literals can be benign; variants and undetected identities may be missed.',
              'Rescan uses same detectors, not an independent privacy guarantee.']}
    return report,flagged,remaining
