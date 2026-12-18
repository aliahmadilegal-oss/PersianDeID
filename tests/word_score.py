"""Measure both sides of text redaction with independent marked strings.
Run tests/word_score.py, or pass --labels your_local_labels.txt and optionally --app PATH.
Only aggregate counts leave this process. No document text, identifiers or filenames in output.
"""
from pathlib import Path
import argparse, sys, re, json, logging
from collections import Counter

HERE = Path(__file__).resolve().parent
FIELDS = {'PERSON':'person','LOCATION':'address','ORGANIZATION':'org'}
# A joined compound is a single word. Whitespace, punctuation and literal mask markers do not score.
WORD = re.compile(r'\w+(?:[\u200c\u200d\u064b-\u065f-]+\w+)*[\u064b-\u065f]*')

def read_marked(path):
    if path.suffix.lower()=='.json':
        for item in json.loads(path.read_text(encoding='utf-8-sig')):
            yield item if isinstance(item,str) else item['marked']
    else:
        for line in path.read_text(encoding='utf-8-sig').splitlines():
            if line.strip() and not line.startswith('#'):
                yield line.replace('\\n','\n')

def totals(c):
    def pct(a,b):
        return round(a*100/b,2) if b else None
    t, bad, missed = c['whole_target_words_removed'], c['other_words_touched'], c['target_words_not_fully_removed']
    return {**{k:c[k] for k in ('samples','negative_samples','target_words','other_words','whole_target_words_removed',
           'target_words_not_fully_removed','of_which_partial','other_words_touched','review_spans',
           'perfect_word_samples','word_readbacks')},
           'word_precision_pct':pct(t,t+bad+c['of_which_partial']), 'word_recall_pct':pct(t,t+missed)}

def score(items):
    from persiandeid.studio.studio_review import StudioReview
    from persiandeid.core.ner_lab import parse_example
    results = {'automatic_only':Counter(), 'accept_all_text_reviews':Counter()}
    for marked in items:
        text, spans = parse_example(marked)
        if not text.strip() or any(not v or not text[a:b].strip() for a,b,v in spans):
            raise ValueError('bad labels')
        d=StudioReview(text.encode('utf8'),'.txt','no-ai')
        state=d.configure({'fields':list(FIELDS.values())}, True)
        if text != d.text:raise ValueError('mismatched text after parsing')
        wanted=bytearray(len(text))
        for a,b,k in spans:wanted[a:b]=b'\1'*(b-a)
        tokens=[m.span() for m in WORD.finditer(text)]
        for mode, c in results.items():
            c.update(samples=1,negative_samples=int(not spans))
            choices={}
            for hit in d.items:
                if hit['kind'] not in FIELDS.values():choices[hit['id']]='KEEP'
                elif hit['action']=='REVIEW':
                    choices[hit['id']]='KEEP' if mode=='automatic_only' else 'REMOVE'
                    c['review_spans']+=1
            taken=bytearray(len(text))
            if any(choices.get(i['id'],i['action'])=='REMOVE' for i in d.items):
                result=d.finish({**state,'choices':choices})
                if not result['report']['word_readback']:raise ValueError('write failure')
                c['word_readbacks']+=1
                for hit in d.active:taken[hit.a:hit.b]=b'\1'*(hit.b-hit.a)
            good=True
            for a,b in tokens:
                mask=sum(wanted[a:b])
                if mask not in (0,b-a):raise ValueError('annotation cuts a word')
                n=sum(taken[a:b])
                if mask:
                    c['target_words']+=1
                    if n==b-a:c['whole_target_words_removed']+=1
                    else:
                        good=False
                        c['target_words_not_fully_removed']+=1
                        if n:c['of_which_partial']+=1
                else:
                    c['other_words']+=1
                    if n:
                        good=False
                        c['other_words_touched']+=1
            c['perfect_word_samples']+=int(good)
    if not results['automatic_only']['samples']:raise ValueError('no examples')
    return {k:totals(v) for k,v in results.items()}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--app',type=Path, default=HERE.parent)
    parser.add_argument('--labels',type=Path)
    opt=parser.parse_args()
    sys.path.insert(0,str(opt.app.resolve()))
    logging.disable(logging.CRITICAL)
    if opt.labels:
        results={'local_labels':score(read_marked(opt.labels))}
    else:
        results={'prior_synthetic':score(s for p in sorted((HERE/'synthetic').glob('*.json')) for s in read_marked(p)),
                  'new_development':score(read_marked(HERE/'word_cases.txt')),
                  'added_regressions':score(read_marked(HERE/'word_validation.txt')),
                  'final_synthetic':score(read_marked(HERE/'word_final.txt'))}
    print(json.dumps(results,indent=2,ensure_ascii=True))

if __name__=='__main__':
    try:main()
    except Exception as exc:
        print('Scoring failed. Check file format, UTF-8, full-word labels and app version. Error category:',type(exc).__name__)
        sys.exit(1)
