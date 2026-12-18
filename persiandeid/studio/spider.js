/* Procedural top view. Two alternating tetrapods, planted toes and three
   articulated sections per leg. Positions are measured in stage CSS pixels. */
class Walker {
  constructor(canvas) {
    this.canvas=canvas;
    this.ctx=canvas.getContext('2d');
    this.legs=[];
    for(let side of [-1,1]) for(let i=0;i<4;i++){
      this.legs.push({side,i,group:(i+(side>0?1:0))%2,foot:null,step:null});
    }
    this.resize(); this.reset();
  }
  resize(){
    const r=this.canvas.getBoundingClientRect(), d=Math.min(2,window.devicePixelRatio||1);
    if(!r.width||!r.height) return;
    this.w=r.width;this.h=r.height;
    this.canvas.width=Math.round(this.w*d);this.canvas.height=Math.round(this.h*d);
    this.ctx.setTransform(d,0,0,d,0,0);
    this.scale=Math.max(.56,Math.min(1.38,this.w/855,this.h/532));
  }
  reset(){
    this.a=-.28;this.pos=null;this.walk=0;this.t=0;
    for(let l of this.legs){l.foot=null;l.step=null}
    this.clear();
  }
  clear(){this.ctx.clearRect(0,0,this.w,this.h)}
  alternate(x,y,target,t,s,grab,side,mode){
    const c=this.ctx, hot=mode==='REMOVE', color=hot?'#ff846e':'#8cffe3';
    const {x:tx,y:ty}=target,w=Math.max(22,Math.min(target.w||44,this.w-14)),h=target.h||26;
    function line(a,b,u,v,ink,width=1){
      c.strokeStyle=ink;c.lineWidth=width;c.beginPath();c.moveTo(a,b);c.lineTo(u,v);c.stroke()
    }
    function circle(a,b,r,fill,border){
      c.beginPath();c.arc(a,b,r,0,Math.PI*2);
      if(fill){c.fillStyle=fill;c.fill()}
      if(border){c.strokeStyle=border;c.lineWidth=1.5;c.stroke()}
    }
    c.save();c.lineCap='round';c.lineJoin='round';
    const scan=tx+w*(.5-grab),top=ty-h/2,bot=ty+h/2;
    if(this.style==='laser'){
      const shine=c.createLinearGradient(scan,ty,scan+w*.4,ty);
      shine.addColorStop(0,'#52ffb44d');shine.addColorStop(1,'#52ffb400');
      c.fillStyle=shine;c.fillRect(scan,top,w*grab, h);
      c.shadowColor='#45ffbe';c.shadowBlur=9;
      line(scan,top-5,scan,bot+5,'#8effd0',2.3);
      for(const k of [-1,1]){
        const edge=tx+k*(w/2+5);
        for(const z of [top-3,bot+3]){
          line(edge,z,edge-k*7,z,'#62fbc2',1.8);
          line(edge,z,edge,z+(z<ty?6:-6),'#62fbc2',1.8);
        }
      }
      for(let j=0;j<14;j++){
        const f=(t*1.65+j*.61)%1;
        c.globalAlpha=1-f;
        circle(scan+f*(12+j*2),ty+Math.sin(j*82)*f*26,1.3,'#caffea');
      }
      c.restore();return
    }
    const bob=Math.cos(t*4.5)*5*s;
    c.beginPath();c.moveTo(x,y+bob);c.lineTo(tx-w*.48,bot);c.lineTo(tx+w*.48,bot);c.closePath();
    c.fillStyle=this.style==='specter'?'#99b3ff17':'#61ffda17';c.fill();
    line(x,y+bob,scan,ty,color,1);
    circle(scan,ty,2+Math.sin(t*7),color);
    c.translate(x,y+bob);c.scale(s,s);
    if(this.style==='specter'){
      c.rotate(Math.sin(t*3)*.10);
      c.shadowColor='#91aeff88';c.shadowBlur=18;
      const body=c.createLinearGradient(0,-29,0,28);
      body.addColorStop(0,'#ffffff');body.addColorStop(.54,'#dbe1ff');body.addColorStop(1,'#7d92ffb5');
      c.beginPath();c.moveTo(-25,22);c.lineTo(-25,-5);c.bezierCurveTo(-25,-39,25,-39,25,-5);
      c.lineTo(25,22);
      for(let j=0;j<4;j++){
        const a=25-j*12.5;
        c.quadraticCurveTo(a-6,22+(j%2?1:-1)*12+4*Math.sin(t*7+j),a-12.5,22)
      }
      c.closePath();c.fillStyle=body;c.fill();c.strokeStyle='#c9dbff';c.lineWidth=1.4;c.stroke();
      c.shadowBlur=0;
      for(let k of [-1,1]){
        const a=k*9-side*4;
        c.save();c.translate(a,-6);c.scale(1,Math.sin(t*3)>.98 ? .2 : 1.55);
        circle(0,0,4.4,'#1c2547');circle(-1,-1,1.3,'#fff');c.restore();
      }
      c.beginPath();c.arc(-side*4,4,4,0,Math.PI);c.strokeStyle='#354586';c.stroke();
    }else{
      c.rotate(Math.sin(t*3)*.11);
      for(let a of [-1,1])for(let b of [-1,1]){
        const dx=31*a,dy=21*b;
        line(0,0,dx,dy,'#415362',7);line(0,0,dx,dy,'#a8c9cd',1);
        circle(dx,dy,15,'#15222be6','#638894');
        c.save();c.translate(dx,dy);c.rotate(t*22*a*b);
        for(let i=0;i<3;i++){c.rotate(2*Math.PI/3);line(0,0,12,0,'#a9ffed',3)}
        circle(0,0,3,'#fff');c.restore();
      }
      circle(0,0,17,'#16232b','#e2f5ff');circle(0,0,11,'#081219','#78efd2');
      c.shadowColor=color;c.shadowBlur=8;circle(-side*3,2,5,color);circle(-side*3-1,0,1.5,'white');
    }
    c.restore()
  }
  paint(target,dt,mode,grab,visible=true){
    const c=this.ctx, s=this.scale, red='#ff5345', mint='#95ffeb';
    const limit=(v,lo,hi)=>Math.max(lo,Math.min(v,hi));
    const mix=(p,q,r)=>p+(q-p)*r;
    this.clear();
    if(!visible||!target)return;
    const tx=target.x,ty=target.y;
    this.t+=dt;
    let t=this.t;
    // Approach from the open side of the line, keeping the matched word readable.
    const margin=104*s, side=tx>this.w*.34?-1:1;
    const gx=limit(tx+side*(Math.min(90,target.w/2)+s*(85+18*Math.cos(t*1.4))),margin,this.w-margin);
    const gy=limit(ty+(ty<this.h*.48?53:-54)*s+Math.sin(t*1.48)*17*s,margin,this.h-margin);
    if(!this.pos)this.pos=[limit(gx-108*s,margin,this.w-margin),limit(gy+74*s,margin,this.h-margin)];
    const ox=this.pos[0],oy=this.pos[1],dist=Math.hypot(gx-ox,gy-oy);
    const gain=Math.min(1-Math.exp(-dt*5.7),dt*565*s/Math.max(.01,dist));
    const px=mix(ox,gx,gain),py=mix(oy,gy,gain);
    this.pos=[px,py];
    if(['specter','laser','drone'].includes(this.style))return this.alternate(px,py,target,t,s,grab,side,mode);
    const speed=Math.hypot(px-ox,py-oy)/Math.max(dt,.001)/s;
    const tilt=limit((gx-ox)*.004,-.45,.45)+Math.sin(t*1.45)*.23+side*.14;
    this.a=mix(this.a,tilt,1-Math.exp(-dt*4.4));
    this.walk+=dt*(.96+Math.min(speed/112,3.5));
    const bob=Math.sin(this.walk*Math.PI*2)*1.05*s;
    const x=px,y=py+bob,co=Math.cos(this.a),si=Math.sin(this.a);
    const loc=(a,b)=>[x+s*(a*co-b*si),y+s*(a*si+b*co)];
    const poly=(pts,color,width,fill,loop=false)=>{
      c.beginPath();c.moveTo(...pts[0]);for(let i=1;i<pts.length;i++)c.lineTo(...pts[i]);
      if(loop)c.closePath();
      if(fill){c.fillStyle=fill;c.fill()}
      if(width){c.strokeStyle=color;c.lineWidth=width;c.stroke()}
    };
    const dot=(p,r,color)=>{c.beginPath();c.arc(p[0],p[1],r,0,Math.PI*2);c.fillStyle=color;c.fill()};
    c.save();c.lineCap='round';c.lineJoin='round';
    const tone=mode==='REMOVE'?red:mint;
    const halo=c.createRadialGradient(x,y,2*s,x,y,118*s);
    halo.addColorStop(0,'rgba(110,18,18,.34)');halo.addColorStop(.38,'rgba(61,12,16,.16)');halo.addColorStop(1,'rgba(12,3,4,0)');
    c.fillStyle=halo;c.fillRect(x-120*s,y-120*s,240*s,240*s);
    if(target.found&&tx>0&&tx<this.w&&ty>1&&ty<this.h){
      const ax=tx+(px<tx?-1:1)*(target.w/2+3),ay=ty;
      const rayFrom=loc(0,-9);
      c.shadowColor=tone;c.shadowBlur=4;c.globalAlpha=.46+grab*.48;
      poly([rayFrom,[ax,ay]],tone,1.05*s);
      let f=(t*1.9)%1;
      dot([mix(rayFrom[0],ax,f),mix(rayFrom[1],ay,f)],2*s,'#fff8e7');
      for(let u of [-1,1])for(let v of [-1,1]){
        const bx=tx+(target.w/2+9)*u,by=ty+(target.h/2+6)*v;
        poly([[bx-u*6,by],[bx,by],[bx,by-v*6]],tone,1.2);
      }
      c.globalAlpha=1;c.shadowBlur=0;
    }
    const paths=[];
    for(const leg of this.legs){
      const {i,side:d,group}=leg;
      const footBase=[[53,-91],[101,-39],[103,44],[55,99]][i];
      let desired=loc(footBase[0]*d+4.6*Math.sin(t*3+i*5),footBase[1]+4*Math.cos(t*2+i*2));
      const across=limit((px-ox)/Math.max(.001,dt)*.069,-27*s,27*s);
      const along=limit((py-oy)/Math.max(.001,dt)*.069,-27*s,27*s);
      desired[0]+=across;desired[1]+=along;
      if(!leg.foot)leg.foot=desired;
      const stride=this.walk+group*.5+i*.036, ph=stride%1;
      const gap=Math.hypot(desired[0]-leg.foot[0],desired[1]-leg.foot[1]);
      if(!leg.step&&((ph<.42&&gap>5*s)||gap>56*s)){
        leg.step={from:leg.foot,to:desired,start:stride};
      }
      let lift=0;
      if(leg.step){
        const {from,to,start}=leg.step;
        let q=limit((stride-start)/.44,0,1);lift=Math.sin(Math.PI*q);
        const h=q*q*(3-2*q);
        leg.foot=[mix(from[0],to[0],h)-lift*d*8*s,mix(from[1],to[1],h)-lift*9*s];
        if(q===1)leg.step=null;
      }
      const a=loc(d*4.7,[-9,-4,1,6][i]);
      const b=leg.foot,dx=b[0]-a[0],dy=b[1]-a[1],len=Math.max(1,Math.hypot(dx,dy));
      const bend=-d;
      const normal=[-dy/len*bend,dx/len*bend];
      const arc=(15+6*Math.sin(this.walk*2*Math.PI+i+group*3)+8*lift)*s;
      const j1=[a[0]+dx*.37+normal[0]*arc,a[1]+dy*.37+normal[1]*arc];
      const j2=[a[0]+dx*.73+normal[0]*arc*.92,a[1]+dy*.73+normal[1]*arc*.92];
      paths.push({a,b,j1,j2,lift});
    }
    for(const {a,b,j1,j2} of paths){
      poly([a,j1,j2,b],'rgba(26,4,4,.9)',4.1*s);
      c.shadowBlur=6*s;c.shadowColor='rgba(255,44,28,.9)';
      poly([a,j1],red,2.15*s);
      poly([j1,j2],'#ff604c',1.73*s);
      poly([j2,b],'#ff675a',1.46*s);
      c.shadowBlur=0;
    }
    for(const {j1,j2,b,lift} of paths){
      for(const p of [j1,j2,b]){
        dot(p,2.55*s,'#361512');dot(p,1.75*s,p===b?mint:'#ffdbce');
      }
      if(lift>.2)dot(b,(2.1+lift)*s,'#dafffc99');
    }
    c.save();c.translate(x,y);c.rotate(this.a);c.scale(s,s);
    c.shadowColor=red;c.shadowBlur=8*s;
    poly([[-5,-3],[-7,6],[0,20],[7,6],[5,-3]],red,1.65,'#300d0a',true);
    poly([[-5,-3],[0,12],[5,-3]],'#fe4d3c',1,'#ad261c',true);
    poly([[-6,-5],[-5,-12],[0,-16],[5,-12],[6,-5],[0,0]],'#ff7058',1.55,'#190c0b',true);
    dot([0,-8],2.55,'#ff684f');dot([0,-8],1.05,'#fff4df');
    for(let d of [-1,1])poly([[d*4,-12],[d*6,-18],[d*2.7,-21]],'#ff5846',1.5);
    c.restore();c.restore();
  }
}
