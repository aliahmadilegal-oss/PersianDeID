import os,sys,time,json,traceback,hashlib
from pathlib import Path
root=Path(__file__).resolve().parent
def test():
    os.environ.pop('PERSIANDEID_MODELS',None)
    os.environ.update(HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',HF_HUB_DISABLE_TELEMETRY='1',OMP_NUM_THREADS='4',MKL_NUM_THREADS='4')
    from persiandeid.studio.session import models_path
    from persiandeid.core.runtime_info import registry
    from persiandeid.core.unified import analyze_document
    from persiandeid.core.intake import ingest_bytes
    path=models_path()
    if path.resolve()!=(root/'models').resolve():raise ValueError('model root')
    out=registry(path)
    if 'union' not in out['modes']:raise RuntimeError('Both models required')
    doc=ingest_bytes('خواهان رضا نمونه ساکن تهران است.'.encode(),'.txt')
    for mode in ('no-ai','peyma','union','union'):
        start=time.perf_counter()
        r=analyze_document(doc,path,mode)
        out.setdefault('runs',[]).append([mode,round(time.perf_counter()-start,3),r['model_stats'],r['counts']])
        if any(not s['windows'] for s in r['model_stats'].values()):raise RuntimeError('No inference')
    return out
try:
    result=test()
    (root/'AI-test.json').write_text(json.dumps(result,indent=2),encoding='utf8')
except Exception:
    (root/'AI-error.log').write_text(traceback.format_exc(),encoding='utf8')
    raise
