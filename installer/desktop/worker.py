"""Private AI installer worker. Only technical event codes are logged."""
import os,sys,time,threading,queue
from pathlib import Path
HERE=Path(__file__).resolve().parent
LOG=Path(os.environ.get('TEMP',str(HERE)))/'PersianDeID-Setup-5.1.2.log'
events=queue.SimpleQueue()
stop=threading.Event()
def log(message):
    try:
        with LOG.open('a',encoding='utf-8') as out:out.write(time.strftime('%H:%M:%S ')+message+'\n')
    except OSError:pass
def failure(e):
    trace=e.__traceback__
    chain=[]
    while trace:
        chain.append(Path(trace.tb_frame.f_code.co_filename).name+':'+str(trace.tb_lineno))
        trace=trace.tb_next
    reason=getattr(e,'reason',None)
    log(f'{type(e).__name__} errno={getattr(e,"errno",None)} win={getattr(e,"winerror",None)} http={getattr(e,"code",None)} reason={type(reason).__name__} at '+','.join(chain[-5:]))
def event(*data):
    if data[0]=='stage':log(data[1])
    if data[0]=='bytes' and (data[3] in (0,data[4]) or data[1].startswith(('Resuming','Retry','Verifying','Importing'))):log(data[1]+' '+data[2]+' '+str(data[3]))
    events.put(data)
def active():
    if stop.is_set():raise InterruptedError
def work(args):
    try:
        import install
        install.active=active
        install.event=event
        return install.install(Path(args[0]),args[1:])
    except Exception as e:
        failure(e)
        if isinstance(e,InterruptedError) or stop.is_set():return 2
        if isinstance(e,(ImportError,SyntaxError)):return 11
        if isinstance(e,FileExistsError):return 12
        if isinstance(e,PermissionError):return 13
        if isinstance(e,FileNotFoundError):return 6
        if isinstance(e,(ConnectionError,TimeoutError)):return 3
        if isinstance(e,ValueError):return 4
        if isinstance(e,RuntimeError) or type(e).__name__=='TimeoutExpired':return 5
        if isinstance(e,OSError) and e.errno==28:return 14
        if type(e).__module__ in ('urllib.error','http.client','ssl','socket'):return 3
        if isinstance(e,OSError):return 7
        return 8
def display(d):
    if d[0]=='bytes':
        _,action,name,n,total=d
        return (action+'  ·  '+name,f'{n/1e6:,.1f} MB / {total/1e6:,.1f} MB     {n*100//total}%',n*1000//total,0)
    return (d[1],d[2],1000,1 if d[1]=='Checking Studio' else 0)
def main(args):
    if len(args)!=3:return 15
    log('worker started, source='+('network' if args[1]=='DOWNLOAD' else 'local'))
    if os.name!='nt':return work(args)
    import ctypes as ct
    api=ct.WinDLL(str(HERE/'progress.dll'))
    api.PollProgress.argtypes=[ct.c_wchar_p,ct.c_wchar_p,ct.c_int,ct.c_int]
    api.EndProgress.restype=None
    if not api.BeginProgress():return 16
    status=[8]
    def run():status[0]=work(args)
    thread=threading.Thread(target=run)
    try:
        thread.start()
        while thread.is_alive() or not events.empty():
            item=None
            while not events.empty():item=events.get()
            if api.PollProgress(*(display(item) if item else (None,None,0,0))):stop.set()
            thread.join(.07)
        return status[0]
    finally:
        stop.set()
        if thread.is_alive():thread.join()
        api.EndProgress()
if __name__=='__main__':
    try:rc=main(sys.argv[1:])
    except Exception as e:
        failure(e)
        rc=10
    log('exit='+str(rc))
    sys.exit(rc)
