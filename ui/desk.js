'use strict';
const $ = s => document.querySelector(s);
const app = $('#app');
const icons = {
  phone:'M5 3h4l2 5-3 2a15 15 0 0 0 6 6l2-3 5 2v4q0 3-4 2C9 19 5 15 3 7Q2 3 5 3Z',
  desk:'M3 14v-3a9 9 0 0 1 18 0v6a4 4 0 0 1-4 4h-4M3 11h4v7H5a2 2 0 0 1-2-2zM21 11h-4v7h3',
  calendar:'M3 5h18v16H3zM7 3v4m10-4v4M3 10h18M7 14h2m3 0h2m3 0h1M7 17h2m3 0h2',
  review:'M12 13V7m0 10v-.1M12 2l10 18H2Z',
  inspect:'M4 4h16v16H4zM8 9l3 3-3 3m5 0h3',
  reset:'M3 5v6h6M4 10a8 8 0 1 1 1 7',
  time:'M12 3a9 9 0 1 1 0 18 9 9 0 1 1 0-18M12 7v5l4 2',
  send:'M3 4l18 8-18 8 3-8zm3 8h14', right:'M4 12h16m-7-7 7 7-7 7',
  check:'M4 12l5 5L20 6',x:'M6 6l12 12M6 18 18 6',keypad:'M6 5h.1m6 0h.1m6 0h.1M6 12h.1m6 0h.1m6 0h.1M6 19h.1m6 0h.1m6 0h.1',
  pin:'M12 22s-8-8-8-12a8 8 0 1 1 16 0c0 4-8 12-8 12ZM12 7a3 3 0 1 1 0 6 3 3 0 1 1 0-6',
  detail:'M5 3h14v18H5zM9 8h6m-6 4h6m-6 4h3',
  decision:'M5 4v10q0 5 5 5h9m-3-3 3 3-3 3M5 12h6a5 5 0 0 0 5-5V3m-3 3 3-3 3 3',
  download:'M12 3v12m-5-5 5 5 5-5M4 16v5h16v-5',
  link:'M14 4h6v6m-9 3 9-9M9 5H4v15h15v-5',
  play:'M7 4l13 8-13 8z',hand:'M3 20v-2q0-4 6-4t6 4v2M9 4a4 4 0 1 1 0 8 4 4 0 1 1 0-8m7 6 2 2 4-5',
  blocked:'M12 3a9 9 0 1 1 0 18 9 9 0 1 1 0-18M6 6l12 12',
  db:'M4 6c0-5 16-5 16 0s-16 5-16 0v12c0 5 16 5 16 0V6M4 12c0 5 16 5 16 0',
};
const icon = n => '<svg class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="'+(n==='keypad'?3.5:1.8)+'" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="'+icons[n]+'"/></svg>';
const mark='<span class="mark"><i></i><i></i><i></i><i></i></span>';
const esc = x => String(x??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
const btn=(id,title,cl='',tip='')=>'<button type="button" data-do="'+id+'" class="'+cl+'" '+(tip?'title="'+tip+'" aria-label="'+tip+'"':'')+'>'+title+'</button>';
const tag=(title,cl='')=>'<span class="tag '+cl+'">'+esc(title)+'</span>';
const pre=x=>'<pre class="code">'+esc(typeof x==='string'?x:JSON.stringify(x,null,2))+'</pre>';
const slot=w=>w?w.slice(0,2)+':00 – '+w.slice(3)+':00':'—';
const compact=w=>w?w.replace('-','–'):'—';
const face=(name,n)=>'<span class="face f'+(n%5)+'">'+name[0]+'</span>';
const json=url=>fetch(url).then(r=>r.json());
let ref,state,book,selected='V01',page='calls',filter='all',tab='schema',trace=0,drawer='',timer,busy=false;
let drafts={};
const draft=()=>drafts[selected]??={key:null,turns:[],faq:[],retry:false,keypad:false,text:''};
const results=()=>Object.values(state.results);
const reviews=()=>results().filter(r=>r.human).sort((a,b)=>(b.priority==='immediate')-(a.priority==='immediate')||a.visit.localeCompare(b.visit));
const jobs=()=>results().filter(r=>['CONFIRMED','MOVED','FILLED'].includes(r.status));
const count=()=>results().filter(r=>r.visit[0]==='V').length;
const pending=()=>ref.bookings.filter(b=>!state.results[b[0]]);
const date=()=>new Date(state.day+'T12:00:00').toLocaleDateString('en-GB',{weekday:'short',day:'numeric',month:'short'});
const isUrgent=r=>r?.priority==='immediate';
const tone=r=>!r?'':isUrgent(r)?'hot':r.human&&r.slot?'hold':r.slot?'good':'blue';
const status=r=>!r?'Queued':({HOLD:'Held',URGENT:'Urgent',RELEASED:'Released',DO_NOT_CALL:'Opt-out',CANCELLED:'Cancelled',CONFIRMED:'Ready',MOVED:'Moved',FILLED:'Standby',WAITING:'Waiting'})[r.status];
const outcome=r=>({resolved:'Visit moved',wrong_key:'Invalid key',no_answer:'No answer',unavailable:'Visit released',unclear:'Clarification needed',urgent:'Urgent handoff',unknown:'No supported answer',opt_out:'Calls blocked',cancel:'Visit cancelled',model_error:'Extraction failed',unconfirmed:'No choice yet'})[r.action]||({CONFIRMED:'Visit confirmed',MOVED:'Visit moved',HOLD:'Original slot held',FILLED:'Standby confirmed'})[r.status]||status(r);
function notice(text){
  clearTimeout(timer);$('#toast').textContent=text;$('#toast').className='show';
  timer=setTimeout(()=>$('#toast').className='',2800);
}
async function post(action,values={}){
  const res=await fetch('/action',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({action,visit:selected,session:state.session,revision:state.revision,...values})});
  const data=await res.json();
  if(!res.ok)throw Error(data.error||'Cannot complete this operation.');
  return data;
}
function shell(){
 const n=reviews().filter(x=>!x.reviewed).length;
 const urgent=reviews().some(x=>isUrgent(x)&&!x.reviewed);
 return '<header><div class="brand">'+mark+'VisitDesk</div><nav>'+
 [['calls','desk','Call desk'],['schedule','calendar','Schedule'],['reviews','hand','Reviews'],['audit','inspect','Run inspector']].map(([id,ic,title])=>btn('page-'+id,icon(ic)+title+(id==='reviews'?'<span class="count '+(urgent?'alert':'')+'">'+n+'</span>':''),page===id?'selected':'')).join('')+
 '</nav><div class="row"><span class="stamp"><i class="pip"></i>Mock calls &nbsp;·&nbsp; '+date()+'</span>'+btn('reset',icon('reset'),'ico','Reset simulation')+'</div></header>';
}
// A procedural waveform in the call header. The phone controls remain usable without audio.
function mesh(){
 return '<canvas class="mesh" width="950" height="280" aria-hidden="true"></canvas>';
}
function wave(ms){
 const el=$('.mesh');
 if(el){
  const ctx=el.getContext('2d'),t=ms*.0025,active=!state.results[selected];
  ctx.clearRect(0,0,950,280);
  const fade=ctx.createLinearGradient(0,0,950,0);
  fade.addColorStop(0,'#36bab9');fade.addColorStop(.46,'#6afad1');fade.addColorStop(.8,'#67e1fa');fade.addColorStop(1,'#67f0c7');
  ctx.strokeStyle=fade;ctx.lineWidth=1.6;
  for(let i=0;i<24;i++){
   ctx.beginPath();ctx.globalAlpha=.21+(.5+.5*Math.cos(i*.27))*.43;
   for(let x=0;x<=950;x+=5){
    let h=x/950,j=i/24,env=Math.sin(Math.PI*h)**2;
    const a=active?(70+22*Math.cos(t*.88)):18;
    const y=151+(j-.5)*52+a*env*(Math.sin(11*h-3*j+t*.6)*.76+Math.cos(21*h+1.5*j+t)*.59+Math.sin(h*33-j*2-t*.83)*.3);
    ctx.lineTo(x,y);
   }ctx.stroke();
  }
 }
 requestAnimationFrame(wave);
}
function queue(){
 return '<aside class="panel queue"><div class="queue-top"><div class="spread"><h2>Call queue</h2>'+tag(count()+' / 10','good')+'</div><div class="progress"><div style="width:'+count()*10+'%"></div></div></div><div class="people">'+
 ref.bookings.map(([v,name,t,w],i)=>{
 const r=state.results[v];
 return btn('pick-'+v,face(name,i)+'<span class="grow"><b>'+name+'</b><small>'+v+' · '+compact(w)+'</small></span>'+tag(r?status(r):selected===v?'Active':'Queued',r?tone(r):selected===v?'good':''),'person '+(selected===v?'selected':''));
 }).join('')+'</div></aside>';
}
function logHtml(log,v,sources=[]){
 return log.map((e,i)=>{
  const u=e.speaker==='customer',s=e.text;
  if(s===null)return '<div class="sys">'+icon('phone')+' &nbsp; Ring timeout · no answer</div>';
  if(e.speaker==='dispatcher')return '<div class="sys">Dispatcher · '+esc(s)+'</div>';
  if(e.speaker==='system')return '<div class="sys">'+esc(s)+'</div>';
  const key=u&&/^\d$/.test(s);
  const source=sources.find(id=>ref.faq?.some(x=>x.id===id&&(x.en===s||x.hi===s)));
  return '<div class="turn '+(u?'user ':'')+(i===log.length-1?'new':'')+'">'+(u?face(book[v][1],Number(v.slice(1))-1):mark)+'<div class="bubble '+(u&&/[ऀ-ॿ]/.test(s)?'hindi':'')+'">'+(key?'Pressed '+esc(s):esc(s))+(source?'<small>✓ &nbsp;Price list &amp; FAQ · '+esc(source)+'</small>':'')+'</div></div>';
 }).join('');
}
function temporary(d){
 if(d.messages)return d.messages;
 const log=[{speaker:'agent',text:ref.menu}];
 if(d.retry)log.push({speaker:'customer',text:d.first},{speaker:'agent',text:"That key isn't valid. "+ref.menu});
 if(d.key){
  log.push({speaker:'customer',text:d.key},{speaker:'agent',text:d.key==='1'?'Thank you for confirming.':"Let's check a different time."},{speaker:'agent',text:ref.ask});
  for(const q of d.faq)log.push({speaker:'customer',text:q.question},{speaker:'agent',text:q.answer});
 }
 return log;
}
function phonePad(){
 return '<div class="phone-pad new">'+['1','2','3','4','5','6','7','8','9','*','0','#'].map((k,i)=>btn('key-'+k,'<b>'+k+'</b>'+(i<3?'<small>'+['Confirm','Cancel','Reschedule'][i]+'</small>':''),i<3?'topkey':'')).join('')+'</div>';
}
function controls(r,d){
 if(r){
  const next=pending()[0];
  return '<div class="spread"><span class="row">'+icon(r.human?'hand':'check')+(r.human?(r.reviewed?'Review acknowledged':'Sent to dispatcher'):'Decision saved')+'</span>'+
  (next?btn('pick-'+next[0],'Next call '+icon('right'),'primary'):btn('page-schedule','Open schedule '+icon('right'),'primary'))+'</div>';
 }
 const example=book[selected],sample=d.key?example[5][d.turns.length]:typeof example[4]==='string'&&example[4].length>1?example[4]:null;
 const keys=['Confirm','Cancel','Reschedule'].map((s,i)=>btn('key-'+(i+1),'<span class="key">'+(i+1)+'</span>'+s,'line')).join('');
 const keypad='<div class="keypad">'+['1','2','3','4','5','6','7','8','9','*','0','#'].map(k=>btn('key-'+k,k,'line')).join('')+'</div>';
 return '<div class="spread"><span class="label">Customer simulator</span>'+
 (d.key?btn('finish',d.asked?'Send to dispatcher':'End call','slim'):btn('silent',icon('phone')+(d.retry?' End after retry':' No answer'),'slim'))+'</div>'+
 (d.retry&&!d.key?d.keypad?keypad:'<div class="keybar">'+keys+btn('keypad',icon('keypad'),'line','Open keypad')+'</div>':'')+
 (d.keypad?btn('keypad','Close keypad','slim'):(sample?btn('example',icon('play')+' Use sample reply','hint'):'')+
 '<form class="entry"><input id="reply" aria-label="Customer reply" maxlength="400" autocomplete="off" placeholder="Type a reply in Hindi or English…" value="'+esc(d.text)+'">'+btn('send',icon('send'),'primary','Send reply')+'</form>');
}
function flow(r,d){
 const hasDetail=r?r.log.some(e=>e.text===ref.ask)||['question','unknown','unconfirmed'].includes(r.action):!!d.key;
 const nodes=[['phone','Calling'],['detail','Detail'],['decision','Decision'],['hand','Human']];
 return '<div class="spread"><h3>Agent path</h3><small>LangGraph</small></div><div class="nodes">'+
 nodes.map(([ic,title],i)=>{
  let cls=r?(i===1&&!hasDetail?'skipped':i===3&&!r.human?'':i===3&&!r.reviewed?'active':'done'):(i===Number(hasDetail)?'active':i===0?'done':'');
  return '<div class="step '+cls+'"><span>'+icon(cls==='done'?'check':ic)+'</span>'+title+'</div>';
 }).join('')+'</div>';
}
function fields(r){
 const details=r?.details||draft().partial;
 return '<div class="spread"><h3>Visit details</h3>'+(details?btn('json','{ } JSON','slim green'):tag(details?'In progress':'Awaiting reply'))+'</div><div class="fields">'+
 [['detail','Appliance problem',details?.problem],['pin','Landmark',details?.landmark],['time','Preferred time',details?.slot?slot(details.slot):null]].map(([ic,label,val])=>'<div class="row"><span class="item">'+icon(ic)+'</span><div class="grow"><small>'+label+'</small><b class="'+(!val?'blank':'')+'">'+esc(val||(r?'Not specified':'—'))+'</b></div></div>').join('')+'</div>';
}
function claims(){
 const map={};
 for(const [v,,t,w] of ref.bookings){
  const r=state.results[v],s=r?r.slot:[t,w];
  if(s)map[s.join('/')]=v;
 }
 for(const x of jobs())map[x.slot.join('/')]=x.visit;
 return map;
}
function decision(r,d){
 if(!r&&d.asked)return '<section class="result"><h3>Waiting for clarification</h3><p>'+esc(d.messages.at(-1).text)+'</p></section>';
 if(!r)return '<section class="result"><h3>'+(d.faq.length?'FAQ match · '+esc(d.faq.at(-1).source):d.retry?'One retry remaining':d.key?'Waiting for details':'Waiting for a response')+'</h3><p>'+(d.faq.length?(d.faq.at(-1).source==='P1'?'Inspection fee only. The total repair price is unknown.':'Answer sourced from the service FAQ.'):d.key?'Confirm the problem, landmark and preferred time.':'The booking stays reserved until the customer responds.')+'</p></section>';
 let html='<section class="result new '+tone(r)+'"><div class="row">'+icon(isUrgent(r)?'review':r.human?'hand':'check')+'<h2>'+esc(outcome(r))+'</h2></div><p>'+esc(r.reason)+'</p>';
 if(r.action==='reschedule'&&r.status==='HOLD'){
  const map=claims();
  html+='<div class="capacity">'+ref.windows.map(w=>{const n=Object.keys(map).filter(k=>k.endsWith(w)).length;return '<div class="'+(n===3?'full':'')+'">'+compact(w)+'<b>'+(n===3?'Full':3-n+' free')+'</b></div>';}).join('')+'</div>';
 }
 if(r.resolution)html+='<p>New window · '+slot(r.slot[1])+'</p>';
 if(r.human)html+=btn('review-'+r.visit,(r.reviewed?'View ticket':'Open review')+' '+icon('right'),'line slim');
 return html+'</section>';
}
function calls(){
 const v=selected,r=state.results[v],d=draft(),[,name,t,w]=book[v];
 return '<div class="layout">'+queue()+'<section class="panel dial"><div class="hero">'+mesh()+
 '<div class="label"><i class="pip '+(r?'end':'')+'"></i>'+(r?'Call complete':d.key?'Collecting details':'Simulated call')+'</div><div><h1>'+name+'</h1><p class="sub">'+ref.techs[r?.slot?.[0]||t]+' &nbsp;·&nbsp; '+slot(r?.slot?.[1]||w)+'</p></div><span class="clock">'+v+' / '+date()+'</span></div>'+
 '<div class="stream" id="messages" aria-live="polite">'+logHtml(r?r.log:temporary(d),v,r?r.sources:d.faq.map(q=>q.source))+(!r&&!d.key&&!d.retry?phonePad():'')+'</div><div class="composer">'+controls(r,d)+'</div></section>'+
 '<aside class="stack scroller"><section class="panel pad" style="flex:none">'+flow(r,d)+'</section><section class="panel pad" style="flex:none">'+fields(r)+'</section>'+decision(r,d)+
 '<div class="grow"></div><div class="spread"><small>'+icon('db')+' &nbsp; '+esc(state.storage)+'</small><small>'+(state.mode==='ollama'?'LangChain · Ollama':'LangChain · Rules')+'</small></div></aside></div>';
}
