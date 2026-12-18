"""Local PersianDeID document analysis. No network or browser required."""
import importlib.util
import logging
from pathlib import Path
import secrets
import sys
ROOT = Path(__file__).resolve().parent
from persiandeid.core.intake import InputError, ingest, ingest_bytes
from persiandeid.core.unified import analyze_document
from persiandeid.core.review import plan, render
from persiandeid.core.verify import verify

MAX_FILE = 20 * 1024 * 1024
MODES = ('no-ai', 'peyma', 'union')
CHOICES = ('REMOVE', 'KEEP')
EXT = ('.docx', '.txt', '.pdf')
logging.getLogger('pypdf').setLevel(logging.CRITICAL + 1)


def models_path():
    from persiandeid.core.runtime_info import model_root
    return model_root(ROOT)


class Studio:
    def __init__(self, models_dir, analyzer=analyze_document):
        self.models_dir = models_dir
        self.analyzer = analyzer
        self.session = None

    def available(self):
        from persiandeid.core.runtime_info import registry
        return registry(self.models_dir)['modes']

    def analyze(self, src, mode):
        self.session = None
        return self.start(ingest(src), mode)

    def start(self, doc, mode):
        if not any(x['raw_text'].strip() for x in doc['blocks']):
            raise InputError('no_text')
        report = self.analyzer(doc, self.models_dir, mode, details=True)
        items = plan(doc, report)
        if len(items)>15000:
            raise InputError('large')
        sid = secrets.token_hex(16)
        self.session = (sid, doc, items, mode)
        return dict(session=sid, items=items, mode=mode, warnings=doc['warnings'],
                    lines=[b['raw_text'] for b in doc['blocks']])

    def finish(self, sid, choices, additions=None):
        if not self.session or sid!=self.session[0]:
            raise ValueError('Stale session')
        _, doc, items, mode = self.session
        if not isinstance(choices, dict) or not set(choices).issubset({x['id'] for x in items}):
            raise ValueError('Invalid choices')
        if any(v not in CHOICES for v in choices.values()):
            raise ValueError('Invalid action')
        # Explicit user overrides are verified by the same review machinery.
        resolved = [dict(x, action='REVIEW') if x['id'] in choices else x for x in items]
        additions = [] if additions is None else additions
        if not isinstance(additions,list) or len(additions)>5000:
            raise ValueError('Invalid manual spans')
        for i, span in enumerate(additions):
            k,a,b = span
            if not all(type(n) is int for n in (k,a,b)) or not 0<=k<len(doc['blocks']):
                raise ValueError('Bad block')
            if not 0<=a<b<=len(doc['blocks'][k]['raw_text']):
                raise ValueError('Bad range')
            resolved.append(dict(id=f'M{i}',block=k,start=a,end=b,action='REMOVE',reason='manual'))
        resolved.sort(key=lambda x:(x['block'],x['start']))
        for x,y in zip(resolved,resolved[1:]):
            if x['block']==y['block'] and x['end']>y['start']:
                raise ValueError('Overlapping spans')
        draft = render(doc, resolved, choices)
        report, flags, remaining = verify(doc, resolved, choices, draft, self.models_dir, mode, self.analyzer)
        report['manual_spans'] = len(additions)
        return dict(draft=draft, report=report, flags=flags, repeated_ids=remaining)


