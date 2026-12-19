'use strict';
const $=id=>document.getElementById(id);
const token=document.querySelector('meta[name=persiandeid-session]').content;
const walker=new Walker($('spider'));
const fa=n=>String(n).replace(/[0-9]/g,d=>'۰۱۲۳۴۵۶۷۸۹'[d]);
const two=n=>String(n).padStart(2,'0');
const limit=(n,lo,hi)=>Math.min(hi,Math.max(lo,n));
const names={row:'شمارهٔ ردیف',manual:'انتخاب دستی',numbers:'همهٔ اعداد'};
const symbols={national:'contact',person:'person',phone:'phone',postal:'pin',address:'pin',email:'email',iban:'bank',account:'bank',card:'bank',manual:'focus'};
const groups=[
 ['اطلاعات شخصی',['phone','national','person','email','address','postal','birth']],
 ['پرونده و ثبت',['case','judgment','archive','org','project','orgid','plate','property']],
 ['اطلاعات بانکی',['card','account','iban']],
 ['اعداد و ارجاعات',['date','amount','law','unknown','numbers']]
];
const descMode={'no-ai':'قواعد محلی',peyma:'قواعد و پِیما',union:'قواعد و دو مدل محلی'};
const tabs=['REMOVE','REVIEW','KEEP'];
let state=null, choices={}, extras=[], ordered=[], counts={}, activeTab='REMOVE', selected=null;
let marks=new Map(), hidden=false,busy=false,manualSpan=null,result=null,raf=0;
let zoom=100,toastTimer,initialSize=parseInt(getComputedStyle(document.documentElement).getPropertyValue('--size'));
let config=null,filter=new Set(),auto=false,sessionOptions=null;
const fieldRows=new Map();
$('motion').checked=true;
walker.style=$('effect').value='laser';
function el(tag,cls='',text){
 const a=document.createElement(tag);if(cls)a.className=cls;if(text!=null)a.textContent=text;return a;
}
function icon(id){
 const a=document.createElementNS('http://www.w3.org/2000/svg','svg'),u=document.createElementNS(a.namespaceURI,'use');
 u.setAttribute('href','#'+id);a.append(u);return a;
}
function setIcon(btn,id,label){
 btn.replaceChildren(icon(id));btn.title=label;btn.setAttribute('aria-label',label);
}
function toast(msg){
 clearTimeout(toastTimer);$('toast').textContent=msg;$('toast').hidden=false;
 toastTimer=setTimeout(()=>$('toast').hidden=true,4200);
}
async function api(path,body='',headers={}){
 const r=await fetch('/'+path,{method:'POST',headers:{'X-PersianDeID-Token':token,'X-PersianDeID-File':sourceFile?.id||'',...headers},body,cache:'no-store'});
 if((path==="word"||path==="pdf")&&r.ok)return r.blob();
 const data=await r.json();
 if(!r.ok){
  const error=Error(data.error||'عملیات انجام نشد.');
  error.diagnostics=data.diagnostics;throw error;
 }
 return data;
}
function errorMessage(e){return e instanceof TypeError?'ارتباط با برنامه محلی قطع شد. برنامه را دوباره باز کنید.':e.message}
setInterval(()=>api('ping').catch(()=>{}),25000);
window.addEventListener('pagehide',()=>{
 fetch('/leaving',{method:'POST',headers:{'X-PersianDeID-Token':token},body:'',keepalive:true}).catch(()=>{});
});
function modalOpen(){return !!document.querySelector('dialog[open]')}
function asking(title,msg,ok){
 $('askTitle').textContent=title;$('ask').textContent=msg;$('yes').textContent=ok;
 const modal=$('confirm');modal.returnValue='no';
 return new Promise(resolve=>{
  modal.onclose=()=>resolve(modal.returnValue==='yes');
  $('yes').onclick=()=>modal.close('yes');$('cancel').onclick=()=>modal.close('no');
  modal.showModal();$('cancel').focus();
 });
}
function setBusy(msg=''){
 busy=!!msg;$('busyText').textContent=msg;$('busy').hidden=!busy;
 document.querySelector('main').inert=busy;document.querySelector('header').inert=busy;
}
const action=h=>choices[h.id]||h.action;
const covered=h=>hidden&&!(['law','row'].includes(h.kind)&&h.action==='KEEP'&&action(h)==='KEEP');
function maskedValue(h){
 if(covered(h))return '••••••••';
 return h.value;
}
const payload=()=>({session:state.session,batch:state.batch});
const spans=()=>extras.filter(h=>action(h)==='REMOVE').map(h=>[h.block,h.start,h.end]);
const options=()=>({fields:[...filter],auto});
const post=(key,value)=>api(key,JSON.stringify(value),{'Content-Type':'application/json'});

let sourceFile=null, running=false, ended=false, seen=new Set();
let sequence=[], step=0, elapsed=0, last=0, lastTarget=null, activeLine=null;
let tentative=new Set(), suggested=false;
const locked=()=>busy||running;
const edited=()=>!!(extras.length||Object.keys(choices).length);
const redacted=h=>action(h)==='REMOVE'&&(ended||seen.has(h));
function textOf(h){return redacted(h)?config.mask:maskedValue(h)}
function fold(text){return text.replace(/[ي]/g,'ی').replace(/[ك]/g,'ک').replace(/[\s‌ٔ]/g,'')}
function searchFields(){
 const q=fold($('query').value);
 for(const [k,v] of fieldRows)v.row.hidden=!fold(names[k]+' '+(k==='phone'?'موبایل تلفن همراه ثابت':'')).includes(q);
 for(const el of $('fieldRows').querySelectorAll('.group-title')){
  el.hidden=!el.dataset.keys.split(' ').some(k=>!fieldRows.get(k).row.hidden);
 }
 $('nothing').hidden=[...fieldRows.values()].some(v=>!v.row.hidden);
}

function buildFields(){
 Object.assign(names,config.fields);names.law='ارجاع قانونی';
 for(const [heading,keys] of groups){
  const label=el('div','group-title',heading);label.dataset.keys=keys.join(' ');
  $('fieldRows').append(label);
  for(const key of keys){
   const row=el('label','field'),input=el('input'),count=el('b');
   row.dataset.key=key;input.type='checkbox';input.setAttribute('aria-label',names[key]);
   input.onchange=()=>{
    suggested=false;
    if(input.checked)tentative.add(key);else tentative.delete(key);
    renderFields();
   };
   row.append(input,el('span','',names[key]),count);
   fieldRows.set(key,{row,input,count});$('fieldRows').append(row);
  }
 }
 const nothing=el('p','', 'فیلدی با این نام پیدا نشد.');nothing.id='nothing';
 $('fieldRows').append(nothing);
}
function renderFields(){
 const preset=Object.keys(config.presets).find(k=>config.presets[k].length===tentative.size&&config.presets[k].every(f=>tentative.has(f)));
 $('preset').value=suggested?'smart':preset||'custom';
 for(const [k,v] of fieldRows){
  const checked=tentative.has(k);
  v.row.classList.toggle('chosen',checked);v.input.checked=checked;
  v.count.textContent=state?fa(state.totals[k]||0):'';
 }
 $('chosenCount').textContent=suggested?'پیشنهاد خودکار':fa(tentative.size)+' فیلد انتخاب شده';
 $('selectionNote').classList.toggle('warn',tentative.has('numbers'));
 $('selectionNote').textContent=suggested?'پیش از خروجی، موارد مشکوک را بررسی کنید.':
    tentative.has('numbers')?'همهٔ اعداد شامل مبلغ و تاریخ می‌شود. ارجاعات قانونی و شمارهٔ ردیف حفظ می‌شوند. موارد متعارض را بررسی کنید.':
    tentative.size===4&&['person','org','project','address'].every(k=>tentative.has(k))?'نام اشخاص، سازمان‌ها و پروژه‌ها و نیز نشانی‌ها بررسی می‌شوند. شماره‌ها انتخاب نشده‌اند.':
    tentative.has('law')?'شمارهٔ مواد و مستندات عمومی در «حفظ‌شده» می‌مانند. موارد مشکوک نیاز به تصمیم شما دارند.':
    !tentative.size?'برای شروع، دست‌کم یک فیلد را انتخاب کنید.':
    'فقط مقادیر شناسایی‌شده در فیلدهای انتخابی حذف می‌شوند.';
 $('applyFields').disabled=!suggested&&!tentative.size;
}
function showFields(){
 if(locked()||!config)return;
 stopMotion();
 tentative=new Set(filter);suggested=auto;$('query').value='';
 renderFields();searchFields();$('fieldRows').scrollTop=0;
 $('fieldsDialog').showModal();
}
$('fieldBtn').onclick=$('fieldSummary').onclick=showFields;
$('query').oninput=searchFields;
function usePreset(key){
 tentative=new Set(config.presets[key]||[]);suggested=key==='smart';
 $('query').value='';searchFields();$('fieldRows').scrollTop=0;renderFields();
}
$('resetFields').onclick=()=>usePreset('none');
$('preset').onchange=()=>usePreset($('preset').value);
$('applyFields').onclick=async()=>{
 if(locked()||(!suggested&&!tentative.size))return;
 const changed=auto!==suggested||tentative.size!==filter.size||[...filter].some(k=>!tentative.has(k));
 if(changed&&edited()&&!await asking('تغییر فیلدها','تصمیم‌های دستی این بررسی پاک می‌شوند. برای گرفتن خروجی فعلی، ابتدا آن را ذخیره کنید.','تغییر فیلدها'))return;
 $('fieldsDialog').close();
 if(!changed)return;
 if(state){
  busy=true;toolbar();
  try{await api('clear')}catch(e){toast(errorMessage(e));return}
  finally{busy=false;toolbar()}
 }
 if(sourceFile)sourceFile.custom=true;
 filter=new Set(tentative);auto=suggested;sessionOptions=options();
 if(state)resetUI(sourceFile,hidden);
 else toolbar();
};
function summary(){
 if(auto)return 'پیشنهاد خودکار';
 if(config&&filter.size===config.presets.all.length&&config.presets.all.every(k=>filter.has(k)))return 'همهٔ فیلدها';
 if(filter.size===1)return filter.has('phone')?'فقط شماره تماس':names[[...filter][0]];
 return fa(filter.size)+' فیلد انتخاب شده';
}
function stopMotion(){cancelAnimationFrame(raf);walker.reset()}
function highlight(h){
 stopMotion();
 if(!$('motion').checked)return;
 const n=marks.get(h.id);if(!n)return;
 const start=performance.now();let last=start;
 const tick=now=>{
  const t=(now-start)/1000;
  if(t>=1.35||!state||selected!==h){stopMotion();return}
  const r=n.getBoundingClientRect(), box=$('stage').getBoundingClientRect();
  const target={x:r.left+r.width/2-box.left,y:r.top+r.height/2-box.top,w:r.width,h:r.height,found:true};
  walker.paint(target,Math.min(.06,(now-last)/1000),action(h),Math.min(1,t*2));
  last=now;raf=requestAnimationFrame(tick);
 };
 raf=requestAnimationFrame(tick);
}
function makeLine(i,items,ranges=[]){
 const line=el('div','line');line.dataset.index=two(i+1);line.dataset.block=i;
 const str=state.lines[i];
 if(i===0&&str.length>0&&str.length<65&&!items.length)line.classList.add('title');
 if(!items.length&&!ranges.length){
  const n=document.createTextNode(str);n.originalOffset=0;line.append(n);return line;
 }
 const letters=Array.from(str);let cursor=0;
 const visible=ranges.length?letters.slice():letters;
 for(const [a,b] of ranges)visible.fill('•',a,b);
 const addText=to=>{
  if(to>cursor){let n=document.createTextNode(visible.slice(cursor,to).join(''));n.originalOffset=cursor;line.append(n)}
 };
 for(let h of items){
  addText(h.start);h.value=letters.slice(h.start,h.end).join('');
  const n=el('bdi','mark',textOf(h));n.dataset.id=h.id;n.dataset.type=action(h);
  n.classList.toggle('manual',!!h.manual);n.classList.toggle('covered',covered(h)&&!redacted(h));n.classList.toggle('seen',ended||seen.has(h));
  if(!redacted(h)&&!hidden&&/^[0-9۰-۹٠-٩ \-+]+$/.test(h.value))n.dir='ltr';
  n.title=names[h.kind]||'داده';marks.set(h.id,n);line.append(n);cursor=h.end;
 }
 addText(letters.length);return line;
}
function renderDocument(){
 const groups=new Map(),masks=new Map();marks=new Map();
 if(hidden)for(const [i,a,b] of state.protected||[]){
  if(!masks.has(i))masks.set(i,[]);
  masks.get(i).push([a,b]);
 }
 ordered=[...state.items,...extras].sort((a,b)=>a.block-b.block||a.start-b.start);
 for(let h of ordered){
  if(!groups.has(h.block))groups.set(h.block,[]);
  groups.get(h.block).push(h);
 }
 const frag=document.createDocumentFragment();
 for(let i=0;i<state.lines.length;i++)frag.append(makeLine(i,groups.get(i)||[],masks.get(i)));
 $('doc').replaceChildren(frag);
 if(selected)marks.get(selected.id)?.classList.add('selected');
}

function refreshVisible(){
 $('filename').textContent=sourceFile?fileName(sourceFile):'بدون سند';
 $('engine').textContent=descMode[state?.mode||$('mode').value]+' · وضعیت';
 $('privacy').classList.toggle('masked',hidden&&!!sourceFile);
 setIcon($('privacy'),hidden?'hide':'view',hidden?'نمایش مقادیر شناسایی‌شده':'پوشاندن مقادیر شناسایی‌شده');
 $('empty').hidden=!!sourceFile;
 $('ready').hidden=!sourceFile||!!state;
 $('notice').hidden=!state?.warnings.length;
 if(state?.warnings.length){
  let warn=state.warnings, notes=[];
  if(warn.includes('pdf_reading_order_unverified'))notes.push('ترتیب متن PDF را با نسخهٔ اصلی تطبیق دهید.');
  if(warn.some(s=>s.startsWith('pdf_no_text_page')))notes.push('بعضی از صفحه‌ها متن قابل استخراج ندارند.');
  if(warn.some(s=>s.startsWith('docx_')))notes.push('برخی اجزای Word حذف یا جابه‌جا می‌شوند. جزئیات را در وضعیت موتورها ببینید.');
  $('notice').textContent=notes.join(' ')||'متن استخراج‌شده را با سند اصلی تطبیق دهید.';
 }
}

function toolbar(){
 const loading=running&&!state;
 $('historyBtn').disabled=locked()||!config;
 $('fileNumber').textContent=fa(library.length);
 $('queueLine').hidden=library.length<2;
 const waiting=pending().length;
 $('runAll').disabled=locked()||!waiting;
 $('runAll').textContent='پردازش صف ('+fa(waiting)+')';
 if(!flight)$('allPercent').textContent=fa(library.length-waiting)+' از '+fa(library.length)+' سند بررسی شده';
 $('work').classList.toggle('running',running);
 $('progressTrack').classList.toggle('searching',loading);
 $('phase').textContent=loading?'در حال خواندن و تشخیص…':running?'انتقال یافته‌ها':ended?'پایان بررسی':sourceFile?'آمادهٔ شروع':'آماده';
 $('live').classList.toggle('still',!running);
 $('live').querySelector('span').textContent=running?'LIVE':ended?'DONE':sourceFile?'READY':'IDLE';
 $('fieldSummary').textContent=summary();
 $('fieldCount').textContent=auto?'خودکار':fa(filter.size);
 $('engine').disabled=locked();
 $('startBtn').disabled=locked()||!config||!sourceFile||!(auto||filter.size);
 $('startBtn').querySelector('span').textContent=running?'در حال اجرا':ended?'شروع دوباره':'شروع';
 for(const key of ['fieldBtn','fieldSummary','settings','openBtn','pasteBtn','browse'])$(key).disabled=locked()||!config;
 $('clear').disabled=$('privacy').disabled=locked()||!sourceFile;
 $('feed').inert=$('tabs').inert=running;
 $('readyTitle').textContent=loading?'در حال بررسی سند…':'سند آماده است';
 $('readyInfo').textContent=loading?'پردازش روی همین دستگاه انجام می‌شود.':
  filter.size===1&&filter.has('phone')?'فقط شماره تماس انتخاب شده است. برای بررسی کل سند، از «انتخاب فیلدها» استفاده کنید.':
  'انتخاب فعلی  ·  '+summary()+'   —   برای بررسی، «شروع» را بزنید.';
 $('hint').textContent=running?'بررسی فیلدهای انتخابی':!sourceFile?'آماده برای ورود سند':!ended?(hidden?'برای دیدن مقادیر هنگام انتقال، آیکون چشم را بزنید.':'مقادیر واقعی هنگام بررسی نمایش داده می‌شوند.'):hidden?'مقادیر شناسایی‌شده پوشیده‌اند.':'برای حذف دستی، بخشی از متن را انتخاب کنید.';
 updateCounts();
}
function updateCounts(){
 document.querySelectorAll('#tabs button').forEach((n,i)=>{
  n.querySelector('b').textContent=fa(counts[tabs[i]]||0);
  n.classList.toggle('active',n.dataset.tab===activeTab);
  n.setAttribute('aria-pressed',n.dataset.tab===activeTab);
 });
 $('emptyFeed').hidden=!!$('feed').children.length;
 $('emptyLabel').textContent=running?'در حال بررسی…':!ended?'پس از شروع، یافته‌ها اینجا نمایش داده می‌شوند.':
  ({REVIEW:'موردی برای بررسی باقی نمانده است.',KEEP:'موردی برای حفظ وجود ندارد.',REMOVE:'موردی برای حذف پیدا نشد. فیلدها را تغییر دهید یا از متن به‌صورت دستی انتخاب کنید.'}[activeTab]);
 const disabled=!ended||locked()||!(counts.REVIEW||counts.REMOVE);
 $('quickPdf').disabled=$('quickWord').disabled=$('output').disabled=disabled;
 $('output').title=counts.REVIEW?'بررسی '+fa(counts.REVIEW)+' مورد باقی‌مانده':counts.REMOVE?'بازبینی و خروجی · '+fa(counts.REMOVE)+' حذف':'بازبینی و خروجی';
}
function row(h,fresh=false){
 const type=action(h), item=el('div','event '+type+(fresh?' fresh':''));
 item.dataset.id=h.id;item.tabIndex=0;item.setAttribute('role','button');item.setAttribute('aria-expanded',h===selected);
 const badge=el('div','badge');badge.append(icon(symbols[h.kind]||'file'));
 const info=el('div','info'),value=el('bdi',covered(h)||/^[\x20-\x7f]+$/.test(h.value)?'ascii':'',maskedValue(h));
 if(/^[0-9۰-۹٠-٩ \-+]+$/.test(h.value))value.dir='ltr';
 info.append(el('span','kind',names[h.kind]||'داده'),value);
 const no=el('span','lineNo');no.append(icon('focus'),document.createTextNode(two(h.block+1)));
 item.append(badge,info,no);
 item.onclick=()=>locate(h,true);
 item.onkeydown=e=>{if(e.target===item&&['Enter',' '].includes(e.key)){e.preventDefault();e.stopPropagation();locate(h,true)}};
 if(selected===h){
  item.classList.add('current');
  let detail=el('div','detail',h.manual?(type==='REVIEW'?'تکرار احتمالی انتخاب دستی':'انتخاب دستی'):type==='REVIEW'?'نیازمند تصمیم شما':type==='REMOVE'?'برای حذف انتخاب شده':'برای حفظ انتخاب شده');
  const why=whyText[h.reason]||whyText[h.rule]||'تصمیم دستی';
  const place=h.position?.[0]?'جدول '+fa(h.position[0])+'، ردیف '+fa(h.position[1])+'، ستون '+fa(h.position[2]):'سطر '+fa(h.block+1);
  detail.append(el('div','because',why),el('div','place',place+' · '+(stageName[h.engine]||'بررسی دستی')));
  if(hidden){
   const reveal=el('button','peek','نمایش متن اطراف این مورد');
   reveal.onclick=e=>{
    e.stopPropagation();
    const shown=detail.querySelector('.snippet');
    if(shown){shown.remove();reveal.textContent='نمایش متن اطراف این مورد'}
    else{detail.append(excerpt(h));reveal.textContent='پوشاندن این عبارت'}
   };
   detail.append(reveal);
  }else detail.append(excerpt(h));
  const actions=el('div','row');
  const button=(title,v,cls)=>{
   const b=el('button',cls,title);b.onclick=e=>{e.stopPropagation();decide(h,v)};actions.append(b);
  };
  if(h.manual){
   if(type==='REVIEW')button('حذف این تکرار','REMOVE','remove');
   button(type==='REVIEW'?'نادیده گرفتن':'لغو حذف دستی','UNDO','keep');
  }
  else{
   if(type!=='REMOVE')button('حذف','REMOVE','remove');
   if(type!=='KEEP')button('حفظ','KEEP','keep');
   if(type!=='REVIEW')button('بررسی مجدد','REVIEW','');
  }
  detail.append(actions);item.append(detail);
 }
 return item;
}

function refreshFeed(){
 counts={REMOVE:0,KEEP:0,REVIEW:0};
 const frag=document.createDocumentFragment();
 const oldest=activeTab==='REVIEW';
 for(let j=oldest?0:ordered.length-1;j>=0&&j<ordered.length;j+=oldest?1:-1){
  const h=ordered[j];if(!ended&&!seen.has(h))continue;
  counts[action(h)]++;
  if(action(h)===activeTab)frag.append(row(h));
 }
 $('feed').replaceChildren(frag);updateCounts();
}
function deselect(){
 if(selected)marks.get(selected.id)?.classList.remove('selected');
 selected=null;
}
function locate(h,toggle=false){
 if(!ended||locked())return;stopMotion();
 const close=toggle&&selected===h;
 deselect();activeTab=action(h);
 if(!close){
  selected=h;let n=marks.get(h.id);n.classList.add('selected');
  const rect=n.getBoundingClientRect(),view=$('reader').getBoundingClientRect();
  $('reader').scrollTop+=rect.top-view.top-view.height*.44;
 }
 refreshFeed();
 const target=$('feed').querySelector('[data-id="'+h.id+'"]');
 if(target){
  const r=target.getBoundingClientRect(),p=$('feed').getBoundingClientRect();
  if(r.bottom>p.bottom||r.top<p.top)$('feed').scrollTop+=r.top-p.top-8;
 }
 if(!close)highlight(h);
}
async function decide(h,v){
 if(!ended||locked())return;
 stopMotion();
 if(v==='REMOVE'&&['law','row'].includes(h.kind)&&!await asking('حذف مورد محافظت‌شده','این مورد احتمالاً بخشی از ارجاع حقوقی یا ردیف جدول است. حذف آن را تأیید می‌کنید؟','حذف این مورد'))return;
 const pending=action(h)==='REVIEW';
 if(v==='UNDO'){
  extras=extras.filter(z=>z!==h);deselect();renderDocument();
 }else{
  if(h.manual){h.action=v}
  else if(v==='RESET'||v===h.action)delete choices[h.id];else choices[h.id]=v;
  deselect();renderDocument();
 }
 if(pending&&v!=='REVIEW'){
  const next=ordered.find(z=>action(z)==='REVIEW'&&z.block>=h.block)||ordered.find(z=>action(z)==='REVIEW');
  if(next){locate(next);return}
 }
 activeTab=v==='UNDO'?'REMOVE':action(h);refreshFeed();$('feed').scrollTop=0;
}

function removeFlights(){document.querySelectorAll('.fly').forEach(n=>n.remove())}
function fly(h,from,dest,ms){
 if(!dest||!from||!$('motion').checked)return;
 const to=dest.getBoundingClientRect();
 // The moving chip must respect the same privacy rule as the two panels.
 const item=el('bdi','fly'+(action(h)==='REVIEW'?' review':''),hidden?names[h.kind]:h.value);
 item.setAttribute('aria-hidden','true');document.body.append(item);
 const left=from.left+(from.width-item.offsetWidth)/2,top=from.top+(from.height-item.offsetHeight)/2;
 item.style.left=left+'px';item.style.top=top+'px';
 const dx=to.right-64-item.offsetWidth-left,dy=to.top+(to.height-item.offsetHeight)/2-top;
 if(!item.animate){item.remove();return}
 const a=item.animate([{transform:'scale(1.06)',opacity:.98},
  {transform:'translate('+dx*.5+'px,'+(dy*.5-28)+'px) scale(1.02)',opacity:1,offset:.48},
  {transform:'translate('+dx+'px,'+dy+'px) scale(.87)',opacity:.14}],
  {duration:ms,easing:'cubic-bezier(.32,.6,.34,1)'});
 a.onfinish=a.oncancel=()=>item.remove();
}
function register(entry,ms){
 const h=entry.hit;
 if(!h||seen.has(h))return;
 const n=marks.get(h.id),from=n.getClientRects()[0]||n.getBoundingClientRect();
 const type=action(h);
 if(activeTab!==type){activeTab=type;refreshFeed()}
 $('feed').querySelector('.fresh')?.classList.remove('fresh');
 const frag=document.createDocumentFragment();
 for(const hit of entry.batch){
  seen.add(hit);counts[action(hit)]++;
  const node=marks.get(hit.id);node.classList.remove('target');node.classList.add('seen');
  if(action(hit)==='REMOVE'){
   node.textContent=config.mask;node.dir='rtl';node.classList.remove('covered');
  }
  if(action(hit)===type)frag.append(row(hit,hit===h));
 }
 $('feed').prepend(frag);$('feed').scrollTop=0;updateCounts();
 fly(h,from,$('feed').firstElementChild,ms);
}
function makeSequence(){
 sequence=[];
 const total=state.lines.length;
 const hits=ordered.filter(h=>action(h)==='REMOVE');
 // Bound the visual pass on long files, without dropping a single decision.
 const stride=Math.max(5,Math.ceil(total/10));
 const chunk=Math.max(1,Math.ceil(hits.length/32));
 let previous=-1;
 for(let j=0;j<hits.length;j+=chunk){
  const batch=hits.slice(j,j+chunk).reverse(),hit=batch[0];
  for(let i=previous+stride;i<hit.block-1;i+=stride)sequence.push({line:i});
  sequence.push({line:hit.block,hit,batch});previous=hit.block;
 }
 if(!hits.length)for(let i=0;i<total;i+=Math.max(1,Math.ceil(total/6)))sequence.push({line:i});
 if(sequence.at(-1)?.line!==total-1)sequence.push({line:total-1});
}
function progress(f){
 f=highest=Math.max(highest,limit(f,0,1));
 if(flight)$('allPercent').textContent='سند '+fa(flight.index+1)+' از '+fa(flight.jobs.length)+' · کل صف '+fa(Math.floor(100*(flight.index+f)/flight.jobs.length))+'٪';
 const p=f>=1?100:limit(Math.floor(f*100),0,99);
 $('percent').textContent=p+'%';$('barFill').style.width=(f*100).toFixed(2)+'%';
 $('progressTrack').setAttribute('aria-valuenow',String(p));
}
function complete(){
 if(!state||ended)return;
 stopMotion();lastTarget?.classList.remove('target');activeLine?.classList.remove('active');
 ended=true;running=false;progress(1);
 seen.clear();sequence=[];activeLine=lastTarget=null;
 for(let h of ordered){
  const n=marks.get(h.id);n.classList.add('seen');
  if(action(h)==='REMOVE'){n.textContent=config.mask;n.dir='rtl';n.classList.remove('covered')}
 }
 activeTab=ordered.some(h=>action(h)==='REVIEW')?'REVIEW':'REMOVE';
 refreshFeed();toolbar();
 if(activeTab==='REVIEW'){
  const h=ordered.find(h=>action(h)==='REVIEW');
  selected=h;marks.get(h.id)?.classList.add('selected');refreshFeed();
  const entry=$('feed').querySelector('[data-id="'+h.id+'"]');
  if(entry)$('feed').scrollTop+=entry.getBoundingClientRect().top-$('feed').getBoundingClientRect().top;
  const r=marks.get(h.id).getBoundingClientRect(),v=$('reader').getBoundingClientRect();
  $('reader').scrollTop+=r.top-v.top-v.height*.45;
 }
 advance();
}
function point(entry,dt){
 const line=$('doc').children[entry.line],n=entry.hit?marks.get(entry.hit.id):line;
 if(line!==activeLine){
  activeLine?.classList.remove('active');activeLine=line;line.classList.add('active');
 }
 const isHit=!!entry.hit;
 if(n!==lastTarget){
  lastTarget?.classList.remove('target');lastTarget=n;
  if(isHit&&!seen.has(entry.hit))n.classList.add('target');
 }
 const view=$('reader'),vr=view.getBoundingClientRect(),r=n.getClientRects()[0]||line.getBoundingClientRect();
 const center=r.top-vr.top+Math.min(r.height/2,vr.height*.27),old=view.scrollTop;
 const delta=center-vr.height*.46;
 const desired=Math.max(0,old+delta), gap=desired-old;
 if(Math.abs(gap)>2)view.scrollTop+=Math.abs(gap)>vr.height*2?gap:gap*(1-Math.exp(-dt*8.7));
 return {x:isHit?r.left-vr.left+r.width/2:vr.width*(.48+.22*Math.sin(step*2)),y:center+old-view.scrollTop,w:isHit?r.width:0,h:Math.min(r.height,42),found:isHit&&!seen.has(entry.hit)};
}

function frame(now){
 if(!running||!state)return;
 const dt=limit((now-last)/1000,0,.075);last=now;elapsed+=dt;
 const entry=sequence[step],h=entry.hit;
 const duration=(flight?.jobs.length>1 ? .30 : 1)*(h?1.42:.57)*(sequence.length>18 ? .67 : 1);
 const phase=elapsed/duration;
 const target=point(entry,dt);
 walker.paint(target,dt,h?action(h):'REVIEW',Math.min(1,phase*1.7));
 if(h&&phase>=.59&&!seen.has(h))register(entry,350*duration);
 progress(.60+.40*(step+Math.min(.99,phase))/sequence.length);
 if(phase>=1){
  step++;elapsed=0;
  if(step>=sequence.length){complete();return}
 }
 raf=requestAnimationFrame(frame);
}
function resetUI(file=null,masked=hidden){
 highest=0;jobNumber++;
 stopMotion();removeFlights();deselect();state=result=manualSpan=lastTarget=activeLine=null;
 sourceFile=file;hidden=masked;ended=running=false;choices={};extras=[];ordered=[];sequence=[];seen.clear();
 marks.clear();activeTab='REMOVE';step=elapsed=0;
 $('doc').replaceChildren();$('feed').replaceChildren();$('input').value='';$('manual').hidden=true;
 $('draft').textContent='';$('toast').hidden=true;$('query').value='';$('fieldRows').scrollTop=0;
 $('ack').checked=false;
 lastFailure=null;$('engineRows').replaceChildren();
 $('feed').scrollTop=$('reader').scrollTop=0;
 for(const v of fieldRows.values())v.count.textContent='';
 progress(0);refreshVisible();refreshFeed();toolbar();
}
let library=[],serialID=0,flight=null,jobNumber=0,highest=0;
function stash(){
 if(!sourceFile)return;
 sourceFile.saved={state,choices,extras,ended,activeTab,filter:[...filter],auto,mode:$('mode').value,
  scroll:$('reader').scrollTop,failure:lastFailure,
  remaining:counts.REVIEW||0,removed:counts.REMOVE||0};
}
function activate(file){
 const snap=file?.saved;
 // A previously opened document keeps its own choices. New files inherit the
 // last applied selection, even after the reviewer revisits an older file.
 if(!snap&&sessionOptions){filter=new Set(sessionOptions.fields);auto=sessionOptions.auto}
 resetUI(file||null,hidden);
 if(snap){
  ({state,choices,extras,ended,activeTab,auto}=snap);filter=new Set(snap.filter);
  $('mode').value=snap.mode;
  lastFailure=snap.failure;
  if(state){renderDocument();$('reader').scrollTop=snap.scroll;progress(1)}
  refreshVisible();refreshFeed();toolbar();
 }
}
function fileName(f){
 return hidden?'سند '+fa(f.id)+' · '+f.ext.toUpperCase():f.name;
}
function showLibrary(){
 if(locked())return;
 stopMotion();stash();
 const list=$('fileList');list.replaceChildren();
 for(const f of library){
  const s=f.saved, item=el('button','fileItem');
  item.classList.toggle('here',f===sourceFile);
  const title=el('bdi','',fileName(f));
  const tag=s?.failure?'خطا · تلاش دوباره':!s?.ended?'در صف':s.remaining?fa(s.remaining)+' نیازمند بررسی':s.removed?fa(s.removed)+' حذف · آمادهٔ بازبینی':'بدون حذف';
  item.append(el('span','itemNo',fa(f.id)),title,el('span','stateTag',tag));
  item.onclick=()=>{$('library').close();activate(f);if(s?.failure)toast(s.failure.message)};
  list.append(item);
 }
 $('fileSummary').textContent=fa(library.length)+' سند در این نشست · '+fa(library.filter(f=>f.saved?.ended).length)+' بررسی شده';
 $('allBtn').disabled=!library.some(f=>!f.saved?.ended);
 $('eraseAll').disabled=!library.length;
 if(!$('library').open)$('library').showModal();
}
function addFiles(files){
 if(locked()||!config)return;
 const fresh=[];
 let total=library.reduce((n,f)=>n+f.source.size,0),skipped=0;
 for(const f of files){
  if(!['txt','docx','pdf'].includes(f.ext)||!f.source.size||f.source.size>20*1024*1024||
     total+f.source.size>100*1024*1024||library.length+fresh.length>=20){skipped++;continue}
  total+=f.source.size;fresh.push({...f,id:String(++serialID)});
 }
 if(fresh.length){
  stash();library.push(...fresh);activate(fresh[0]);$('startBtn').focus();
 }
 if(skipped)toast(fa(skipped)+' فایل پذیرفته نشد. فرمت و حجم را بررسی کنید. سقف نشست ۲۰ فایل و ۱۰۰ مگابایت است.');
}
function picked(files){addFiles(Array.from(files,f=>({source:f,ext:f.name.split('.').pop().toLowerCase(),name:f.name})))}
function openInput(source,ext='txt',name='متن ورودی.txt'){addFiles([{source,ext,name}])}
function pending(){
 return library.filter(f=>f===sourceFile ? !ended : !f.saved?.ended);
}
function startGroup(){
 if(locked())return;
 stash();
 const jobs=pending();
 if(!jobs.length)return;
 if($('library').open)$('library').close();
 flight={jobs,index:0,errors:0,mode:$('mode').value,fields:[...filter],auto};
 return runNext();
}
function runNext(){
 const f=flight.jobs[flight.index];
 activate(f);
 if(!f.saved||!f.custom){
  filter=new Set(flight.fields);auto=flight.auto;$('mode').value=flight.mode;
 }
 return start();
}
function advance(failed=false){
 stash();
 if(!flight)return;
 if(failed)flight.errors++;
 if(++flight.index<flight.jobs.length){
  runNext();return;
 }
 const done=flight;
 flight=null;toolbar();
 $('allPercent').textContent=fa(done.jobs.length)+' از '+fa(done.jobs.length)+' · ۱۰۰٪'+(done.errors?' · '+fa(done.errors)+' خطا':'');
 showLibrary();
}
$('historyBtn').onclick=showLibrary;
$('allBtn').onclick=$('runAll').onclick=startGroup;
$('moreFiles').onclick=()=>{$('library').close();$('picker').click()};
$('eraseAll').onclick=async()=>{
 $('library').close();
 if(!await asking('پاک کردن تاریخچه','تمام سندها و تصمیم‌ها از حافظهٔ این نشست پاک شوند؟ فایل‌های اصلی تغییری نمی‌کنند.','پاک کردن'))return;
 setBusy('پاک کردن تاریخچه…');
 try{await api('clear-all');library=[];activate(null)}
 catch(e){toast(errorMessage(e))}
 finally{setBusy();toolbar()}
};
async function start(){
 if(locked()||!config||!sourceFile||!(auto||filter.size))return;
 if(edited()&&!await asking('بررسی دوباره','با شروع دوباره، تصمیم‌های دستی فعلی پاک می‌شوند.','شروع دوباره'))return;
 resetUI(sourceFile,hidden);
 running=true;toolbar();
 progress(0);
 const poll=setInterval(pollProgress,280);
 try{
  const reply=await api('analyze',sourceFile.source,{'X-PersianDeID-Ext':'.'+sourceFile.ext,'X-PersianDeID-Mode':$('mode').value,'X-PersianDeID-Options':JSON.stringify(options())});
  state=reply;
  renderDocument();refreshVisible();refreshFeed();progress(.60);toolbar();
  $('reader').scrollTop=0;$('feed').scrollTop=0;
  if(!$('motion').checked){complete();return}
  makeSequence();last=performance.now();raf=requestAnimationFrame(frame);
 }catch(e){
  resetUI(sourceFile,hidden);lastFailure={message:errorMessage(e),trace:e.diagnostics};
  if(!flight){if(e.diagnostics)openDiagnostics();else toast(errorMessage(e))}advance(true);
 }finally{clearInterval(poll)}
}
$('startBtn').onclick=start;
$('picker').onchange=e=>{picked(e.target.files);e.target.value=''};
$('openBtn').onclick=$('browse').onclick=()=>$('picker').click();
$('pasteBtn').onclick=()=>{$('replaceNote').hidden=!sourceFile;$('txtDialog').showModal();$('input').focus()};
$('submit').onclick=()=>{
 const val=$('input').value;
 if(!val.trim()){$('input').setCustomValidity('ابتدا متن را وارد کنید.');$('input').reportValidity();return}
 $('txtDialog').close();
 return openInput(new Blob([val],{type:'text/plain'}),'txt','متن ورودی.txt',true);
};
$('input').oninput=()=>$('input').setCustomValidity('');
$('txtDialog').addEventListener('close',()=>{$('input').value='';$('input').setCustomValidity('')});
$('settings').onclick=()=>{stopMotion();$('options').showModal()};
document.querySelectorAll('.close').forEach(b=>b.onclick=()=>b.closest('dialog').close());
$('options').onclose=refreshVisible;

$('clear').onclick=async()=>{
 if(!sourceFile||locked())return;
 if(!await asking('بستن سند','سند و انتخاب‌های فعلی از این نشست پاک می‌شوند. فایل اصلی تغییری نمی‌کند.','بستن سند'))return;
 setBusy('بستن سند…');
 try{await api('clear');library=library.filter(f=>f!==sourceFile);activate(library[0]||null)}catch(e){toast(errorMessage(e))}
 finally{setBusy();toolbar()}
};
$('privacy').onclick=async()=>{
 if(!sourceFile||locked())return;
 stopMotion();
 if(hidden&&!await asking('نمایش داده‌های خصوصی','مقادیر واقعی در متن و ستون راست نمایش داده می‌شوند. اگر صفحه را با دیگران به اشتراک گذاشته‌اید، نمایش را متوقف کنید.','نمایش مقادیر'))return;
 hidden=!hidden;refreshVisible();
 if(state){renderDocument();refreshFeed()}
};
$('full').onclick=async()=>{
 try{if(document.fullscreenElement)await document.exitFullscreen();else await document.documentElement.requestFullscreen()}
 catch(e){toast('نمایش تمام‌صفحه در این پنجره در دسترس نیست.')}
};
document.addEventListener('fullscreenchange',()=>{$('full').title=document.fullscreenElement?'خروج از تمام‌صفحه':'تمام‌صفحه'});
function changeZoom(v){
 zoom=limit(zoom+v,70,160);
 $('zoom').textContent=zoom+'%';$('doc').style.setProperty('--size',(zoom/100*initialSize)+'px');
 $('smaller').disabled=zoom<=70;$('bigger').disabled=zoom>=160;
 walker.clear();
}
$('smaller').onclick=()=>changeZoom(-10);$('bigger').onclick=()=>changeZoom(10);
document.querySelectorAll('[data-tab]').forEach(btn=>btn.onclick=()=>{
 if(running)return;deselect();activeTab=btn.dataset.tab;refreshFeed();$('feed').scrollTop=0;
});
$('doc').addEventListener('click',e=>{
 const n=e.target.closest('.mark');if(!n||!window.getSelection().isCollapsed)return;
 const h=ordered.find(x=>x.id===n.dataset.id);if(h)locate(h);
});
$('reader').addEventListener('wheel',()=>{if(!running)stopMotion()},{passive:true});
document.addEventListener('pointerdown',e=>{
 if(!e.target.closest('#manual')){$('manual').hidden=true;manualSpan=null}
});
function manualChoice(){
 const sel=window.getSelection();if(!ended||locked()||!state||!sel.rangeCount||sel.isCollapsed)return;
 const range=sel.getRangeAt(0);
 if(!$('doc').contains(range.commonAncestorContainer))return;
 stopMotion();
 const n=range.startContainer;
 if(n!==range.endContainer||n.originalOffset===undefined||n.nodeType!==3){
  toast('فقط یک عبارت علامت‌نخورده از یک بخش متن را انتخاب کنید. برای تغییر موارد رنگی روی آن‌ها بزنید.');return;
 }
 const s=range.toString().trim();if(!s)return;
 const offset=range.startOffset+range.toString().indexOf(s);
 const start=n.originalOffset+Array.from(n.data.slice(0,offset)).length;
 const block=Number(n.parentElement.dataset.block);
 manualSpan={start,end:start+Array.from(s).length,block,action:'REMOVE',kind:'manual',value:s,manual:true,id:'M'+crypto.randomUUID(),reason:'manual'};
 const rect=range.getBoundingClientRect(),b=$('manual');
 b.hidden=false;b.style.left=limit(rect.left+rect.width/2-b.offsetWidth/2,7,window.innerWidth-b.offsetWidth-7)+'px';
 b.style.top=limit(rect.top-b.offsetHeight-7,7,window.innerHeight-b.offsetHeight-7)+'px';
}
$('reader').addEventListener('mouseup',manualChoice);
$('reader').addEventListener('touchend',()=>setTimeout(manualChoice,200));
$('manual').onmousedown=e=>e.preventDefault();
// Fold glyph variants while retaining original Python (code-point) offsets.
// Do not merge words separated by punctuation, different rows, or document boundaries.
function phraseIndex(chars){
 const starts=[],ends=[],parts=[];
 let i=0;
 for(const raw of chars){
  if(/[\u0640\u064b-\u065f\u200e\u200f\ufeff]/u.test(raw)){
   if(parts.length)ends[ends.length-1]=i+1;
   i++;continue;
  }
  const glyph=raw==='ي'?'ی':raw==='ك'?'ک':/[\s\u200b\u200c\u200d]/u.test(raw)?' ':raw;
  if(glyph===' '&&parts[parts.length-1]===' '){ends[ends.length-1]=++i;continue}
  parts.push(glyph);
  for(let j=0;j<glyph.length;j++){starts.push(i);ends.push(i+1)}
  i++;
 }
 return {key:parts.join(''),starts,ends};
}
function phraseMatches(lines,span,marked,protectedRanges,cap){
 const out=[],blocked=new Map();
 function reserve(block,start,end){
  if(!blocked.has(block))blocked.set(block,[]);
  blocked.get(block).push([start,end]);
 }
 for(const item of marked)reserve(item.block,item.start,item.end);
 for(const range of protectedRanges)reserve(...range);
 reserve(span.block,span.start,span.end);
 const source=Array.from(lines[span.block]);
 const isPart=c=>!!c&&/[\p{L}\p{M}\p{N}_\u200c\u200d]/u.test(c);
 if(isPart(source[span.start-1])||isPart(source[span.end]))return [];
 const needle=phraseIndex(source.slice(span.start,span.end)).key.trim();
 if(needle.length<2||!/[\p{L}\p{N}]/u.test(needle))return [];
 for(let block=0;block<lines.length;block++){
  const chars=Array.from(lines[block]);
  const {key,starts,ends}=phraseIndex(chars);
  const ranges=(blocked.get(block)||[]).sort((a,b)=>a[0]-b[0]);
  let cursor=0,pos=0;
  while((pos=key.indexOf(needle,pos))!==-1){
   const start=starts[pos],end=ends[pos+needle.length-1];
   pos++;
   if(isPart(chars[start-1])||isPart(chars[end]))continue;
   while(cursor<ranges.length&&ranges[cursor][1]<=start)cursor++;
   if(cursor<ranges.length&&ranges[cursor][0]<end)continue;
   if(out.length>=cap)return null;
   out.push({block,start,end,kind:'manual',manual:true,action:'REVIEW',reason:'manual_match',id:'M'+crypto.randomUUID()});
   pos+=needle.length-1;
  }
 }
 return out;
}
function addSelected(withRepeats){
 const span=manualSpan;$('manual').hidden=true;manualSpan=null;
 if(!span||!state||!ended||locked())return;
 if(extras.length>=5000){toast('سقف پنج هزار حذف دستی برای این سند پر شد.');return}
 const found=withRepeats?phraseMatches(state.lines,span,ordered,state.protected||[],4999-extras.length):[];
 if(!found){toast('تعداد تکرارها زیاد است. یک عبارت بلندتر انتخاب کنید.');return}
 window.getSelection().removeAllRanges();extras.push(span,...found);
 renderDocument();locate(found[0]||span);
 toast(found.length?fa(found.length)+' تکرار بدون علامت برای بازبینی اضافه شد.':
       withRepeats?'مورد انتخاب شد. تکرار کامل دیگری در متن بدون علامت پیدا نشد.':'عبارت به فهرست حذف اضافه شد.');
}
$('manualOne').onclick=()=>addSelected(false);
$('manualMore').onclick=()=>addSelected(true);
window.addEventListener('keydown',e=>{
 if(locked()||modalOpen())return;
 if(e.ctrlKey&&e.code==='KeyO'){e.preventDefault();$('openBtn').click();return}
 if(e.ctrlKey||e.metaKey||e.altKey||e.target.closest('input,textarea,select,[role=button]'))return;
 if(e.code==='Escape'){$('manual').hidden=true;deselect();refreshFeed()}
});
window.addEventListener('dragover',e=>{e.preventDefault();if(!locked()&&!modalOpen()&&e.dataTransfer.types.includes('Files'))$('drop').hidden=false});
window.addEventListener('dragleave',e=>{if(!e.relatedTarget)$('drop').hidden=true});
window.addEventListener('drop',e=>{
 e.preventDefault();$('drop').hidden=true;
 if(!locked()&&!modalOpen())picked(e.dataTransfer.files);
});
new ResizeObserver(()=>walker.resize()).observe($('stage'));
const formatLabels={word:'Word',pdf:'PDF'};
let preferredFormat=null;
function exportMessage(message='',warning=false){
 const note=$('exportMessage');
 note.hidden=!message;note.textContent=message;
 note.classList.toggle('warn',warning);
}
function readyToSave(){
 $('ack').disabled=$('result').querySelector('.close').disabled=busy;
 $('save').disabled=$('printBackup').disabled=$('pdf').disabled=$('word').disabled=!$('ack').checked||!result||busy;
 $('json').disabled=!result||busy;
}
async function finish(format){
 const r=await post('finish',{...payload(),choices,manual:spans()});
 const report=r.report;$('printBackup').hidden=true;
 preferredFormat=format;
 for(const kind of Object.keys(formatLabels))$(kind).classList.toggle('preferred',kind===format);
 $('resultTitle').textContent=(format?'پیش‌نمایش خروجی '+formatLabels[format]:'بازبینی و خروجی')+' · سند '+fa(sourceFile.id);
 $('maskSample').textContent=config.mask;
 $('verifyNote').textContent=(report.writer==='structured'?'ساختار Word بازسازی شد.':'Word به شکل متنی بازسازی شد.')+' متن فایل با پیش‌نویس مطابقت دارد.';
 $('stats').textContent=fa(report.removed_count)+' حذف  ·  '+fa(report.repeated_values)+' مقدار تکراری در خروجی';
 $('resultInfo').textContent=r.warning||'این پیش‌نویس از متن استخراج‌شده ساخته شده است. پیش از انتشار آن را با اصل تطبیق دهید.';
 $('resultInfo').classList.toggle('warn',!!r.warning);
 exportMessage();
 const panel=$('draft'),next=$('nextRisk'),hits=[];
 next.hidden=true;next.onclick=null;
 panel.textContent='';
 if(r.marks?.length){
  const chars=Array.from(r.draft);
  let cursor=0;
  for(const [a,b,k] of r.marks){
   if(a<cursor||b<=a||b>chars.length)continue;
   const node=el('mark','residual',chars.slice(a,b).join(''));
   node.title=names[k]||k;
   panel.append(document.createTextNode(chars.slice(cursor,a).join('')),node);
   hits.push(node);cursor=b;
  }
  panel.append(document.createTextNode(chars.slice(cursor).join('')));
  if(hits.length){
   let i=-1;
   next.hidden=false;
   next.textContent='مشاهدهٔ موارد احتمالی باقی‌مانده ('+fa(hits.length)+')';
   next.onclick=()=>{
    if(i>=0)hits[i].classList.remove('current');
    i=(i+1)%hits.length;
    hits[i].classList.add('current');
    hits[i].scrollIntoView({block:'center'});
    next.textContent=fa(i+1)+' از '+fa(hits.length)+' · '+hits[i].title+' · بعدی';
   };
  }
 }else panel.textContent=r.draft;
 $('ack').checked=false;$('draft').scrollTop=$('reviewNotes').scrollTop=0;
 result=r;
}
async function openReview(format=null){
 if(!state||!ended||locked()||modalOpen())return;
 stopMotion();
 const pending=ordered.find(h=>action(h)==='REVIEW');
 if(pending){locate(pending);toast('برای موارد مشکوک، حذف یا حفظ را انتخاب کنید.');return}
 if(!counts.REMOVE)return;
 if(hidden&&!await asking('مشاهدهٔ خصوصی پیش‌نویس','متن خروجی شامل داده‌های حفظ‌شده و احتمالاً موارد شناسایی‌نشده است.','مشاهده خروجی'))return;
 setBusy('در حال بررسی دوبارهٔ پیش‌نویس…');
 try{
  await finish(format);
  $('result').showModal();
  $('reviewNotes').scrollTop=$('draft').scrollTop=0;
  $('result').querySelector('.resultBody').scrollTop=0;
 }
 catch(e){toast(errorMessage(e))}
 finally{setBusy();readyToSave()}
}
$('output').onclick=()=>openReview();
$('quickPdf').onclick=()=>openReview('pdf');
$('quickWord').onclick=()=>openReview('word');
$('result').onclose=()=>{
 if(state&&result)post('discard',{...payload(),ticket:result.ticket}).catch(()=>{});
 preferredFormat=null;exportMessage();
 result=null;$('nextRisk').onclick=null;$('nextRisk').hidden=true;$('draft').textContent='';$('ack').checked=false;readyToSave()
};
$('result').addEventListener('cancel',e=>{if(busy)e.preventDefault()});
$('ack').onchange=()=>{
 readyToSave();
 if($('ack').checked&&preferredFormat&&!busy)$(preferredFormat).focus({preventScroll:true});
};
function saveAs(name,content,type){
 const blob=content instanceof Blob?content:new Blob([content],{type});
 const a=el('a'),url=URL.createObjectURL(blob);
 a.href=url;a.download=name;$('result').append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),6000);
}
$('save').onclick=()=>{if(result&&$('ack').checked)saveAs(outputName('txt'),'\ufeff'+result.draft,'text/plain;charset=utf-8')};
$('json').onclick=()=>{if(result)saveAs(outputName('json'),JSON.stringify(result.report,null,2),'application/json')};
function outputName(ext){return 'PersianDeID-'+sourceFile.id.padStart(2,'0')+'-clean.'+ext}
async function downloadFile(kind){
 if(!result||!$('ack').checked||busy)return;
 busy=true;readyToSave();
 const ticket=result.ticket;
 exportMessage('در حال ساخت فایل '+formatLabels[kind]+'…');
 try{
  const blob=await post(kind,{...payload(),ticket});
  if(result?.ticket===ticket&&$('ack').checked){
   const name=outputName(kind==='word'?'docx':'pdf');
   saveAs(name,blob);
   if(kind==='pdf')$('printBackup').hidden=true;
   exportMessage('دانلود '+name+' آغاز شد.');
  }
 }catch(e){
  exportMessage(errorMessage(e),true);
  if(kind==='pdf')$('printBackup').hidden=false;
 }finally{busy=false;readyToSave()}
}
$('word').onclick=()=>downloadFile('word');
$('pdf').onclick=()=>downloadFile('pdf');
$('printBackup').onclick=()=>{
 if(!result||!$('ack').checked||busy)return;
 const copy=el('div','printCopy',result.draft);copy.dir='rtl';
 document.body.append(copy);document.body.classList.add('printing');
 try{window.print()}finally{copy.remove();document.body.classList.remove('printing')}
};
$('mode').onchange=()=>{if(sourceFile)sourceFile.custom=true};
$('effect').onchange=()=>{walker.style=$('effect').value;stopMotion()};
let lastFailure=null,awaiting=false;
const stageName={parser:'استخراج متن',structure:'تحلیل جدول',peyma:'مدل پِیما',combined:'مدل ترکیبی',
 regex:'الگوها',algorithm:'اعتبارسنجی',legal_context:'فیلدهای صریح',context:'بافت حقوقی',identity:'بخش مشخصات اشخاص',ner:'مدل محلی',
 link:'تکرار نام‌ها',protection:'حفظ ارجاعات',decision:'تصمیم‌گیری',detection:'تشخیص اطلاعات',ready:'آماده‌سازی نمایش'};
const whyText={
 payee_hint:'نام احتمالی صاحب حساب در متن پرداخت. عبارت را پیش از حذف بررسی کنید.',
 section_group:'چند عبارت در یک سطر از بخش مشخصات دیده شد. هر نام را جدا بررسی کنید.',
 section_line:'این سطر در ادامهٔ بخش مشخصات است. بررسی کنید که نام شخص باشد.',
 section_cell:'این خانه کنار فهرست مشخصات قرار دارد. نقش و نام خانوادگی را بررسی کنید.',
 section_list:'این عبارت از فهرست شماره‌دار مشخصات استخراج شده است.',
 section_repeat:'این عبارت در بخش مشخصات همین سند هم دیده شده است.',
 manual_match:'این عبارت شبیه انتخاب دستی شماست. پیش از حذف، جمله را بررسی کنید.',repeat_hint:'این نام جای دیگری در همین سند پیشنهاد شده است.',short_family:'نام کوچک و ابتدا و انتهای نام خانوادگی با یک نام در سند سازگار است. هویت را بررسی کنید.',delivery:'نشانی احتمالی در متن روایت یا تحویل مرسوله',co_party:'احتمال نام طرف بعدی در فهرست اشخاص',untyped_party:'ممکن است شخص حقیقی یا حقوقی باشد.',name_hint:"الگوی احتمالی نام و نام خانوادگی",place:'نام مکان بر اساس متن اطراف',
 kin_party:'نام طرف پیش از «فرزند» با توجه به عنوان فیلد و نام بعد از آن شناسایی شد.',
 kin_parent:'نام پس از «فرزند» جدا از نام طرف تشخیص داده شد.',
 kin_party_review:'این عبارت پیش از «فرزند» آمده است. بررسی کنید نام شخص باشد.',
 kin_parent_review:'نام احتمالی پس از «فرزند» را جداگانه بررسی کنید.',
 table_address:'نشانی در ستون مشخصات',table_name:'نام در جدول مشخصات',father:'نام پدر، مادر یا نسبت خانوادگی',
 guided_caption:'عنوان دارای راهنما در ردیف قبلی است. نام پیشنهادی را بررسی کنید.',table_org:'شخص حقوقی در جدول',table_id:'شناسه در خانهٔ دارای عنوان',table_value:'مقدار فیلد جدول',
 incident:'محل حادثه ممکن است هویت افراد را آشکار کند.',name_context:'نام پس از عنوان یا نقش شخص',
 company_component:'عنوان احتمالی شرکت از نام پروژه جدا شده است. این پیشنهاد ثبت رسمی شرکت را تأیید نمی‌کند.',
 project_component:'نام احتمالی پروژه است. دربارهٔ آن جدا از نام شرکت تصمیم بگیرید.',
 employer_review:'نام احتمالی سازمان بعد از عنوان شغل. فقط بخش مشخص‌شده حذف می‌شود. اگر عبارت عمومی است، حفظ را بزنید.',
 org_context:'نام احتمالی شخص حقوقی',label_name:'فیلد هویتی دارای عنوان',identifier:'شناسه با الگو یا برچسب مشخص',
 ambiguous:'نوع شناسه با قطعیت مشخص نیست.',digits:'انتخاب همهٔ اعداد',vehicle:'قالب پلاک خودرو',
 plate_short:'پلاک احتمالی بدون کد منطقه',address_context:'نشانی بر اساس متن اطراف',ner:'پیشنهاد مدل محلی، نیازمند تأیید',
 linked:'نام کامل در این سند شناخته شده است.',surname:'تطبیق نام خانوادگی به‌تنهایی قطعی نیست.',
 similar:'شباهت املایی با نام خانوادگی',citation:'شمارهٔ ماده، بند یا تبصره',row_number:'شمارهٔ ردیف',
 public_reference:'ارجاع عمومی یا تاریخ تصویب',protected_title:'عنوان نقش یا مرجع عمومی',
 conflict:'دو نشانهٔ متفاوت برای این عبارت وجود دارد.',citation_conflict:'تعارض بین شناسه و ارجاع حقوقی',
 overlap:'این بخش با یک فیلد دیگر هم‌پوشانی دارد.',invalid:'آزمون ساختار یا رقم کنترل رد شد. مقدار همچنان ممکن است خصوصی باشد.',
 irregular:'قالب شناسه غیرعادی است. احتمال خطای ورود داده وجود دارد.',risk:'برای حفظ ارزش حقوقی، دربارهٔ حذف تاریخ یا مبلغ تصمیم بگیرید.',
 unselected:'این فیلد برای حذف انتخاب نشده است.'
};
function excerpt(h){
 const chars=Array.from(state.lines[h.block]),x=el('div','snippet');
 const a=Math.max(0,h.start-48),b=Math.min(chars.length,h.end+48);
 x.append(document.createTextNode((a?'…':'')+chars.slice(a,h.start).join('')),el('mark','',chars.slice(h.start,h.end).join('')),
          document.createTextNode(chars.slice(h.end,b).join('')+(b<chars.length?'…':'')));
 return x;
}
async function pollProgress(){
 if(awaiting||!running||state)return;
 awaiting=true;const job=jobNumber;
 try{
  const p=await api('progress');
  if(job!==jobNumber||!running||state||!stageName[p.stage])return;
  const m=$('mode').value;
  const stages=['parser','structure',...(m==='no-ai'?[]:m==='union'?['peyma','combined']:['peyma']),'detection','context','identity','link','protection','decision','ready'];
  const i=stages.indexOf(p.stage);if(i<0)return;
  const f=limit(p.done/Math.max(1,p.total),0,1);
  $('progressTrack').classList.remove('searching');
  progress(.60*(i+f)/stages.length);
  $('phase').textContent=stageName[p.stage];$('readyTitle').textContent=stageName[p.stage]+'…';
  $('readyInfo').textContent=p.total>1?fa(p.done)+' از '+fa(p.total)+' بخش':'پردازش روی همین دستگاه انجام می‌شود.';
 }catch{}finally{awaiting=false}
}
const warnNames={metadata:'مشخصات فایل',thumbnail:'تصویر بندانگشتی',external:'پیوند بیرونی',comments:'دیدگاه‌ها',hidden:'متن پنهان',
 revisions:'ردگیری تغییرات',custom_xml:'دادهٔ سفارشی',embedded:'فایل توکار',image_not_read:'تصویر خوانده‌نشده',
 hyperlinks:'پیوندها',drawing:'شکل یا تصویر',alternate:'نمای جایگزین',fields:'فیلد پویا',bound_data:'دادهٔ متصل',
 parts_inline:'سربرگ، پابرگ یا یادداشت در متن',notes_inline:'یادداشت در متن',textbox_inline:'کادر در متن',
 unsupported_content:'بخش پشتیبانی‌نشده',legacy_merge:'ادغام قدیمی',signatures:'امضای دیجیتال',
 pdf_reading_order_unverified:'ترتیب نامطمئن PDF',pdf_no_text_page:'صفحهٔ بدون متن'};
function openDiagnostics(){
 if(!config||running)return;
 const info=config.runtime, rows=$('engineRows');rows.replaceChildren();
 const meta={present:'فایل‌ها موجودند',missing:'یافت نشد',revision:'نسخهٔ نامعتبر',incomplete:'فایل ناقص'};
 $('runtimeInfo').textContent='Python '+info.python+' · '+(info.venv?'محیط مجازی':'محیط اصلی')+
  '\nPyTorch '+(info.packages.torch||'—')+' · Transformers '+(info.packages.transformers||'—')+
  '\nپِیما  '+meta[info.models.peyma]+'   ·   ترکیبی  '+meta[info.models.combined];
 const trace=lastFailure?.trace||state?.diagnostics||{};
 $('diagStatus').textContent=lastFailure?.message||(state?'گزارش اجرای همین سند · '+descMode[state.mode]:'هنوز سندی تحلیل نشده است. وجود فایل مدل به معنی اجرای آن نیست.');
 $('diagStatus').classList.toggle('warn',!!lastFailure);
 function line(...parts){const r=el('div','drow');for(const p of parts)r.append(el('span','',p));rows.append(r)}
 if(Object.keys(trace).length)line('مرحله','وضعیت','بخش‌ها','تعداد','زمان (ms)');
 for(const [key,t] of Object.entries(trace)){
  line(stageName[key]||key,t.status==='ran'?'اجرا شد':t.status==='failed'?'خطا':'غیرفعال',fa(t.blocks),fa(t.evidence),fa(t.ms));
  if(t.revision)rows.append(el('small','rev',t.revision+' · '+fa(t.windows)+' پنجرهٔ متن'));
 }
 const flags=[...new Set((state?.warnings||[]).map(v=>warnNames[v.split(':')[0].replace('docx_','')]||'جزء پشتیبانی‌نشده'))];
 $('diagNote').textContent=(flags.length?'موارد نیازمند توجه در ورودی\n'+flags.join('، ')+'\n':'')+
  (state?'تعدادها برای استخراج، قطعه‌های متن Word هستند و برای موتورهای تشخیص، شواهد هر مرحله. شمارش‌ها قابل جمع نیستند. صفر بودن موارد مشکوک تضمین انتشار نیست.':'در حالت «قواعد محلی» هیچ مدل زبانی اجرا نمی‌شود.');
 $('diagnostics').showModal();
}
$('engine').onclick=$('inspectEngines').onclick=openDiagnostics;


async function init(){
 resetUI();
 try{
  config=await api('config');
  filter=new Set(config.presets.all);
  sessionOptions=options();
  for(let opt of $('mode').options)opt.disabled=!config.modes.includes(opt.value);
  $('modelNote').textContent=config.modes.length===1?'قواعد و تشخیص ساختار فعال‌اند. مدل زبانی در این محیط آماده نیست.':'مدل‌های محلی قابل انتخاب‌اند. وضعیت اجرای واقعی پس از شروع نمایش داده می‌شود.';
  buildFields();toolbar();
 }catch(e){toast(errorMessage(e))}
}
init();
