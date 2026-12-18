"""Shared desktop UI strings, background work and animation geometry."""
import math, threading, queue
from bisect import bisect_left
from persiandeid.core.fields import LABELS, InputError, error_message
from persiandeid.studio.export import save_new

MINT='#74e6cb'; BG='#08090b'; BOX='#111317'; INK='#f3f4f5'; DIM='#a6adb8'
LINE='#262a2f'; RED='#ff6056'; SHADE='#090b0e'
NUMBER_WARNING='همهٔ اعداد شامل تاریخ، مبلغ و شمارهٔ ماده هم می‌شود.'
MODE_NAMES={'no-ai':'قواعد محلی','peyma':'Peyma','union':'Peyma + Combined'}
SAMPLE='دادخواست آزمایشی'
PRESET_LABELS={'phone':'فقط شماره تماس','id':'شماره‌ها و کدها','all':'همهٔ فیلدها','none':'هیچ‌کدام'}
MASK='نمای محافظت‌شده'
FA=str.maketrans('0123456789','۰۱۲۳۴۵۶۷۸۹')
def fa(x): return str(x).translate(FA)
def title(doc):
    if not doc: return 'بدون سند'
    if doc.demo:return SAMPLE
    return 'سند خصوصی  •  '+doc.ext[1:].upper() if doc.path else 'متن واردشده'
def summary(doc):
    n=len(doc.decisions())
    return fa(n)+' مورد برای حذف'+('  •  '+fa(len(doc.added))+' انتخاب دستی' if doc.added else '')+('  •  '+fa(len(doc.overrides))+' استثنا' if doc.overrides else '')
def note(doc,kind):
    if not doc: return 'برای شروع سند را انتخاب کنید یا متن را وارد کنید.'
    if 'numbers' in doc.selected: return NUMBER_WARNING
    if kind=='private': return 'مقادیر شناسایی‌شده پوشیده‌اند. برای دیدن نتیجه، «خروجی» را بزنید.'
    if not doc.decisions(): return 'موردی برای حذف انتخاب نشده است.'
    if kind=='original': return 'برای حفظ، مورد رنگی را انتخاب کنید. برای حذف دستی، عبارت دیگری را انتخاب کنید.'
    return 'فقط موارد انتخاب‌شده حذف می‌شوند. پیش از انتشار، خروجی را بازبینی کنید.'
def caution(report):
    lines=[]
    if report['remaining_selected']:
        values='، '.join(LABELS[k]+' ('+fa(v)+')' for k,v in report['remaining_selected'].items())
        lines.append('هنوز مواردی در فیلدهای انتخابی پیدا شده است.\n'+values)
    if report['repeated_values']:
        lines.append(f"{fa(report['repeated_values'])} مقدار حذف‌شده در جای دیگری از متن هم دیده می‌شود. ممکن است تکرار عمدی یا بخشی از عدد دیگری باشد.")
    if lines:return '\n'.join(lines+['نسخهٔ فعلی ذخیره شود؟'])
    return ''
def warning_text(doc):
    if not doc.warnings: return ''
    if doc.ext=='.pdf':
        return 'ترتیب حروف و اعداد PDF را با اصل تطبیق دهید. صفحه‌های تصویری خوانده نمی‌شوند.'
    return 'این فایل اجزای غیرمتنی دارد. فقط متن استخراج‌شده در خروجی قرار می‌گیرد.'

class Jobs:
    def __init__(self):
        self.events=queue.Queue(); self.busy=False
    def run(self,fn,done):
        if self.busy: return False
        self.busy=True
        def worker():
            try: result,err=fn(),None
            except Exception as exc: result,err=None,error_message(exc)
            self.events.put((done,result,err))
        threading.Thread(target=worker,daemon=True).start()
        return True
    def poll(self,complete,error):
        try: done,result,err=self.events.get_nowait()
        except queue.Empty: return
        self.busy=False
        complete()
        if err: error(err)
        else: done(result)

class OffsetMap:
    """Translate between Python offsets and native UTF-16 positions in Qt/Tk 8.6."""
    def __init__(self,s):
        self.planes=[i for i,ch in enumerate(s) if ord(ch)>65535]
        self.units=[x+i for i,x in enumerate(self.planes)]
    def native(self,i): return i+bisect_left(self.planes,i)
    def python(self,i): return i-bisect_left(self.units,i)

def legs(t,scale=1):
    # Opposite pairs alternate stance and swing. Knees fold during recovery.
    for side in [-1,1]:
        for i,(x,y) in enumerate(((17,-32),(34,-13),(34,15),(20,32))):
            phase=(t*1.8+((i+(side>0))%2)*.5+i*.035)%1
            step=math.cos(phase*math.tau)
            lift=max(0,math.sin(phase*math.tau))
            pts=[(side*2,(-3+i*2)),(side*(x*.52+lift*2),y*.56-4),
                 (side*(x*.84+2),y*.83+step*2),(side*(x-lift*3),y+step*4)]
            yield [(a*scale,b*scale) for a,b in pts]
