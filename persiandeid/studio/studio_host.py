"""PersianDeID Studio 0.11.0 RC5. Single local window, isolated in-memory document slots."""
import argparse
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = Path(__file__).resolve().parent
from persiandeid.studio.session import MAX_FILE, EXT
from persiandeid.core.fields import InputError, error_message
from persiandeid.studio.studio_review import Workspace, configuration
from persiandeid.core.runtime_info import ModelError

def browsers():
    candidates = []
    if os.name == 'nt':
        for name in ('ProgramFiles(x86)', 'ProgramFiles','LOCALAPPDATA'):
            root = os.environ.get(name)
            if root:
                candidates += [Path(root)/'Microsoft/Edge/Application/msedge.exe',
                               Path(root)/'Google/Chrome/Application/chrome.exe']
        # Allow non-default install paths registered with Windows.
        import winreg
        for hive in (winreg.HKEY_CURRENT_USER,winreg.HKEY_LOCAL_MACHINE):
            for name in ('msedge.exe','chrome.exe'):
                try:
                    key='Software\\Microsoft\\Windows\\CurrentVersion\\App Paths\\'+name
                    with winreg.OpenKey(hive,key) as handle:
                        path=Path(os.path.expandvars(winreg.QueryValueEx(handle,'')[0].strip('"')))
                    if path.is_absolute() and path.name.lower()==name:
                        candidates.append(path)
                except (OSError,ValueError,TypeError,AttributeError):
                    pass
    elif sys.platform == 'darwin':
        candidates.append(Path('/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'))
    else:
        candidates = [Path(p) for p in (shutil.which(x) for x in ('google-chrome','chromium','microsoft-edge')) if p]
    return list(dict.fromkeys(candidates))

def launch_window(url, profile):
    for app in browsers():
        if app.is_file():
            try:
                return subprocess.Popen([str(app), '--app='+url, '--user-data-dir='+profile,
                    '--no-first-run','--no-default-browser-check','--disable-sync',
                    '--disable-background-networking','--disable-extensions','--disable-translate',
                    '--disable-features=msEdgeFirstRunExperience,msEdgeSignin,Translate',
                    '--window-size=1420,930','--start-maximized'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except OSError:
                pass
    if os.name=='nt' or not webbrowser.open(url):
        raise RuntimeError('No browser')
    return None


def make_server(studio, port=0, token=None):
    token = token or secrets.token_urlsafe(32)
    page = (ROOT/'studio.html').read_text(encoding='utf-8').replace('__TOKEN__', token)
    assets = {'/'+p.name:p for p in (ROOT/'assets').iterdir() if p.suffix in ('.woff2','.ttf','.svg')}
    assets.update({'/'+name:ROOT/name for name in ('studio.css','spider.js','studio.js')})
    mime = {'.js':'text/javascript; charset=utf-8','.css':'text/css; charset=utf-8',
            '.woff2':'font/woff2','.ttf':'font/ttf','.svg':'image/svg+xml'}
    # Optional font supplied locally by the owner. No remote fonts are fetched.
    font_names=('btitr','btitrbd','btitrbold','titr','titrbd','titrbold')
    fonts={''.join(c for c in f.stem.lower() if c.isalnum()):f
           for f in (ROOT/'assets').iterdir()
           if f.suffix.lower() in ('.ttf','.otf','.woff2') and f.is_file()}
    font=next((fonts[key] for key in font_names if key in fonts),None)
    css=(ROOT/'studio.css').read_text(encoding='utf-8')
    if font:
        assets['/titr-font']=font
        mime['.otf']='font/otf'
        css=css.replace('/*optional-font*/',',url(/titr-font)')
    serial = threading.Lock()
    slots={}
    def wipe():
        for work in slots.values():work.clear()
        slots.clear()
        studio.clear()
    latest = {'progress':{}}
    def update(stage,done=0,total=1):
        latest['progress']={'stage':stage,'done':done,'total':total}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):
            pass

        def setup(self):
            super().setup()
            self.connection.settimeout(35)

        def send(self, status, body, ctype='application/json; charset=utf-8'):
            data = body if isinstance(body, bytes) else (body if isinstance(body,str) else
                      json.dumps(body,ensure_ascii=False,separators=(',',':'))).encode('utf-8')
            self.send_response(status)
            headers = {'Content-Type':ctype,'Content-Length':str(len(data)), 'Cache-Control':'no-store',
                'Referrer-Policy':'no-referrer', 'X-Content-Type-Options':'nosniff',
                'Cross-Origin-Resource-Policy':'same-origin', 'X-Frame-Options':'DENY',
                'Content-Security-Policy':"default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; font-src 'self'; img-src 'self' data:; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'; object-src 'none'"}
            for k,v in headers.items():
                self.send_header(k,v)
            self.end_headers()
            try:
                self.wfile.write(data)
            except OSError:
                pass

        def valid_host(self):
            return self.headers.get('Host')==f'127.0.0.1:{self.server.server_port}'

        def do_GET(self):
            if not self.valid_host():
                return self.send(403,{})
            if self.path=='/'+token:
                self.server.touch()
                return self.send(200,page,'text/html; charset=utf-8')
            if self.path=='/studio.css':
                return self.send(200,css,mime['.css'])
            if self.path in assets:
                p=assets[self.path]
                return self.send(200,p.read_bytes(),mime[p.suffix.lower()])
            self.send(404,{})

        def do_POST(self):
            if (not self.valid_host() or self.headers.get('X-PersianDeID-Token')!=token or
                self.headers.get('Origin') not in (None,f'http://127.0.0.1:{self.server.server_port}')):
                return self.send(403,{'error':'Forbidden'})
            self.server.touch()
            if self.path=='/ping':
                return self.send(200,{})
            if self.path=='/leaving':
                self.server.close_at = time.monotonic()+3
                return self.send(200,{})
            if self.path=='/progress':
                return self.send(200,latest['progress'])
            if self.path=='/config':
                return self.send(200,configuration())
            try:
                size=int(self.headers.get('Content-Length','0'))
                if size<0 or size>MAX_FILE:
                    raise InputError('large')
                data=self.rfile.read(size)
                if len(data)!=size:
                    raise InputError('invalid')
                with serial:
                    slot=self.headers.get('X-PersianDeID-File','')
                    if slot and (not slot.isascii() or not slot.isdigit() or len(slot)>12):
                        raise InputError('stale')
                    work=slots.get(slot) if slot else studio
                    if self.path=='/clear-all':
                        wipe();latest['progress']={}
                        result={}
                    elif self.path=='/clear':
                        if work:work.clear()
                        slots.pop(slot,None)
                        latest['progress']={}
                        result={}
                    elif self.path=='/analyze':
                        ext=self.headers.get('X-PersianDeID-Ext','')
                        mode=self.headers.get('X-PersianDeID-Mode','no-ai')
                        options=json.loads(self.headers.get('X-PersianDeID-Options','{}'))
                        if ext not in EXT or not isinstance(options,dict):raise InputError('unsupported input')
                        latest['progress']={}
                        if slot and work is None:
                            if len(slots)>=20:raise InputError('capacity')
                            work=Workspace()
                        if slot:slots.pop(slot,None)
                        result=work.start(data,ext,mode,options,notify=update)
                        if slot:slots[slot]=work
                        update('ready',1,1)
                    elif self.path in ('/finish','/configure','/discard','/word'):
                        if not work:raise InputError('stale')
                        result=work.update(self.path[1:],json.loads(data))
                    elif self.path=='/pdf':
                        if not work:raise InputError('stale')
                        from persiandeid.studio.print_word import render_pdf
                        result=render_pdf(work.update('word',json.loads(data)),browsers())
                    else:return self.send(404,{})
                if self.path=='/pdf':return self.send(200,result,'application/pdf')
                if self.path=='/word':
                    return self.send(200,result,'application/vnd.openxmlformats-officedocument.wordprocessingml.document')
                self.send(200,result)
            except ModelError as exc:
                update('failed')
                part='بارگذاری' if exc.stage=='load' else 'اجرای'
                error=part+' مدل '+exc.key+' شکست خورد. عملیات متوقف شد. مدل محلی و وابستگی‌ها را بررسی کنید یا خودتان «قواعد محلی» را انتخاب کنید.'
                self.send(400,{'error':error,'diagnostics':exc.trace})
            except Exception as e:
                update('failed')
                extra={'capacity':'حداکثر ۲۰ سند در هر نشست مجاز است.','pdf_output':'تولید مستقیم PDF انجام نشد. از چاپ محلی استفاده کنید.','conflict':'این تغییر با یک حذف دستی تداخل دارد. ابتدا حذف دستی را لغو کنید.',
                    'stale':'نشست سند تغییر کرده است. سند را دوباره باز کنید.',
                    'pending':'موارد مشکوک را پیش از ذخیره بررسی کنید.',
                    'mode':'مدل انتخابی در دسترس نیست. اجرای بدون مدل نیاز به انتخاب «قواعد محلی» دارد.',
                    'writer':'خروجی Word با پیش‌نویس سازگار نبود. ذخیره متوقف شد.'}
                self.send(400,{'error':extra.get(str(e),error_message(e))})

    class Server(ThreadingHTTPServer):
        request_queue_size=20
        def touch(self):
            self.close_at = time.monotonic()+300
        def handle_error(self,*args):
            pass
    server=Server(('127.0.0.1',port),Handler)
    server.clear_slots=wipe
    server.touch()
    server.url=f'http://127.0.0.1:{server.server_port}/{token}'
    return server


def serve(studio,port=0,launch=True):
    server=make_server(studio,port)
    profile=proc=None
    try:
        if launch:
            profile=tempfile.mkdtemp(prefix='persiandeid-window-')
            proc=launch_window(server.url,profile)
        else:
            print(server.url,flush=True)
        server.timeout=.5
        while not launch or time.monotonic()<server.close_at:
            server.handle_request()
    except KeyboardInterrupt:
        pass
    finally:
        server.clear_slots()
        server.server_close()
        if profile:
            if proc:
                try:
                    proc.wait(4)
                except subprocess.TimeoutExpired:
                    pass
            shutil.rmtree(profile,ignore_errors=True)


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--no-browser',action='store_true')
    args=p.parse_args()
    serve(Workspace(),launch=not args.no_browser)


if __name__=='__main__':
    main()
