function segments(prefix,options,current){
 return '<div class="segments">'+options.map(([v,name])=>btn(prefix+'-'+v,name,current===v?'selected':'')).join('')+'</div>';
}
function table(headers,rows){
 return '<table class="table"><thead><tr>'+headers.map(s=>'<th>'+s+'</th>').join('')+'</tr></thead><tbody>'+rows.map(row=>'<tr>'+row.map(s=>'<td>'+s+'</td>').join('')+'</tr>').join('')+'</tbody></table>';
}
function schedule(){
 const claimed=claims(),ready=jobs(),held=results().filter(c=>c.human&&c.slot);
 const assigned=ready.filter(c=>c.status==='FILLED');
 const vacant=ref.bookings.filter(([,,t,w])=>!claimed[t+'/'+w]);
 const filled=!!state.results.W01;
 const kpis=[['Booked',10],['Ready',ready.length],['Protected',held.length],['Refilled',assigned.length]];
 let html='<section class="screen"><div class="spread"><div><h1>Tomorrow’s schedule</h1><p class="sub">'+date()+' &nbsp; · &nbsp; India Standard Time &nbsp; · &nbsp; 3 technicians</p></div><div class="row">'+
 (!count()?btn('page-calls',icon('phone')+' Start calls','primary'):pending().length?btn('pick-'+pending()[0][0],'Continue calls '+icon('right'),'primary'):filled?btn('export',icon('download')+' Export routes','primary'):'')+'</div></div>'+
 '<div class="spread"><div class="kpis">'+kpis.map(([s,n])=>'<div class="kpi"><b>'+n+'</b>'+s+'</div>').join('')+'</div>'+segments('filter',[['all','All visits'],['ready','Dispatch only']],filter)+'</div>'+
 '<div class="board"><div class="calendar panel"><div class="time">Technician</div>'+ref.windows.map(w=>'<div class="time">'+slot(w)+'</div>').join('');
 for(const [index,[t,name]] of Object.entries(ref.techs).entries()){
  html+='<div class="tech">'+face(name,index)+'<h3>'+name+'</h3><small>'+ready.filter(r=>r.slot[0]===t).length+' ready</small></div>';
  for(const w of ref.windows){
   const v=claimed[t+'/'+w],r=state.results[v],released=vacant.find(b=>b[2]===t&&b[3]===w);
   const hidden=filter==='ready'&&!ready.some(c=>c.visit===v);
   if(hidden||!v){
    const text=hidden?'—':released?'Released':'Open';
    html+='<div class="cell free '+(released&&!hidden?'released':'')+'"><b>'+text+'</b><small>'+(released&&!hidden?book[released[0]][1]+' · '+released[0]:'')+'</small></div>';
    continue;
   }
   const cl=tone(r), title=book[v][1];
   const sub=r?(r.status==='FILLED'?'Standby':r.status==='CONFIRMED'?'Confirmed':status(r)):'Booked';
   html+=btn((v[0]==='W'?'inspect-':'pick-')+v,'<small>'+v+'</small><b>'+title+'</b><small>'+sub+'</small><span class="flag">'+icon(cl==='good'?'check':cl==='hot'?'review':cl==='hold'?'hand':'time')+'</span>','cell '+cl);
  }
 }
 html+='</div><aside class="panel pad wait"><div class="spread"><h2>Standby</h2>'+tag((4-assigned.length)+' waiting')+'</div><p class="sub">Pre-approved time windows</p><div class="grow">'+
 ref.standby.map(([v,name,windows],i)=>{
 const r=state.results[v];
 return '<div class="stand" data-stand="'+v+'">'+face(name,i+1)+'<div class="grow"><b>'+name+'</b><small>'+(r?.slot?ref.techs[r.slot[0]]+' · '+compact(r.slot[1]):windows.map(compact).join(' or '))+'</small></div>'+tag(r?.slot?'Placed':v,r?.slot?'good':'')+'</div>';
 }).join('')+'</div>'+
 (filled?'<div class="result good"><h3>'+icon('check')+' '+assigned.length+' slots refilled</h3><p>Each visit has a unique technician and time.</p></div>':
 count()===10?btn('fill',icon('decision')+' Fill released slots','primary wide'):'<p class="sub">Finish all ten calls to assign released slots.</p>')+
 '</aside></div><div class="spread"><div class="row">'+tag('Booked')+tag('Protected hold','hold')+tag('Urgent','hot')+tag('Dispatchable','good')+'</div><small>'+(filter==='ready'?'Showing assigned jobs only':'Select a booking to inspect the call')+'</small></div></section>';
 return html;
}
function reviewList(){
 return '<section class="screen"><div class="spread"><div><h1>Human review</h1><p class="sub">Urgent cases first · acknowledgement keeps the booking decision intact.</p></div>'+
 tag(reviews().filter(c=>!c.reviewed).length+' open','hold')+'</div><div class="panel scroller grow">'+
 (reviews().length?table(['Visit','Customer','Priority','Decision','Reason',''],reviews().map(r=>[r.visit,'<b>'+book[r.visit][1]+'</b>',tag(r.reviewed?'Seen':isUrgent(r)?'Immediate':'Normal',r.reviewed?'good':isUrgent(r)?'hot':''),tag(status(r),tone(r)),esc(r.reason),btn('review-'+r.visit,'Open '+icon('right'),'green slim')])):'<div class="pad">There are no pending cases. '+btn('page-calls','Go to call desk','line')+'</div>')+'</div></section>';
}
function audit(){
 const db=ref.run.database,doc=db.document;
 const nav=segments('tab',[['schema','Schema'],['sql','PostgreSQL'],['mongo','MongoDB'],['traces','LangSmith']],tab);
 let html='<section class="screen inspector"><div class="spread"><div><h1>Run inspector</h1><p class="sub">Saved run · '+ref.run.day+' · Qwen 2.5 3B · '+ref.run.batch.slice(0,8)+'</p></div>'+nav+'</div>';
 const box=(title,content,badge='')=>'<div class="panel pad stack"><div class="spread"><h2>'+title+'</h2>'+badge+'</div><div class="grow scroller">'+content+'</div></div>';
 if(tab==='schema'){
  const tables=ref.schema.split('CREATE TABLE IF NOT EXISTS ').slice(1).map(x=>x.split(' (')[0]);
  html+='<div class="inspect">'+box('PostgreSQL tables',table(['Table','Role'],tables.map((t,i)=>[t,['Consent & names','Technician roster','Booking state','Standby preferences','Run identity','Every customer event','Slot reservations','Audit delivery'][i]])))+
  '<div class="stack">'+box('Slot protection',pre('CREATE TABLE IF NOT EXISTS schedule ('+ref.schema.split('schedule (')[1].split(');')[0]+');')+'<hr><h3>One job per technician per window</h3><p class="sub">The primary key also protects held reservations. A second constraint prevents the same visit appearing twice.</p>')+
  '<div class="result good"><h3>'+icon('check')+' Duplicate slot rejected</h3><p>Integration test · PostgreSQL UniqueViolation</p></div></div></div>';
 }else if(tab==='sql'){
  html+='<div class="panel pad stack"><div class="spread"><h2>Dispatchable visits by technician</h2>'+tag('db/schedule.sql')+'</div>'+pre(ref.sql.trim())+'</div><div class="panel scroller">'+table(['Technician','Window','Visit','Customer','Result'],db.schedule.map(x=>[x.technician,slot(x.slot),x.visit,x.customer,tag(x.status,'good')]))+'</div><div class="spread"><small>Saved query result · 3 rows</small>'+btn('responses','Show '+db.responses.length+' customer events '+icon('right'),'line')+'</div>';
 }else if(tab==='mongo'){
  const sample={visit:doc.visit,transcript:doc.transcript.slice(-2),extracted:doc.extracted,decision:{human:doc.decision.human,priority:doc.decision.priority,reason:doc.decision.reason}};
  html+='<div class="inspect">'+box('Saved document · V06',pre(sample),btn('document','Full JSON','line slim'))+
  box('Find human handoffs',pre(ref.mongo.trim())+'<hr>'+table(['Visit','Customer','Priority'],db.handoffs.map(x=>[x.visit,book[x.visit][1],tag(x.decision.priority,x.decision.priority==='immediate'?'hot':'')])),tag(db.handoffs.length+' matches','good'))+'</div>';
 }else{
  const t=ref.traces[trace];
  html+='<div class="inspect">'+box('Trace explorer',t.spans.map(s=>'<div class="trace" style="padding-left:'+(6+s.level*17)+'px">'+tag(s.type,s.error?'hot':s.type==='llm'?'blue':'')+'<b>'+esc(s.name)+'</b><span class="bar" style="background:'+(s.error?'#ffb7af':'')+'"></span></div>').join(''),tag(t.spans.length+' spans'))+
  '<div class="panel pad stack">'+segments('trace',[[0,'Success'],[1,'Failed event']],trace)+'<small style="overflow-wrap:anywhere">'+t.id+'</small><div class="result '+(trace?'hot':'good')+'"><h2>'+(trace?'Invalid webhook payload':'V09 confirmed · Hindi')+'</h2><p>'+esc(trace?t.spans[0].error:'Price-list retrieval and bilingual extraction completed.')+'</p></div>'+
  pre(trace?{key:{digit:'1'}}:ref.run.cases[8].details)+'<p class="sub">'+(trace?'The calling node expects a digit as text or a null response. This test passed an object. The graph stopped before assigning a technician.':'The detail agent used LangChain structured output and FAQ source P1. The decision agent kept the requested morning window.')+'</p>'+
  '<a class="link" href="'+esc(ref.links[trace])+'" target="_blank" rel="noopener">Open shared trace '+icon('link')+'</a></div></div>';
 }
 return html+'</section>';
}
function overlay(){
 let title='',body='';
 if(drawer==='reset'){
  title='Reset this simulation?';body='<p>Clear these local calls, holds and acknowledgements. The original saved run stays available.</p>'+btn('confirmreset','Reset session','primary');
 }else if(drawer==='json'){
  title='Structured details';body='<div class="sub">LangChain · validated extraction</div>'+pre(state.results[selected].details);
 }else if(drawer==='responses'){
  title='Saved customer events';body=table(['ID','Kind','Input'],ref.run.database.responses.map(e=>[e.visit_id,e.kind,esc(e.response??'null')]));
 }else if(drawer==='document'){
  title='MongoDB · V06';body=pre(ref.run.database.document);
 }else{
  const r=state.results[drawer];
  title=book[drawer][1]+' · '+drawer;
  body='<div class="result '+tone(r)+'"><h2>'+outcome(r)+'</h2><p>'+esc(r.reason)+'</p></div>';
  if(r.human){
   body+='<div class="spread"><b>Dispatcher ticket</b>'+tag(r.reviewed?'Acknowledged':isUrgent(r)?'Immediate':'Normal',r.reviewed?'good':isUrgent(r)?'hot':'')+'</div>';
   body+=r.reviewed?'<p class="sub">Thread resumed. Booking decision unchanged.</p>':btn('ack-'+drawer,icon('check')+' Acknowledge & resume','primary');
  }
  if(r.reviewed&&r.action==='reschedule'&&r.status==='HOLD'){
   const choices=state.offers[drawer]||[];
   body+='<section class="offer"><h3>Agree a new time</h3>'+
      (choices.length?'<label for="offer">Available windows</label><select id="offer"><option value="">Select a time</option>'+
       choices.map(w=>'<option value="'+w+'">'+slot(w)+'</option>').join('')+'</select>'+
       '<label class="consent"><input id="consent" type="checkbox"> Customer accepted this window</label>'+
       btn('move-'+drawer,'Recheck availability & move','primary wide'):
       '<p>No offered windows remain. The original booking stays protected.</p>')+'</section>';
  }
  if(r.log.length)body+='<h3>Conversation</h3><div class="stream">'+logHtml(r.log,drawer,r.sources)+'</div>';
  else body+=pre(r.details);
 }
 return '<div class="layer"><aside class="drawer stack" role="dialog" aria-label="'+esc(title)+'"><div class="spread"><h2>'+esc(title)+'</h2>'+btn('close',icon('x'),'ico','Close')+'</div>'+body+'</aside></div>';
}
function render(){
 app.innerHTML=shell()+'<main>'+({calls,schedule,reviews:reviewList,audit}[page])()+'</main>'+(drawer?overlay():'');
 const msgs=$('#messages');
 if(msgs){
  if(msgs.children.length>7)msgs.classList.add('dense');
  msgs.scrollTop=msgs.scrollHeight;
 }
}
async function send(value){
 state=await post('turn',{value});
 drafts=structuredClone(state.drafts);
}
function exportRoutes(){
 const lines=['Technician,Date,Slot,Visit,Customer',...jobs().sort((a,b)=>a.slot.join('/').localeCompare(b.slot.join('/'))).map(r=>[ref.techs[r.slot[0]],state.day,slot(r.slot[1]).replace('–','-'),r.visit,book[r.visit][1]].join(','))];
 const a=document.createElement('a');
 a.href=URL.createObjectURL(new Blob([lines.join('\r\n')],{type:'text/csv'}));
 a.download='visitdesk-'+state.day+'.csv';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),5000);
 notice('Exported '+jobs().length+' dispatchable visits');
}
// Brief dual-tone keypad feedback. Never places a call.
let audioContext;
function touchTone(key){
 if(!window.AudioContext)return;
 const i='123456789*0#'.indexOf(key);
 if(i<0)return;
 audioContext??=new AudioContext();
 const ctx=audioContext;
 const now=ctx.currentTime;
 for(const f of [[697,770,852,941][Math.floor(i/3)],[1209,1336,1477][i%3]]){
  const osc=ctx.createOscillator(),gain=ctx.createGain();
  osc.frequency.value=f;
  gain.gain.setValueAtTime(0,now);
  gain.gain.linearRampToValueAtTime(.035,now+.007);
  gain.gain.linearRampToValueAtTime(0,now+.14);
  osc.connect(gain).connect(ctx.destination);
  osc.start(now);osc.stop(now+.15);
 }
}
async function action(id){
 if(busy)return;
 const [op,v]=id.split('-');
 busy=true;app.classList.add('busy');
 const wait=setTimeout(()=>notice('Processing the customer reply…'),550);
 try{
 const d=draft();
 switch(op){
 case 'page':page=v;drawer='';break;
 case 'pick':page='calls';selected=v;drawer='';break;
 case 'keypad':d.keypad=!d.keypad;break;
 case 'key':touchTone(v);await send(v);break;
 case 'silent':await send(null);break;
 case 'finish':await send(null);break;
 case 'move':{
   const choice=$('#offer').value;
   const consent=$('#consent').checked;
   if(!choice||!consent){notice('Choose a time and record customer consent.');return;}
   state=await post('move',{visit:v,slot:choice,consent});
   selected=v;drawer='';page='schedule';filter='all';
   notice('Visit moved · '+slot(choice)+' · previous window released');
   break;
 }
 case 'example':{
  const row=book[selected];
  d.text=d.key?row[5][d.turns.length]:row[4];
  $('#reply').value=d.text;$('#reply').focus();return;
 }
 case 'send':{
  const text=$('#reply').value.trim();
  if(!text){notice('Enter a customer reply first.');return;}
  await send(text);break;
 }
 case 'review':case 'inspect':drawer=v;break;
 case 'ack':state=await post('ack',{visit:v});notice('Acknowledged · booking decision unchanged');break;
 case 'json':case 'reset':case 'document':case 'responses':drawer=op;break;
 case 'confirmreset':state=await post('reset');selected='V01';drafts={};filter='all';page='calls';drawer='';break;
 case 'close':drawer='';break;
 case 'filter':filter=v;break;
 case 'tab':tab=v;break;
 case 'trace':trace=Number(v);break;
 case 'export':exportRoutes();return;
 case 'fill':{
  const starts={};
  document.querySelectorAll('[data-stand]').forEach(e=>starts[e.dataset.stand]=e.getBoundingClientRect());
  state=await post('fill');filter='all';render();
  jobs().filter(r=>r.status==='FILLED').forEach((r,i)=>{
    const el=$('[data-do="inspect-'+r.visit+'"]'),to=el.getBoundingClientRect(),from=starts[r.visit];
    el.style.zIndex='2';
    el.animate([{transform:'translate('+(from.x-to.x)+'px,'+(from.y-to.y)+'px) scale(.72)',opacity:0},{opacity:1,offset:.24},{transform:'none',opacity:1}],{duration:790,delay:i*440,fill:'backwards',easing:'cubic-bezier(.22,.77,.19,1)'});
  });
  return;
 }
 }
 render();
 }catch(err){notice(err.message);}
 finally{
  clearTimeout(wait);
  if($('#toast').textContent.startsWith('Processing'))$('#toast').className='';
  app.classList.remove('busy');busy=false;
 }
}
app.addEventListener('click',e=>{
 const el=e.target.closest('button[data-do]');
 if(el)action(el.dataset.do);
 if(e.target.classList.contains('layer'))action('close');
});
app.addEventListener('change',e=>{if(e.target.id==='offer')$('#consent').checked=false});
app.addEventListener('input',e=>{if(e.target.id==='reply')draft().text=e.target.value;});
app.addEventListener('submit',e=>{e.preventDefault();action('send');});
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&drawer)action('close');});
async function start(){
 [ref,state]=await Promise.all([json('/reference'),json('/state')]);
 book=Object.fromEntries([...ref.bookings,...ref.standby].map(r=>[r[0],r]));
 drafts=structuredClone(state.drafts);
 selected=Object.keys(drafts)[0]||pending()[0]?.[0]||'V01';
 render();requestAnimationFrame(wave);
}
start().catch(()=>{app.textContent='Start python -m dispatch.web and open http://127.0.0.1:8765 in your browser.';});
