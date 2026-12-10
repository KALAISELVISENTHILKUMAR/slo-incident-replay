'use strict';
const el=id=>document.getElementById(id);
const csv=el('csv'),msg=el('message'),download=el('export'),file=el('file');
let result=null,revision=0;
const fmt=n=>new Intl.NumberFormat(undefined,{maximumFractionDigits:2}).format(n);
function blank(text='No analysis yet.'){
  result=null;download.disabled=true;
  ['active','used','errors'].forEach(id=>{el(id).textContent='—';});
  el('detail').textContent='';el('lim').textContent='';
  el('state').textContent='Run the analyzer to see the final state.';el('state').className='help';
  const r=el('events').replaceChildren();const row=el('events').insertRow(); const td=row.insertCell();td.colSpan=5;td.textContent=text;
}
function notice(text,cls='help'){msg.textContent=text;msg.className=cls;}
function analyze(){
  blank();
  try{
    result=SloReplay.replay(csv.value,el('target').valueAsNumber/100,el('budget').valueAsNumber);
    const {budget,events,active,last_minute}=result;
    const names=Object.entries(active);
    el('state').textContent=names.length?'Unresolved alerts at final observation':budget.requests?'No active alerts at final observation':'No traffic in final budget window';
    el('state').className=names.length?'bad':budget.requests?'ok':'help';
    el('active').textContent=String(names.length);
    el('used').textContent=budget.consumed_fraction===null?'Unknown':fmt(100*budget.consumed_fraction)+'%';
    el('errors').textContent=fmt(budget.errors);
    el('detail').textContent='Minute '+fmt(last_minute)+' · '+fmt(budget.requests)+' requests · '+fmt(budget.allowed_errors)+' errors allowed'+(names.length?' · '+names.map(([n,m])=>n+' active since '+fmt(m)).join(', '):'');
    const body=el('events');body.replaceChildren();
    if(!events.length){const c=body.insertRow().insertCell();c.colSpan=5;c.textContent='No alert transitions.';}
    for(const e of events.slice(-500)){
      const row=body.insertRow();[fmt(e.minute),e.rule,e.state,fmt(e.short_burn)+'×',fmt(e.long_burn)+'×'].forEach((s,i)=>{const td=row.insertCell();td.textContent=s;if(i===2)td.className=e.state==='firing'?'bad':'ok';});
    }
    if(events.length>500)el('lim').textContent='Showing the latest 500 transitions. JSON contains the full timeline.';
    download.disabled=false;
    notice('Analysis complete. '+events.length+' alert transition'+(events.length===1?'.':'s.'));
  }catch(e){blank('Analysis unavailable for this input.');notice(e.message,'bad');}
}
el('run').addEventListener('click',analyze);
for(const input of [csv,el('target'),el('budget')])input.addEventListener('input',()=>{if(input===csv){revision++;file.value='';}blank();notice('Input changed. Analyze again.');});
file.addEventListener('change',async()=>{
  const rev=++revision, selected=file.files[0];
  blank();if(!selected)return;
  csv.value='';
  if(selected.size>2000000){file.value='';notice('Choose a CSV file no larger than 2 MB.','bad');return;}
  notice('Reading CSV locally…');
  try{const next=await selected.text();if(rev!==revision)return;csv.value=next;analyze();}
  catch{if(rev===revision)notice('Could not read this file. Try pasting the CSV.','bad');}
});
el('sample').addEventListener('click',()=>{
  revision++;file.value='';el('target').value='99';el('budget').value='60';
  csv.value='minute,requests,errors\n'+Array.from({length:60},(_,i)=>[i,200,i>=20&&i<30?50:1].join(',')).join('\n');
  analyze();
});
el('clear').addEventListener('click',()=>{revision++;file.value='';csv.value='';blank();notice('Input cleared.');csv.focus();});
download.addEventListener('click',()=>{
  if(!result)return;const url=URL.createObjectURL(new Blob([JSON.stringify(result,null,2)+'\n'],{type:'application/json'}));
  const a=document.createElement('a');a.href=url;a.download='slo-replay-report.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
});
