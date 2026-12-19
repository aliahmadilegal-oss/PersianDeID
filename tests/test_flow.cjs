// Controller regression test. A simulated DOM and real in-memory Python review.
const vm=require('node:vm'),fs=require('node:fs'),assert=require('node:assert');
const path=require('node:path'),cp=require('node:child_process');
const app=name=>fs.readFileSync(path.join(__dirname,'../persiandeid/studio',name),'utf8');
const win=process.platform==='win32';
const data=JSON.parse(cp.execFileSync(win?'py':'python3',[...(win?['-3']:[]),'-B','-S',path.join(__dirname,'flow_fixture.py')],{encoding:'utf8'}));
const ids={}, flights=[];let sent;
function matches(o,s){
 if(s.startsWith('.'))return o.classList.contains(s.slice(1));
 if(s.startsWith('#'))return o.id===s.slice(1);
 if(s.startsWith('[data-'))return s.includes('=')?o.dataset.id===s.split('"')[1]:o.dataset[s.slice(6,-1)]!=null;
 if(s==='dialog[open]')return !!o.open;
 return s===o.tag;
}
function seek(o,s){
 const st=s.split(' ');
 if(st.length===2)return ids[st[0].slice(1)].querySelectorAll(st[1]);
 const out=[]; for(let a of o.children){if(matches(a,s))out.push(a);out.push(...seek(a,s))}
 return out;
}
class N {
 constructor(tag,id='',cls='',value='',txt=''){
  this.tag=tag;this.id=id;this.children=[];this.className=cls||'';this.value=value;this._text=txt;this.dataset={};this.scrollTop=0;
  this.offsetWidth=120;this.offsetHeight=24;this.style={setProperty(k,v){this[k]=v}};
  this.classList={contains:k=>this.className.split(' ').includes(k),toggle:(k,v)=>v?this.classList.add(k):this.classList.remove(k),add:k=>{if(!this.classList.contains(k))this.className+=' '+k},remove:k=>{this.className=this.className.split(' ').filter(x=>x!==k).join(' ')}};
  if(id)ids[id]=this;
 }
 set id(n){this._id=n;if(n)ids[n]=this} get id(){return this._id} get firstElementChild(){return this.children[0]}
 set textContent(s){this._text=s;this.children=[]}
 get textContent(){return this._text+this.children.map(a=>a.textContent).join('')}
 get options(){return this.children}
 replaceChildren(...args){this.children=[];this._text='';this.append(...args)}
 append(...args){for(let a of args){if(a.tag==='frag')this.append(...a.children);else{this.children.push(a);a.parentElement=this;}}}
 prepend(a){if(a.tag==='frag')this.children.unshift(...a.children);else this.children.unshift(a);a.parentElement=this}
 setAttribute(k,v){this[k]=v}
 querySelectorAll(s){return seek(this,s)}
 querySelector(s){return this.querySelectorAll(s)[0]}
 closest(s){return matches(this,s)?this:this.parentElement?.closest(s)}
 addEventListener(){}
 showModal(){this.open=true}
 close(ret){this.returnValue=ret;this.open=false;this.onclose?.()}
 getBoundingClientRect(){
  const w=this.tag==='bdi'?85:955;
  const l=this.id==='reader'?28:this.tag==='bdi'?462:1020;
  let t=this.closest('.line');
  const top=t?154+Number(t.dataset.block)*44-ids.reader.scrollTop:135;
  const height=this.id==='reader'||this.id==='spider'?650:35;
  return {top,left:l,width:w,height,bottom:top+height,right:l+w}
 }
 getClientRects(){return [this.getBoundingClientRect()]}
 scrollIntoView(){}
 focus(){dom.activeElement=this}
 removeAttribute(k){delete this[k]}
 animate(frames,opts){flights.push({txt:this.textContent,frames,opts});return {}}
 remove(){if(this.parentElement)this.parentElement.children=this.parentElement.children.filter(n=>n!==this)}
}
function build([tag,id,cls,rate,tab,val,txt,children]){
 let a=new N(tag,id,cls,val,txt);a.dataset={rate,tab};a.append(...children.map(build));return a
}
let dom=build(data.dom);
const gfx=new Proxy({createLinearGradient:()=>({addColorStop(){}}),createRadialGradient:()=>({addColorStop(){}})},{get:(o,k)=>o[k]||(()=>{})});
ids.spider.getContext=()=>gfx;ids.mode.value='no-ai';
dom.createElement=(s)=>new N(s);dom.createElementNS=(u,s)=>new N(s);
dom.body=dom.querySelector('body');dom.documentElement=dom;dom.getElementById=id=>ids[id];
dom.createDocumentFragment=()=>new N('frag');dom.createTextNode=t=>new N('txt',null,'','',t);
dom.fonts={ready:Promise.resolve()};
const query=dom.querySelector.bind(dom);dom.querySelector=s=>s.startsWith('meta')?{content:'fixture'}:query(s);
let tick,clock=0,finishPayload,requests=[],failExport=false;
const ctxt={assert,Math,document:dom,Blob,console,performance:{now:()=>clock},setInterval(){},clearInterval(){},setTimeout(){},clearTimeout(){},getComputedStyle(){return {getPropertyValue:()=>'20px'}},requestAnimationFrame:fn=>{tick=fn;return 77},cancelAnimationFrame:()=>{tick=null},window:{matchMedia:()=>({matches:false}),addEventListener(){},innerHeight:900},ResizeObserver:class {observe(){}},fetch:async(path,opt)=>{
 requests.push(path);if(path==='/analyze')sent=JSON.parse(opt.headers['X-PersianDeID-Options']);
 if(path==='/finish')finishPayload=JSON.parse(opt.body);
 if(path==='/pdf'||path==='/word'){
  if(failExport)return {ok:false,json:async()=>({error:'نمونهٔ خطای تبدیل'})};
  assert.equal(JSON.parse(opt.body).ticket,data['/finish'].ticket);
  return {ok:true,blob:async()=>new Blob([path])}
 }
 let reply=data[path];if(!reply)throw new Error('No fixture for '+path);
 return {ok:true,json:async()=>JSON.parse(JSON.stringify(reply))};
}};
vm.createContext(ctxt);
const run=s=>vm.runInContext(s,ctxt);
run(app('spider.js'));
let init=run(app('studio.js'));
function playOut(){
 let last=0,frames=0,transferred=false;
 while(tick){
  let fn=tick; tick=null; clock+=33; fn(clock);frames++;
  const p=Number.parseFloat(ids.barFill.style.width);
  assert(p>=last&&p<=100);last=p;
  if(p>0&&p<100&&ids.feed.children.length)transferred=true;
  if(frames>2200)throw Error('Does not finish');
 }
 assert.equal(run('running'),false);assert.equal(ids.percent.textContent,'100%');
 return transferred;
}
let completed=false;
process.on('beforeExit',()=>{if(!completed)process.exitCode=1});
(async()=>{
 await init;
 assert.equal(ids.effect.value,'laser');assert.equal(run('walker.style'),'laser');
 ids.effect.value='spider';ids.effect.onchange();assert.equal(run('walker.style'),'spider');
 ids.effect.value='laser';ids.effect.onchange();assert.equal(run('walker.style'),'laser');
 assert(!ids.blank&&!ids.linked&&ids.quickPdf.disabled&&ids.quickWord.disabled);
 assert.equal(data['/config'].mask,'(حذف شده)');
 assert.equal(ids.quickWord.parentElement,ids.output.parentElement);
 assert.equal(ids.quickPdf.parentElement,ids.output.parentElement);
 for(const b of [ids.word,ids.pdf,ids.save,ids.json]){
  assert(b.closest('#exportDock'));assert(b.querySelector('svg'));assert(!b.closest('.resultBody'));
 }
 assert.deepStrictEqual(requests,['/config']);assert.equal(run('state'),null);
 assert.equal(run('hidden'),false);
 assert(!ids.empty.hidden);assert(ids.output.disabled);assert.equal(ids.doc.children.length,0);
 assert(ids.startBtn.disabled);assert.equal(run('fieldRows.size'),23);
 ids.engine.onclick();assert(ids.diagnostics.open);ids.diagnostics.close();
 ids.fieldBtn.onclick();assert(ids.fieldsDialog.open);
 assert.equal(ids.preset.value,'all');
 assert.equal(ids.fieldSummary.textContent,'همهٔ فیلدها');
 assert.equal(run("filter.size"),22);
 assert(run("config.presets.all.every(k=>fieldRows.get(k).input.checked)"));
 assert(!run("fieldRows.get('numbers').input.checked"));
 assert.deepStrictEqual(JSON.parse(run("JSON.stringify(options())")),{fields:data['/config'].presets.all,auto:false});
 ids.query.value='تلفن';ids.query.oninput();
 assert.equal(run('[...fieldRows.values()].filter(v=>!v.row.hidden).length'),1);
 ids.query.value='';ids.query.oninput();
 const phone=run("fieldRows.get('phone').input");
 phone.checked=false;phone.onchange();
 assert.equal(run("tentative.size"),21);ids.fieldsDialog.close();assert.equal(run("filter.size"),22);
 ids.fieldBtn.onclick();assert(phone.checked);
 phone.checked=false;phone.onchange();await ids.applyFields.onclick();
 assert.equal(run("filter.size"),21);assert(!run("filter.has('phone')"));
 run("activate({saved:{filter:config.presets.all,auto:false,choices:{},extras:[],ended:false,activeTab:'REMOVE',mode:'no-ai'}})");
 assert.equal(run("filter.size"),22);
 run("activate({})");assert.equal(run("filter.size"),21);assert(!run("filter.has('phone')"));
 run("activate(null)");
 ids.fieldBtn.onclick();ids.preset.value='phone';ids.preset.onchange();await ids.applyFields.onclick();
 assert.equal(run("filter.size"),1);
 ids.pasteBtn.onclick();ids.input.value=data.text;
 await ids.submit.onclick();
 assert.deepStrictEqual(requests,['/config']);assert(!ids.ready.hidden&&ids.empty.hidden&&!ids.startBtn.disabled);
 assert.equal(run('hidden'),false);
 await ids.privacy.onclick();assert.equal(run('hidden'),true);
 let processing=ids.startBtn.onclick();assert(ids.startBtn.disabled);assert(ids.progressTrack.classList.contains('searching'));
 await ids.startBtn.onclick();await processing;
 assert.deepStrictEqual(requests,['/config','/analyze']);assert.deepStrictEqual(sent,{fields:['phone'],auto:false});
 assert(run('running'));assert(tick);assert(ids.output.disabled);assert.equal(ids.feed.children.length,0);
 assert(playOut());
 assert.equal(run('counts.REMOVE'),2);assert.equal(ids.feed.children.length,2);
 assert.equal(flights.length,2);assert(flights.every(f=>f.frames[2].transform.includes('translate')&&f.opts.duration>0));
 assert(flights.every(f=>f.txt.includes('شماره تماس')&&!f.txt.includes('۰۹۱۲')));
 assert(!ids.feed.textContent.includes('۰۹۱۲'));assert(!ids.doc.textContent.includes('۰۹۱۲'));assert.equal(ids.doc.textContent.split('(حذف شده)').length-1,2);
 assert(!ids.output.disabled);
 assert(!ids.quickPdf.disabled&&!ids.quickWord.disabled);
 assert(!ids.doc.textContent.includes('۱۲۳۴۵۶۷۸۹۱'));
 ids.feed.firstElementChild.onclick();assert(run('selected'));assert(tick);run('stopMotion()');
 const pos=Array.from(data['/finish'].draft).join('').indexOf('۱۲۳۴۵۶۷۸۹۱');
 data['/finish'].marks=[[pos,pos+10,'national']];
 let busy=ids.output.onclick();ids.yes.onclick();await busy;
 assert(ids.result.open);assert.equal(finishPayload.batch,1);
 assert(!('blank' in finishPayload||'linked' in finishPayload));
 assert.equal(ids.maskSample.textContent,'(حذف شده)');
 assert.equal(ids.draft.textContent,data['/finish'].draft);
 assert(ids.draft.textContent.includes('۱۲۳۴۵۶۷۸۹۱'));assert(ids.draft.textContent.includes('۲۱۹'));assert(!ids.draft.textContent.includes('۰۹۱۲'));
 assert(!ids.nextRisk.hidden);ids.nextRisk.onclick();
 assert.equal(ids.draft.querySelector('mark').textContent,'۱۲۳۴۵۶۷۸۹۱');
 assert.equal(ids.ack.checked,false);assert(ids.word.disabled);
 ids.ack.checked=true;ids.ack.onchange();assert(!ids.word.disabled);ids.result.close();
 // Simulated responses use the real ticket from the Python fixture.
 run("globalThis.saved=[];saveAs=(name,body)=>saved.push([name,body])");
 for(const [shortcut,kind,ext] of [[ids.quickPdf,'pdf','pdf'],[ids.quickWord,'word','docx']]){
  const btn=ids[kind],before=run('saved.length');
  const query=shortcut.onclick();ids.yes.onclick();await query;
  assert(ids.result.open);assert.equal(run('preferredFormat'),kind);
  assert(btn.classList.contains('preferred'));assert.equal(ids.ack.checked,false);
  assert(!ids[kind==='pdf'?'word':'pdf'].classList.contains('preferred'));
  assert(btn.disabled);
  await btn.onclick();assert.equal(run('saved.length'),before);
  ids.ack.checked=true;ids.ack.onchange();assert(!btn.disabled);assert.equal(dom.activeElement,btn);
  if(kind==='pdf'){
   const warnings=ids.resultInfo.textContent;
   failExport=true;await btn.onclick();failExport=false;
   assert(!ids.printBackup.hidden);assert(!ids.exportMessage.hidden);
   assert.equal(ids.resultInfo.textContent,warnings);assert(!btn.disabled);
  }
  const running=btn.onclick();assert(btn.disabled);await btn.onclick();await running;
  assert.equal(run('saved.length'),before+1);
  assert.equal(run('saved.at(-1)[0]'),'PersianDeID-01-clean.'+ext);
  assert.equal(await run('saved.at(-1)[1].text()'),'/'+kind);assert(ids.printBackup.hidden);
  assert(!btn.disabled);assert(btn.querySelector('svg'));
  ids.result.close();
 }
 console.log('PASS — laser default, fixed mask, export dock, PDF and Word shortcuts, acknowledgement, retry, preserved warnings');
 ids.fieldBtn.onclick();
 run("usePreset('none');let ni=fieldRows.get('national').input;ni.checked=true;ni.onchange()");
 await ids.applyFields.onclick();
 assert.equal(run('state'),null);assert(!ids.ready.hidden);assert.equal(ids.feed.children.length,0);assert.equal(ids.percent.textContent,'0%');
 assert.equal(requests.filter(q=>q==='/analyze').length,1);
 let priv=ids.privacy.onclick();ids.yes.onclick();await priv;
 data['/analyze']=data.other;
 await ids.startBtn.onclick();assert(playOut());
 assert.equal(flights.at(-1).txt,'۱۲۳۴۵۶۷۸۹۱');assert(ids.feed.textContent.includes('۱۲۳۴۵۶۷۸۹۱'));
 assert.deepStrictEqual(sent,{fields:['national'],auto:false});assert.equal(run('counts.REMOVE'),1);
 assert(ids.doc.textContent.includes('۰۹۱۲'));assert(!ids.doc.textContent.includes('۱۲۳۴۵۶۷۸۹۱'));
 ids.fieldBtn.onclick();run("usePreset('phone')");await ids.applyFields.onclick();
 data['/analyze']=data.long;await ids.startBtn.onclick();assert(playOut());
 assert.equal(ids.feed.children.length,100);assert.equal(run('counts.REMOVE'),100);
 assert.equal(ids.doc.textContent.split('(حذف شده)').length-1,100);
 data['/analyze']=data.none;await ids.startBtn.onclick();playOut();assert(ids.output.disabled);
 assert(ids.quickPdf.disabled&&ids.quickWord.disabled);
 ids.fieldBtn.onclick();run("usePreset('smart')");await ids.applyFields.onclick();
 data['/analyze']=data.smart;await ids.startBtn.onclick();playOut();assert.equal(run('activeTab'),'REVIEW');
 assert(run('selected'));assert(ids.feed.textContent.includes('ردیف')||ids.feed.textContent.includes('سطر'));
 const beforeReview=requests.length;
 await ids.quickPdf.onclick();await ids.quickWord.onclick();
 assert(!ids.result.open);assert.equal(requests.length,beforeReview);
 const count=run('counts.REVIEW');assert(count>0);await run("decide(selected,'KEEP')");
 assert.equal(run('counts.REVIEW'),count-1);
 ids.engine.onclick();assert(ids.engineRows.textContent.includes('اجرا شد'));ids.diagnostics.close();
 ids.motion.checked=false;
 let again=ids.startBtn.onclick();ids.yes.onclick();await again;assert(!tick);assert.equal(ids.percent.textContent,'100%');
 let reset=ids.clear.onclick();ids.yes.onclick();await reset;
 assert.equal(run('state'),null);assert(!ids.empty.hidden);assert(ids.startBtn.disabled);
 assert.equal(ids.doc.children.length,0);
 // New session default, isolated history and batch processing.
 assert.equal(run('hidden'),false);
 const before=requests.filter(p=>p==='/analyze').length;
 ids.picker.onchange({target:{files:[{name:'a.txt',size:10},{name:'b.docx',size:6},{name:'c.pdf',size:10}]}});
 assert.equal(run('library.length'),3);assert.equal(ids.filename.textContent,'a.txt');
 assert.equal(requests.filter(p=>p==='/analyze').length,before);
 ids.motion.checked=false;
 data['/analyze']=data.smart;
 await ids.runAll.onclick();
 for(let i=0;i<32&&!ids.library.open;i++)await Promise.resolve();
 assert.equal(run('flight'),null);assert(ids.library.open);
 assert.equal(ids.fileList.children.length,3);assert.equal(ids.percent.textContent,'100%');
 assert.equal(requests.filter(p=>p==='/analyze').length,before+3);
 ids.fileList.children[0].onclick();
 assert.equal(ids.filename.textContent,'a.txt');
 const unreviewed=run('counts.REVIEW');assert(unreviewed>0);
 await run("decide(ordered.find(h=>action(h)==='REVIEW'),'KEEP')");
 assert.equal(run('counts.REVIEW'),unreviewed-1);
 ids.historyBtn.onclick();ids.fileList.children[1].onclick();
 assert.equal(ids.filename.textContent,'b.docx');
 assert.equal(run('counts.REVIEW'),unreviewed);
 await ids.privacy.onclick();
 ids.historyBtn.onclick();assert(!ids.fileList.textContent.includes('a.txt'));ids.fileList.children[0].onclick();
 assert.equal(run('hidden'),true);
 assert.equal(run('counts.REVIEW'),unreviewed-1);
 const dropOne=ids.clear.onclick();ids.yes.onclick();await dropOne;
 assert.equal(run('library.length'),2);assert.equal(run('sourceFile.name'),'b.docx');
 data['/clear-all']={};ids.historyBtn.onclick();
 const wipe=ids.eraseAll.onclick();ids.yes.onclick();await wipe;
 assert.equal(run('library.length'),0);assert.equal(run('sourceFile'),null);
 console.log('PASS — 3 queued files, history, private view, separate decisions, close one, wipe all');
 // A missed word can prompt a review, without changing protected or marked words.
 ctxt.crypto=require('node:crypto').webcrypto;
 ctxt.window.getSelection=()=>({removeAllRanges(){}});
 const samples=['کیان مهر','🔵 كيان‌مهر','کیان مهری','کیان مهر','کیان مهر','کیان   مِهر','کیان','مهر'];
 ctxt.testLines=samples;
 const matches=run("phraseMatches(testLines,{block:0,start:0,end:8},[{block:3,start:0,end:4}],[[4,2,4]],10)");
 assert.equal(matches.length,2);
 assert.equal(matches.map(h=>h.block).join(','),'1,5');
 assert.equal(matches[0].start,2);
 assert.equal(run("phraseMatches(['علی','علی‌رضا','علیه','🔴 علی'],{block:0,start:0,end:3},[],[],10).length"),1);
 assert.equal(run("phraseMatches(testLines,{block:0,start:0,end:8},[],[],1)"),null);
 ids.fieldBtn.onclick();run("usePreset('words')");assert.equal(run("tentative.size"),4);assert(run("tentative.has('project')"));ids.fieldsDialog.close();
 run("state={lines:['آبنوس','آبنوس','آبنوس'],protected:[],items:[]};ended=true;hidden=false;ordered=[];extras=[];choices={};manualSpan={block:0,start:0,end:5,id:'M1',action:'REMOVE',manual:true,reason:'manual',kind:'manual'};renderDocument()");
 ids.manualMore.onclick();
 assert.equal(run('counts.REVIEW'),2);
 assert.equal(run('spans().length'),1);
 await run("decide(ordered[1],'REMOVE')");
 assert.equal(run('counts.REVIEW'),1);assert.equal(run('spans().length'),2);
 await run("decide(ordered[2],'UNDO')");
 assert.equal(run('counts.REVIEW'),0);assert.equal(run('spans().length'),2);
 assert.equal(run("Object.keys(choices).length"),0);
 console.log('PASS — whole phrase review, Persian spelling, surrogate offsets, skipped overlaps, approval and undo');
 completed=true;
 console.log('PASS — empty startup, field modal, cancel, paste, no pre-analysis, explicit start, double start excluded, monotone progress, flying hits, masked value, output draft, changing fields, re-start, visible flight, 100 matches, zero matches, auto-review, reduced motion, close.');
})().catch(e=>{console.error(e);console.error(ids.toast?.textContent);process.exitCode=1})
