"""Read semantic DOCX content and rebuild only allowed WordprocessingML.

The tree kept in memory contains layout numbers/flags and paragraph indices.
No input ZIP entry, attribute, style definition or relationship is copied verbatim.
"""
import io
import re
import xml.etree.ElementTree as ET
from zipfile import ZipFile, BadZipFile, ZIP_DEFLATED
from persiandeid.core.intake import WORD, MC, PART_PATTERN, word_name as kind, word_children, InputError
from persiandeid.studio.export import CT, RELS, END, word_bytes
from xml.sax.saxutils import escape

def attr(node, name='val', default=''):
    if node is None:return default
    return next((val for key,val in node.attrib.items() if key.rsplit('}',1)[-1]==name),default)

def child(node,k):
    if node is not None:
        return next((x for x in node if kind(x)==k),None)

def on(node,k):
    x=child(node,k)
    return x is not None and attr(x) not in ('false','off','0')

def number(node,name='val',default=0,maximum=20000):
    v=attr(node,name)
    return min(maximum,int(v)) if re.fullmatch('[0-9]{1,7}',v) else default

def xml(blob):
    if re.search(br'<!\s*(?:DOCTYPE|ENTITY)',blob.replace(b'\0',b''),re.I):
        raise InputError('invalid or unsupported DOCX')
    return ET.fromstring(blob)

def style(r):
    p=child(r,'rPr')
    return (on(p,'b') or on(p,'bCs'),on(p,'i') or on(p,'iCs'),
            attr(child(p,'u')) not in ('','none','0'),
            number(child(p,'szCs')) or number(child(p,'sz')))

def hidden(pr):
    return any(on(pr,k) for k in ('vanish','webHidden','specVanish'))

def hidden_styles(root):
    parent={};concealed=set()
    for e in root:
        if kind(e)=='docDefaults' and any(hidden(x) for x in e.iter() if kind(x)=='rPr'):
            raise InputError('unsupported_hidden')
        if kind(e)!='style':continue
        k=attr(e,'styleId')
        if not k:continue
        parent[k]=attr(child(e,'basedOn'))
        if hidden(child(e,'rPr')):concealed.add(k)
    for k in parent:
        cur=k;seen=set()
        while cur and cur not in seen:
            if cur in concealed:
                concealed.add(k);break
            seen.add(cur);cur=parent.get(cur)
            if len(seen)>100:raise InputError('unsupported_hidden')
    if any(attr(e,'default') in ('1','true') and attr(e,'styleId') in concealed for e in root):
        raise InputError('unsupported_hidden')
    return concealed

def run_parts(p,rootpath,styles):
    raw=[]; spans=[]; length=0; run_id=0
    def walk(node,path,fmt=(False,False,False,0),run=0):
        nonlocal length,run_id
        for j,x in enumerate(word_children(node),1):
            t=kind(x)
            if t in {'p','txbxContent','pPr','rPr','del','moveFrom','object','instrText','fldData','delText'}:continue
            xp=path+'/'+x.tag.rsplit('}',1)[-1]+f'[{j}]'
            if t=='r':
                if hidden(child(x,'rPr')) or attr(child(child(x,'rPr'),'rStyle')) in styles:continue
                run_id+=1;walk(x,xp,style(x),run_id);continue
            val=(x.text or '') if t=='t' else {'tab':'\t','ptab':'\t','br':'\n','cr':'\n','noBreakHyphen':'\u2011','softHyphen':'\xad'}.get(t)
            if val is None:walk(x,xp,fmt,run);continue
            if not val:continue
            val=val.replace('\r\n','\n').replace('\r','\n').replace('\u2028','\n').replace('\u2029','\n')
            spans.append(dict(start=length,end=length+len(val),run=run,node=xp,fmt=fmt))
            length+=len(val);raw.append(val)
    walk(p,rootpath)
    return ''.join(raw),spans

IGNORE={'del','moveFrom','delText','pPr','rPr','trPr','tcPr','tblPr','object','altChunk','instrText'}
FLAGS={'del':'revisions','ins':'revisions','delText':'revisions','moveFrom':'revisions','moveTo':'revisions',
       'rPrChange':'revisions','pPrChange':'revisions','vanish':'hidden','webHidden':'hidden','specVanish':'hidden',
       'altChunk':'unsupported_content','object':'embedded','sym':'unsupported_content','pict':'drawing',
       'hyperlink':'hyperlinks','instrText':'fields','fldSimple':'fields','txbxContent':'textbox_inline',
       'drawing':'drawing','dataBinding':'bound_data','subDoc':'unsupported_content','commentRangeStart':'comments',
       'footnoteReference':'notes_inline','endnoteReference':'notes_inline','hMerge':'legacy_merge'}
PART_FLAGS={'word/media/':'image_not_read','word/embeddings/':'embedded','word/comments':'comments',
            'docProps/':'metadata','docProps/thumbnail':'thumbnail','customXml/':'custom_xml',
            'word/people':'metadata','word/activeX/':'embedded','word/vba':'embedded','word/glossary/':'unsupported_content',
            '_xmlsignatures/':'signatures','word/diagrams/':'unsupported_content','word/charts/':'unsupported_content'}

class Layout:
    def __init__(self,warnings):
        self.warnings=warnings
        self.styles=set();self.tree=[];self.blocks=[];self.tables=0;self.size=0;self.runs=0
    def warn(self,name):self.warnings.add('docx_'+name)
    def add_part(self,root,part):
        self.part=part
        if part!='word/document.xml':self.warn('parts_inline')
        for el in root.iter():
            name=kind(el)
            if name in FLAGS:self.warn(FLAGS[name])
            if el.tag.rsplit('}',1)[-1] in ('blip','imagedata'):self.warn('image_not_read')
            if el.tag=='{'+MC+'}AlternateContent':self.warn('alternate')
        self.walk(root,'/'+root.tag.rsplit('}',1)[-1]+'[1]',self.tree,{},False)
    def walk(self,el,path,to,context,box,depth=0):
        if depth>96:raise InputError('large')
        tag=kind(el)
        if tag in IGNORE:return
        if tag=='r' and (hidden(child(el,'rPr')) or attr(child(child(el,'rPr'),'rStyle')) in self.styles):return
        if tag in ('footnote','endnote') and attr(el,'type') in ('separator','continuationSeparator','continuationNotice'):return
        if tag=='txbxContent':box=True
        if tag=='tbl':
            self.tables+=1
            grid=child(el,'tblGrid')
            widths=[number(c,'w') for c in (list(grid) if grid is not None else []) if kind(c)=='gridCol'][:100]
            tbl=dict(tag='tbl',idx=self.tables,rows=[],widths=widths,rtl=on(child(el,'tblPr'),'bidiVisual'))
            to.append(tbl)
            context={'table':self.tables,'rtl':tbl['rtl'],'outer_table':context.get('table',0)}
            to=tbl['rows']
        elif tag=='tr' and context.get('table'):
            before=number(child(child(el,'trPr'),'gridBefore'),maximum=99)
            data=dict(tag='row',cells=[],before=before)
            to.append(data);context=dict(context,row=len(to));to=data['cells']
        elif tag=='tc' and context.get('table') and context.get('row'):
            pr=child(el,'tcPr')
            span=max(1,number(child(pr,'gridSpan'),default=1,maximum=100))
            merge=child(pr,'vMerge')
            vm='' if merge is None else ('restart' if attr(merge)=='restart' else 'continue')
            col=to[-1]['col']+to[-1]['span'] if to else context.get('before',0)
            if col+span>256:raise InputError('large')
            data=dict(tag='cell',items=[],col=col,span=span,merge=vm,width=number(child(pr,'tcW'),'w'))
            to.append(data);context=dict(context,cell=len(to),col=col,span=span,merge=vm)
            to=data['items']
        elif tag=='p':
            if attr(child(child(el,'pPr'),'pStyle')) in self.styles:
                raw,spans='',[]
            else:raw,spans=run_parts(el,path,self.styles)
            self.size+=len(raw);self.runs+=len(spans)
            if self.size>1200000 or len(raw)>180000 or len(self.blocks)>=25000 or self.runs>200000:raise InputError('large')
            idx=len(self.blocks)
            src=dict(part=self.part,xml_path=path,in_textbox=box,paragraph=idx+1,**context)
            self.blocks.append((src,raw,spans))
            align=attr(child(child(el,'pPr'),'jc'))
            to.append(dict(tag='p',idx=idx,align=align if align in ('left','right','both','center') else 'right'))
            # Text boxes form their own paragraph sequence, never double-count the parent.
            if attr(child(child(el,'pPr'),'pStyle')) in self.styles or not any(kind(x)=='txbxContent' for x in el.iter()):return
        for i,x in enumerate(word_children(el),1):
            name=kind(x)
            if name in IGNORE:continue
            if tag=='tr':context['before']=before if context.get('table') else 0
            self.walk(x,path+'/'+x.tag.rsplit('}',1)[-1]+f'[{i}]',to,context,box,depth+1)

def read_layout(path,warnings):
    layout=Layout(warnings)
    try:
        with ZipFile(path) as archive:
            files=archive.namelist()
            if len(files)>12000:raise InputError('large')
            if len(set(files))!=len(files):raise InputError('invalid or unsupported DOCX')
            parts=['word/document.xml']+sorted(n for n in files if PART_PATTERN.fullmatch(n))
            rels=[n for n in files if n.endswith('.rels')]
            styles=['word/styles.xml'] if 'word/styles.xml' in files else []
            if sum(archive.getinfo(n).file_size for n in parts+rels+styles)>48*1024*1024:raise InputError('large')
            for n in files:
                for prefix,flag in PART_FLAGS.items():
                    if n.startswith(prefix):layout.warn(flag)
                if n.startswith('word/') and n.endswith('.xml') and n not in parts and not n.startswith(('word/styles','word/settings','word/numbering','word/fontTable','word/webSettings','word/theme/','word/comments')):
                    layout.warn('unsupported_content')
            if styles:
                layout.styles=hidden_styles(xml(archive.read(styles[0])))
                if layout.styles:layout.warn('hidden')
            for name in rels:
                for rel in xml(archive.read(name)):
                    if attr(rel,'TargetMode').lower()=='external':layout.warn('external')
            for part in parts:layout.add_part(xml(archive.read(part)),part)
    except InputError:raise
    except (BadZipFile,ET.ParseError,KeyError,ValueError,RuntimeError,NotImplementedError,IndexError,TypeError) as exc:
        raise InputError('invalid or unsupported DOCX') from exc
    return layout

def run_xml(text,fmt):
    if not text:return ''
    bold,italic,underline,size=fmt
    size=size if 16<=size<=72 else 24
    style='<w:rFonts w:ascii="Calibri" w:cs="B Titr"/>'
    if bold:style+='<w:b/><w:bCs/>'
    if italic:style+='<w:i/><w:iCs/>'
    style+=f'<w:sz w:val="{size}"/><w:szCs w:val="{size}"/>'
    if underline:style+='<w:u w:val="single"/>'
    content=''.join('<w:tab/>' if s=='\t' else '<w:br/>' if s=='\n' else '<w:t xml:space="preserve">'+escape(s)+'</w:t>' for s in re.split('([\t\n])',text) if s)
    return '<w:r><w:rPr>'+style+'<w:lang w:bidi="fa-IR"/></w:rPr>'+content+'</w:r>'

def structured(doc,edits):
    """Edits keyed by source paragraph, with untouched coordinates across runs."""
    blocks=doc['blocks']
    def paragraph(node):
        index=node['idx']; block=blocks[index]
        spans=block['runs'];raw=block['raw_text'];changes=edits.get(index,[])
        chunks=[];j=0
        for piece in spans:
            left,right=piece['start'],piece['end']
            pos=left;parts=[]
            while j<len(changes) and changes[j][0]<right:
                a,b,value=changes[j]
                if a>=left:parts.extend((raw[pos:a],value))
                pos=max(pos,min(b,right))
                if b>right:break
                j+=1
            parts.append(raw[pos:right])
            chunks.append(run_xml(''.join(parts),piece['fmt']))
        return '<w:p><w:pPr><w:bidi/><w:jc w:val="'+node['align']+'"/></w:pPr>'+''.join(chunks)+'</w:p>'
    def render(items):
        return ''.join(paragraph(i) if i['tag']=='p' else table(i) for i in items)
    def table(t):
        rows=t['rows']
        if not rows or any(not r['cells'] for r in rows):raise ValueError('bad table')
        n=max(c['col']+c['span'] for r in rows for c in r['cells'])
        widths=t['widths'] if len(t['widths'])==n and all(t['widths']) else [max(100,9250//n)]*n
        borders=''.join('<w:'+v+' w:val="single" w:sz="4" w:color="888888"/>' for v in ['top','left','bottom','right','insideH','insideV'])
        xml=['<w:tbl><w:tblPr>','<w:bidiVisual/>' if t['rtl'] else '',
             '<w:tblW w:type="pct" w:w="5000"/><w:tblBorders>',borders,'</w:tblBorders></w:tblPr><w:tblGrid>',
             ''.join(f'<w:gridCol w:w="{w}"/>' for w in widths),'</w:tblGrid>']
        active=set()
        for r in rows:
            xml.append('<w:tr>')
            if r['before']:xml.append('<w:trPr><w:gridBefore w:val="%d"/></w:trPr>'%r['before'])
            continuing=set()
            for c in r['cells']:
                xml.append('<w:tc><w:tcPr>')
                if c['width']:xml.append('<w:tcW w:type="dxa" w:w="%d"/>'%c['width'])
                if c['span']>1:xml.append('<w:gridSpan w:val="%d"/>'%c['span'])
                if c['merge']:
                    key=(c['col'],c['span'])
                    if c['merge']=='continue' and key not in active:raise ValueError('bad vertical merge')
                    if c['merge']=='continue' and any(p['tag']!='p' or blocks[p['idx']]['raw_text'].strip() for p in c['items']):
                        raise ValueError('content in continuation')
                    continuing.add(key)
                    xml.append('<w:vMerge w:val="'+c['merge']+'"/>')
                if not c['items'] or c['items'][-1]['tag']!='p':raise ValueError('missing paragraph')
                xml.extend(['</w:tcPr>',render(c['items']),'</w:tc>'])
            active=continuing
            xml.append('</w:tr>')
        xml.append('</w:tbl>')
        return ''.join(xml)
    start='<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:document xmlns:w="'+WORD+'"><w:body>'
    contents=start+render(doc['layout'])+END
    data=io.BytesIO()
    with ZipFile(data,'w',ZIP_DEFLATED) as z:
        z.writestr('[Content_Types].xml',CT)
        z.writestr('_rels/.rels',RELS)
        z.writestr('word/document.xml',contents)
    return data.getvalue()

def verify_docx(data,draft):
    from persiandeid.core.intake import ingest_bytes
    with ZipFile(io.BytesIO(data)) as z:
        if sorted(z.namelist())!=sorted(['[Content_Types].xml','_rels/.rels','word/document.xml']):raise InputError('writer')
        if z.read('_rels/.rels')!=RELS.encode() or z.read('[Content_Types].xml')!=CT.encode():raise InputError('writer')
        root=xml(z.read('word/document.xml'))
        allowed=set('document body tbl tblPr bidiVisual tblW tblBorders top left bottom right insideH insideV tblGrid gridCol tr trPr gridBefore tc tcPr tcW gridSpan vMerge p pPr bidi jc spacing r rPr rFonts b bCs i iCs sz szCs u lang t br tab sectPr pgSz pgMar'.split())
        for x in root.iter():
            props={'gridCol':{'w'},'tcW':{'w','type'},'tblW':{'w','type'},'rFonts':{'ascii','cs'},
                   't':{'space'},'lang':{'bidi'},'spacing':{'after','line'},'pgSz':{'w','h'},
                   'pgMar':{'top','right','bottom','left','header','footer','gutter'}}
            valid=props.get(kind(x),{'val','color','sz'} if kind(x) in ('top','left','bottom','right','insideH','insideV') else
                            {'val'} if kind(x) in ('jc','u','sz','szCs','gridSpan','vMerge','gridBefore') else set())
            if any(k.rsplit('}',1)[-1] not in valid for k in x.attrib):raise InputError('writer')
            if kind(x) not in allowed or (kind(x)!='t' and (x.text or '').strip()) or (x.tail or '').strip():raise InputError('writer')
    result=ingest_bytes(data,'.docx')
    if set(result['warnings'])-{'no_text'}:raise InputError('writer')
    if '\n'.join(b['raw_text'] for b in result['blocks'])!=draft:raise InputError('writer')
    return result

def rebuild(doc,edits,draft):
    mode='text'
    if doc.get('layout'):
        try:
            data=structured(doc,edits)
            return data,verify_docx(data,draft),'structured'
        except (ValueError,KeyError,TypeError,IndexError,RecursionError,ET.ParseError):
            mode='fallback'
    data=word_bytes(draft)
    return data,verify_docx(data,draft),mode

