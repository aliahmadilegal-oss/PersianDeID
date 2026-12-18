"""Offline model discovery. A revision marker identifies expected provenance, not a weight signature."""
import json,os,sys,importlib.util,importlib.metadata
from pathlib import Path
from persiandeid.core.ner_lab import MODELS
from persiandeid.core.intake import InputError

REVISIONS={'peyma':'8b7b63371aa8f1fdad62c0f82d462a22b91b37ab','combined':'3d87e20bbca18f8d8d9d545cacd198aee69371fd'}
KEYS={'no-ai':(),'peyma':('peyma',),'union':('peyma','combined')}
def model_root(app):
    configured = os.environ.get("PERSIANDEID_MODELS")
    if configured:
        return Path(configured).expanduser()
    return app.parents[1] / "models"


def revision_file(directory):
    current = directory / "persiandeid_model_revision.json"
    if current.is_file():
        return current
    # Read-only compatibility with user-supplied RC4 model directories.
    return directory / "ghost_model_revision.json"


def check_meta(root,key):
    p=root/key
    try:
        meta=json.loads(revision_file(p).read_text(encoding='utf-8-sig'))
        if meta.get('repo')!=MODELS[key][0] or meta.get('revision')!=REVISIONS[key]:return 'revision'
        if not (p/'config.json').is_file():return 'incomplete'
        if not any((p/f).is_file() for f in ('tokenizer.json','vocab.txt')):return 'incomplete'
        if not any((p/f).is_file() for f in ('model.safetensors','pytorch_model.bin','pytorch_model.bin.index.json','model.safetensors.index.json')):return 'incomplete'
        return 'present'
    except FileNotFoundError:return 'missing'
    except (ValueError,AttributeError,OSError):return 'revision'

def registry(root):
    packages={}
    for k in ('torch','transformers'):
        try:packages[k]=importlib.metadata.version(k) if importlib.util.find_spec(k) else None
        except (ValueError,ImportError,importlib.metadata.PackageNotFoundError):packages[k]=None
    models={k:check_meta(root,k) for k in REVISIONS}
    modes=['no-ai']
    if all(packages.values()) and models['peyma']=='present':
        modes.append('peyma')
        if models['combined']=='present':modes.append('union')
    return dict(python='.'.join(map(str,sys.version_info[:3])),venv=sys.prefix!=sys.base_prefix,models=models,
                packages=packages,modes=modes,expected=REVISIONS)

class ModelError(InputError):
    def __init__(self,key,stage='load',trace=None):
        self.key=key;self.stage=stage;self.trace=trace or {}
        super().__init__('model_failed')

