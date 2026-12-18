from pathlib import Path
from html.parser import HTMLParser
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from persiandeid.studio.studio_review import Workspace,configuration,ROOT

class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.nodes=[['document','','',None,None,'','',[]]]
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        node=[tag,a.get('id',''),a.get('class',''),None,a.get('data-tab'),a.get('value',''),'',[]]
        self.nodes[-1][-1].append(node)
        if tag not in ('meta','link','input','img','hr','br'):
            self.nodes.append(node)
    def handle_endtag(self,tag):
        if self.nodes[-1][0]==tag:self.nodes.pop()
    def handle_data(self,text):
        self.nodes[-1][6]+=text.strip()

page=Page()
page.feed((ROOT/'studio.html').read_text(encoding='utf-8'))
w=Workspace()
def run(text,keys,auto=False):
 d=w.start(text.encode(),'.txt','no-ai',{'fields':keys,'auto':auto})
 out=w.update('finish',dict(d,choices={x['id']:'KEEP' for x in d['items'] if x['action']=='REVIEW'})) if any(x['action']=='REMOVE' for x in d['items']) else None
 return [d,out]
text='پیگیری قرارداد\nشماره تماس ۰۹۱۲۳۴۵۶۷۸۹\nکد ملی ۱۲۳۴۵۶۷۸۹۱\nتلفن ثابت ۰۲۱-۸۸۷۷۶۶۵۵\nمبلغ ۲۵۰٬۰۰۰ ریال و ماده ۲۱۹\nخواهان: علی نمونه'
doc,out=run(text,['phone'])
other,_=run(text,['national'])
long,_=run('\n'.join(['تماس ۰۹۱۲۳۴۵۶۷۸۹']*100),['phone'])
smart,_=run(text,[],True)
none,_=run('این متن شماره ندارد', ['phone'])
print(json.dumps({'dom':page.nodes[0],'/config':configuration(),'/analyze':doc,'/finish':out,'/clear':{},'/discard':{},'other':other,'long':long,'smart':smart,'none':none,'text':text}))
