// Optional test with Node.js. No package installation. Verifies movement geometry.
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const source=fs.readFileSync(path.join(__dirname,'../persiandeid/studio/spider.js'),'utf8');
const Walker=vm.runInNewContext(source+'\nWalker',{window:{devicePixelRatio:1}});
let draws=0;
const context=new Proxy({
 createLinearGradient(){return {addColorStop(){}}},
 createRadialGradient(){return {addColorStop(){}}},
 lineTo(x,y){assert(Number.isFinite(x)&&Number.isFinite(y));draws++}
},{get:(obj,k)=>obj[k]||(()=>{})});
for(const width of [345,690,960,1540]){
 const height=width<480?368:710;
 const canvas={getBoundingClientRect(){return {width,height}},getContext(){return context}};
 const w=new Walker(canvas);
 assert.equal(w.legs.length,8);
 for(let f=0;f<360;f++){
  const target={x:f%160<80?width*.3:width*.83,y:height*.45,w:90,h:28,found:true};
  w.paint(target,1/60,'REMOVE',.4);
  assert(w.pos[0]>=0&&w.pos[0]<=width&&w.pos[1]>=0&&w.pos[1]<=height);
  for(let leg of w.legs)assert(leg.foot.every(Number.isFinite));
 }
 for(const style of ['laser','specter','drone']){
  w.reset();w.style=style;
  for(let f=0;f<360;f++)w.paint({x:width*.4,y:height*.7,w:100,h:28},1/60,'REMOVE',(f%60)/60);
 }
 w.reset();assert.equal(w.pos,null);
}
assert(draws>20000);
console.log('PersianDeID walker: PASS, four window sizes, four effects, 5760 simulated frames');
