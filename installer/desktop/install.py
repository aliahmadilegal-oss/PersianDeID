"""One private setup process. No document paths or network URLs in progress events."""
import hashlib,json,os,shutil,subprocess,sys,tempfile,time,zipfile
from pathlib import Path
from urllib.request import urlopen
from urllib.error import URLError
from http.client import HTTPException
HERE=Path(__file__).resolve().parent
spec=json.loads((HERE/'spec.json').read_text())
TOTAL=sum(sum(m['sizes'].values()) for m in spec.values())
def event(*data):
    print('|'.join(map(str,data)),flush=True)
def active():
    if (HERE/'cancel.flag').exists():raise InterruptedError('Cancelled')
def verify(p,h):
    with p.open('rb') as f:
        actual=(hashlib.file_digest(f,'sha256').hexdigest() if len(h)==64 else
                hashlib.sha1(b'blob '+str(p.stat().st_size).encode()+b'\0'+f.read()).hexdigest())
    if h!=actual:raise ValueError('File verification failed: '+p.name)
import re,ssl,socket
from urllib.request import Request
from urllib.error import HTTPError

def home():
    return Path(os.environ['LOCALAPPDATA'])/'PersianDeID'
def cache(key):
    return home()/'Downloads'/spec[key]['revision']
def length(file):
    return file.stat().st_size if file.is_file() else 0
def notify(title,label,done):
    event('bytes',title,label,done,TOTAL)
def retry_pause(i):
    for tick in range(10*(2**i)):
        active()
        time.sleep(.1)
def request_chunk(url,p,expected,label,base):
    offset=length(p)
    headers={'Accept-Encoding':'identity'}
    if offset:headers['Range']=f'bytes={offset}-'
    with urlopen(Request(url,headers=headers),timeout=90) as r:
        if r.headers.get('Content-Encoding','identity').lower()!='identity':
            raise URLError('Encoding mismatch')
        end=expected
        if r.status==206:
            match=re.fullmatch(r'bytes (\d+)-(\d+)/(\d+)',r.headers.get('Content-Range',''))
            if not match:raise URLError('Invalid range')
            start,last,total=map(int,match.groups())
            if start!=offset or total!=expected or not start<=last<expected:
                raise URLError('Range mismatch')
            end=last+1
        elif offset or r.status!=200:
            raise URLError('Server did not honor range')
        if r.headers.get('Content-Length') is not None and int(r.headers['Content-Length'])!=end-offset:
            raise URLError('Incorrect length')
        pos=offset
        last_time=0
        with p.open('ab') as out:
            if out.tell()!=offset:raise OSError('changed cache')
            while pos<end:
                active()
                block=r.read(min(256*1024,end-pos))
                if not block:raise URLError('Interrupted response')
                out.write(block)
                pos+=len(block)
                if time.monotonic()-last_time>=.12 or pos==end:
                    notify('Downloading',label,base+pos)
                    last_time=time.monotonic()
def get_file(key,n,h,dest,label,base):
    m=spec[key]
    expected=m['sizes'][n]
    url='https://huggingface.co/'+m['repo']+'/resolve/'+m['revision']+'/'+n
    p=cache(key)/(n+'.part')
    p.parent.mkdir(exist_ok=True,parents=True)
    seed=home()/'Import'/key/n
    if not seed.is_file():seed=seed.with_name(n+'.part')
    if not p.exists() and 0<length(seed)<=expected:
        notify('Importing',label,base)
        with seed.open('rb') as src,p.open('xb') as out:
            while block:=src.read(1024*1024):
                active()
                out.write(block)
    if length(p)>expected:raise ValueError('Invalid cache size')
    notify('Resuming' if length(p) else 'Downloading',label,base+length(p))
    failures=0
    while length(p)<expected:
        active()
        try:
            request_chunk(url,p,expected,label,base)
        except InterruptedError:raise
        except (URLError,TimeoutError,ConnectionError,HTTPException,ssl.SSLError,socket.gaierror) as exc:
            failures+=1
            if failures>4:raise URLError('Retry limit reached') from exc
            notify('Retry '+str(failures)+'/4',label,base+length(p))
            retry_pause(failures)
    notify('Verifying',label,base+expected)
    try:verify(p,h)
    except ValueError:
        # Preserve invalid bytes outside the active cache slot, never execute them.
        p.rename(p.with_name(n+'.invalid-'+str(time.time_ns())))
        raise
    shutil.copyfile(p,dest)
    verify(dest,h)
def clear_cache():
    for key,m in spec.items():
        for n in m['files']:
            try:(cache(key)/(n+'.part')).unlink(missing_ok=True)
            except OSError:pass
        try:cache(key).rmdir()
        except OSError:pass
def transfer(dst,sources):
    done=0
    for key,src in zip(('peyma','combined'),sources,strict=True):
        m=spec[key]
        target=dst/key
        target.mkdir(parents=True)
        name='Peyma (1/2)' if key=='peyma' else 'Combined (2/2)'
        for n,h in m['files'].items():
            active()
            p=target/n
            expected=m['sizes'][n]
            if src=='DOWNLOAD':
                get_file(key,n,h,p,name,done)
            else:
                if not (Path(src)/n).is_file():raise FileNotFoundError(n)
                if length(Path(src)/n)!=expected:raise ValueError('Unexpected local size')
                with (Path(src)/n).open('rb') as inp,p.open('xb') as out:
                    size=0
                    notify('Copying',name,done)
                    while block:=inp.read(1024*1024):
                        active()
                        out.write(block)
                        size+=len(block)
                        if size%(8*1024*1024)==0 or size==expected:notify('Copying',name,done+size)
                verify(p,h)
            done+=expected
        (target/'persiandeid_model_revision.json').write_text(json.dumps(dict(repo=m['repo'],revision=m['revision'])))
    active()
def install(root,sources):
    if root.exists():raise FileExistsError(root)
    root.parent.mkdir(parents=True,exist_ok=True)
    required=2400000000
    if 'DOWNLOAD' in sources:
        required+=sum(max(0,s-length(cache(k)/(n+'.part'))) for k,m in spec.items() for n,s in m['sizes'].items())
    if shutil.disk_usage(root.parent).free<required:raise OSError(28,'Insufficient disk space')
    with tempfile.TemporaryDirectory(prefix='pd-ai-',dir=root.parent) as temp:
        stage=Path(temp)/'app'
        transfer(stage/'models',sources)
        event('stage','Installing Studio','Verifying and extracting the application files…')
        verify(HERE/'payload.zip',(HERE/'digest').read_text().strip())
        with zipfile.ZipFile(HERE/'payload.zip') as z:
            for entry in z.infolist():
                active()
                z.extract(entry,stage)
        shutil.copyfile(HERE/'spec.json',stage/'MODEL-SOURCES.json')
        shutil.copyfile(HERE/'check.py',stage/'check.py')
        (stage/'AI-NOTICE.txt').write_text('PersianDeID RC5 Desktop. Unmodified HooshvareLab models licensed under Apache-2.0 (LICENSE). See MODEL-SOURCES.json. Dependency notices in vendor, runtime and desktop.',encoding='utf8')
        active()
        event('stage','Checking Studio','Testing both models offline. First run may take a few minutes.')
        if os.name=='nt':
            result=subprocess.run([stage/'runtime'/'python.exe','-I','-B','-X','utf8','-m','check'],cwd=stage,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=600)
            if result.returncode:
                error=stage/'AI-error.log'
                if error.exists():
                    import re
                    lines=error.read_text(encoding='utf-8',errors='replace').splitlines()
                    kind=lines[-1].partition(':')[0] if lines else ''
                    if re.fullmatch(r'[A-Za-z.]{1,60}',kind):
                        event('stage','Self-test error '+kind,'Checking model compatibility')
                raise RuntimeError('Model test failed')
        active()
        stage.rename(root)
    if all(s=="DOWNLOAD" for s in sources):clear_cache()
    return 0
if __name__=='__main__':
    try:status=install(Path(sys.argv[1]),sys.argv[2:])
    except InterruptedError:status=2
    except (URLError,HTTPException,TimeoutError,ConnectionError):status=3
    except ValueError:status=4
    except (RuntimeError,subprocess.TimeoutExpired):status=5
    except FileNotFoundError:status=6
    except OSError:status=7
    except Exception:status=8
    sys.exit(status)
