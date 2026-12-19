"""Start the desktop window without keeping a console open on Windows."""
import os
import subprocess
import sys
from pathlib import Path


def run():
    if sys.version_info < (3, 10):
        raise SystemExit("PersianDeID requires Python 3.10 or newer")
    directory = Path(__file__).resolve().parents[2]
    if os.name == 'nt' and len(sys.argv)==1:
        subprocess.Popen([sys.executable,'-B','-E','-m','persiandeid','--window'],
                         cwd=str(directory),creationflags=subprocess.CREATE_NO_WINDOW,
                         stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        return
    try:
        from persiandeid.studio.studio_host import Workspace, serve
        serve(Workspace())
    except Exception:
        if os.name!='nt':
            raise
        import ctypes
        if (directory/'runtime/pythonw.exe').is_file():
            message='برنامه باز نشد. دسترسی به Edge یا Chrome و کامل بودن پوشهٔ برنامه را بررسی کنید. در صورت نیاز برنامه را دوباره نصب کنید.'
        else:
            message='برنامه باز نشد. بررسی کنید که فایل فشرده کاملاً استخراج شده، پایتون ۳٫۱۰ یا بالاتر و مرورگر Edge یا Chrome در دسترس باشند.'
        ctypes.windll.user32.MessageBoxW(None, message, 'PersianDeID Studio', 16)
        raise SystemExit(1) from None


if __name__=='__main__':
    run()
