"""Optional local quality lab. Human labels are collected without displaying machine predictions."""
import json, queue, threading, os,sys,tempfile,hashlib
from pathlib import Path
from persiandeid.bench.evaluation import evaluate,find_files,annotation_input,save,validate_gold,version
from persiandeid.core.fields import FIELDS,available
from persiandeid.core.runtime_info import ModelError
from persiandeid.core.common import fa

def write_labels(path,records):
    # Only this lab's private annotation file may be updated.
    if path.exists():
        old=json.loads(path.read_text(encoding='utf8'))
        if old.get('format') not in ('persiandeid-independent-1','ghost-independent-1'):raise ValueError('unrelated')
    with tempfile.NamedTemporaryFile(dir=path.parent,mode='w',encoding='utf8',delete=False) as f:
        json.dump({'format':'persiandeid-independent-1','documents':records},f,ensure_ascii=False,indent=2)
        tmp=f.name
    os.replace(tmp,path)

def run():
    import tkinter as tk
    from tkinter import ttk,filedialog,messagebox
    root=tk.Tk();root.title('PersianDeID  ·  ارزیابی محلی');root.geometry('760x530');root.minsize(670,475)
    bg='#101318';fg='#eef3f7';mint='#75e6cb'
    root.configure(bg=bg);root.option_add('*Font','{Tahoma} 11')
    def txt(parent,text,color=fg):return tk.Label(parent,text=text,bg=bg,fg=color,justify='right',anchor='e',wraplength=690,pady=6)
    def btn(parent,text,command,active=False):
        return tk.Button(parent,text=text,command=command,relief='flat',bg=mint if active else '#29343f',
                         fg=bg if active else fg,padx=16,pady=8,cursor='hand2')
    main=tk.Frame(root,bg=bg);main.pack(fill='both',expand=True,padx=26,pady=15)
    txt(main,'ارزیابی محلی سندهای Word',mint).pack(fill='x')
    txt(main,'پوشه‌های مجاز در فهرست محلی را انتخاب کنید. پیش‌فرض فقط برای نمونه‌های ساختگی است.').pack(fill='x')
    folder=tk.StringVar(value='')
    def browse():
        name=filedialog.askdirectory(parent=root,title='پوشهٔ نمونه‌ها')
        if name:folder.set(name)
    location=tk.Frame(main,bg=bg);location.pack(fill='x')
    btn(location,'انتخاب پوشه',browse).pack(side='right')
    tk.Entry(location,textvariable=folder,justify='right',bg='#20252c',fg=fg,relief='flat').pack(side='left',fill='x',expand=True,ipady=8,padx=6)
    txt(main,'گروه اسناد').pack(fill='x')
    names=['توسعه','نمایندگان ساختاری','آزمون محفوظ  ·  فقط پس از تکمیل برچسب‌های ۹۰ سند']
    split=ttk.Combobox(main,values=names,state='readonly',justify='right');split.current(0);split.pack(fill='x')
    txt(main,'موتور ارزیابی').pack(fill='x')
    modes=available()
    mode=ttk.Combobox(main,values=modes,state='readonly');mode.current(0);mode.pack(fill='x')
    txt(main,'بدون برچسب مستقل فقط آمار عملیاتی ثبت می‌شود. ارزیابی با فرض حذف همهٔ موارد مشکوک اجرا می‌شود.').pack(fill='x')
    bar=ttk.Progressbar(main);bar.pack(fill='x',pady=10)
    status=txt(main,'آماده',mint);status.pack(fill='x')
    panel=tk.Frame(main,bg=bg);panel.pack(fill='x',pady=8)
    def settings():
        path=Path(folder.get());key=['development','representative','holdout'][split.current()]
        if not folder.get() or not path.is_dir():raise ValueError()
        gold=path.parent/('PersianDeID-'+('holdout' if key=='holdout' else 'development')+'-private-labels.json')
        return path,key,gold
    def annotator():
        try:
            path,key,gold=settings()
            files=list(find_files(path,key))
            if not files:raise ValueError()
            old=json.loads(gold.read_text(encoding='utf8')) if gold.exists() else {'documents':{}}
            records=old['documents']
        except Exception:
            messagebox.showerror('خطا','پوشه یا فایل برچسب قابل خواندن نیست.');return
        win=tk.Toplevel(root);win.configure(bg=bg);win.geometry('950x710');win.grab_set()
        win.title('ثبت مستقل برچسب‌ها · متن خصوصی')
        top=txt(win,'',mint);top.pack(fill='x',padx=15)
        menu=tk.Frame(win,bg=bg);menu.pack(fill='x',padx=15,pady=7)
        fields={**FIELDS,'row':'ردیف'}
        kinds=ttk.Combobox(menu,values=list(fields.values()),state='readonly',width=25,justify='right');kinds.current(2);kinds.pack(side='right')
        actions=ttk.Combobox(menu,values=['حذف','حفظ','نیاز به بررسی'],state='readonly',width=15,justify='right');actions.current(0);actions.pack(side='right',padx=8)
        text=tk.Text(win,wrap='word',fg=fg,bg='#090b0e',font=('Tahoma',14),exportselection=False,spacing2=6,spacing3=6,padx=14,pady=14)
        text.tag_configure('rtl',justify='right')
        for k,col in [('REMOVE','#702927'),('KEEP','#195941'),('REVIEW','#655219')]:text.tag_configure(k,background=col)
        low=tk.Frame(win,bg=bg);low.pack(side='bottom',fill='x',pady=14,padx=15)
        hint=txt(win,'متن را انتخاب کنید و برچسب بزنید. پیش‌بینی موتور نشان داده نمی‌شود. فقط پس از بازبینی تمام سند، تکمیل را بزنید.')
        hint.pack(side='bottom',fill='x',padx=15)
        scrollbar=ttk.Scrollbar(win,command=text.yview);scrollbar.pack(side='right',fill='y')
        text.config(yscrollcommand=scrollbar.set);text.pack(fill='both',expand=True,padx=12)
        index=next((j for j,(sid,_) in enumerate(files) if not records.get(sid,{}).get('complete')),0)
        data={};spans=[]
        def update():
            for tag in ('REMOVE','KEEP','REVIEW'):text.tag_remove(tag,'1.0','end')
            for a,b,k,pol in spans:
                text.tag_add(pol,'1.0+%dc'%a,'1.0+%dc'%b)
            top.config(text=files[index][0]+'    '+fa(index+1)+' / '+fa(len(files))+'     '+fa(len(spans))+' برچسب'+('    ✓' if data.get('complete') else ''))
        def load():
            sid,p=files[index]
            try:
                h,t=annotation_input(p);data.clear()
                data.update(records.get(sid,{'sha256':h,'spans':[],'complete':False}))
                validate_gold(dict(data,complete=True),h,t)
            except Exception:
                messagebox.showerror('خطا','خواندن سند یا تطبیق آن با برچسب‌ها ممکن نبود.',parent=win);win.destroy();return
            spans[:]=data['spans']
            text.config(state='normal');text.delete('1.0','end');text.insert('1.0',t,'rtl');text.config(state='disabled');update()
        def commit(done):
            data.update(spans=list(spans),complete=done);records[files[index][0]]=dict(data)
            try:write_labels(gold,records)
            except Exception:
                messagebox.showerror('خطا','ثبت فایل برچسب در پوشهٔ والد ممکن نیست.',parent=win);return False
            update();return True
        def add():
            try:
                s=text.get('sel.first','sel.last');a=len(text.get('1.0','sel.first'))+len(s)-len(s.lstrip())
                s=s.strip();b=a+len(s)
                if not s or '\n' in s or any(x<b and a<y for x,y,*_ in spans):raise ValueError()
            except (ValueError,tk.TclError):
                messagebox.showwarning('انتخاب','یک عبارت از یک سطر بدون هم‌پوشانی انتخاب کنید.',parent=win);return
            spans.append([a,b,list(fields)[kinds.current()],['REMOVE','KEEP','REVIEW'][actions.current()]])
            text.tag_remove('sel','1.0','end');commit(False)
        def undo():
            if spans:spans.pop();commit(False)
        def move(delta):
            nonlocal index
            index=max(0,min(len(files)-1,index+delta));load()
        def done():
            if commit(True):
                if index+1<len(files):move(1)
                else:win.destroy()
        btn(menu,'ثبت انتخاب',add,True).pack(side='right',padx=5);btn(menu,'واگرد',undo).pack(side='right')
        btn(low,'تکمیل و بعدی',done,True).pack(side='right')
        btn(low,'بعدی',lambda:move(1)).pack(side='right',padx=8);btn(low,'قبلی',lambda:move(-1)).pack(side='right')
        btn(low,'بازگشت',win.destroy).pack(side='left');load()
    def execute():
        try:path,key,gold=settings()
        except ValueError:messagebox.showerror('خطا','پوشهٔ نمونه‌ها را انتخاب کنید.');return
        if key=='holdout' and not gold.is_file():
            messagebox.showwarning('آزمون محفوظ','ابتدا برچسب‌های انسانی مستقل ۹۰ سند را تکمیل کنید.');return
        out=filedialog.asksaveasfilename(parent=root,title='گزارش آماری تازه',initialfile='PersianDeID-'+key+'-report.json',defaultextension='.json')
        if not out:return
        if not out.lower().endswith('.json') or Path(out).exists() or Path(out)==gold:
            messagebox.showwarning('فایل','نام تازه‌ای با پسوند JSON انتخاب کنید.');return
        q=queue.Queue();mode_name=mode.get()
        for x in (b1,b2):x.config(state='disabled')
        def work():
            try:
                result=evaluate(path,key,gold if gold.exists() else None,mode_name,lambda i,n:q.put((i,n)))
                save(out,result);q.put(('end',result['summary']))
            except ModelError:q.put(('error','مدل انتخابی اجرا نشد. تنظیمات مدل را بررسی کنید.'))
            except Exception:q.put(('error','پوشه، دسترسی و شمار برچسب‌ها را بررسی کنید. گروه آزمون به ۹۰ سند کامل نیاز دارد.'))
        def loop():
            try:
                while True:
                    k,v=q.get_nowait()
                    if k in ('end','error'):
                        for x in (b1,b2):x.config(state='normal')
                        status.config(text=v if k=='error' else 'گزارش ثبت شد. اسناد خوانده‌شده '+fa(v.get('documents',0))+'   خطا '+fa(v.get('errors',0))+'   با برچسب '+fa(v.get('labelled_docs',0)))
                        return
                    bar.config(value=k,maximum=v);status.config(text=fa(k)+' از '+fa(v))
            except queue.Empty:root.after(120,loop)
        threading.Thread(target=work,daemon=True).start();loop()
    b1=btn(panel,'اجرای ارزیابی',execute,True);b1.pack(side='right')
    b2=btn(panel,'برچسب‌گذاری مستقل',annotator);b2.pack(side='right',padx=10)
    root.mainloop()
if __name__=='__main__':run()

