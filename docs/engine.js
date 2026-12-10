(function(){
'use strict';
const RULES=[['fast',3,10,8],['slow',10,30,3]];
function parse(text){
  if(text.length>2000000)throw Error('CSV is too large (2 million characters maximum).');
  const rows=[];let row=[],field='',mode=0,line=1,start=1;
  const endField=()=>{row.push(field);field='';mode=0;};
  const endRow=()=>{endField();if(row.length!==1||row[0]!=='')rows.push([row,start]);row=[];start=line+1;};
  for(let i=0;i<text.length;i++){
    let c=text[i];
    if(c==='\r'){if(text[i+1]==='\n')i++;c='\n';}
    if(mode===1){
      if(c==='"'){if(text[i+1]==='"'){field+='"';i++;}else mode=2;}
      else{field+=c;if(c==='\n')line++;}
    }else if(c===','){endField();}
    else if(c==='\n'){endRow();line++;}
    else if(c==='"'&&mode===0&&field===''){mode=1;}
    else if(c==='"'||mode===2)throw Error('Invalid CSV quoting at line '+line+'.');
    else field+=c;
  }
  if(mode===1)throw Error('Unclosed quote at line '+start+'.');
  if(field||row.length||mode===2)endRow();
  if(JSON.stringify(rows.shift()?.[0])!==JSON.stringify(['minute','requests','errors']))throw Error('Use the exact header: minute,requests,errors.');
  if(!rows.length)throw Error('Add at least one observation.');
  if(rows.length>50000)throw Error('Use at most 50,000 observations.');
  let prev=-1;
  return rows.map(([cells,number])=>{
    if(cells.length!==3||cells.some(x=>!/^[-+]?[0-9]+$/.test(x.trim())))throw Error('Line '+number+': enter three integer fields.');
    const p=cells.map(Number);
    if(p.some(v=>!Number.isSafeInteger(v)||v<0)||p[1]>1e9||p[2]>p[1])throw Error('Line '+number+': use nonnegative counts up to 1 billion, with errors no higher than requests.');
    if(p[0]<=prev)throw Error('Line '+number+': minutes must strictly increase.');
    prev=p[0]; return p;
  });
}
function replay(csv,target=.99,budgetMin=60){
  if(!Number.isFinite(target)||target<=0||target>=1)throw Error('SLO target must be between 0% and 100%, exclusive.');
  if(!Number.isSafeInteger(budgetMin)||budgetMin<1||budgetMin>43200)throw Error('Budget window must be 1–43,200 whole minutes.');
  const points=parse(csv), active={},events=[];
  const win=new Map([...new Set([budgetMin,3,10,30])].map(n=>[n,{head:0,requests:0,errors:0}]));
  const allowedRate=1-target,round=x=>Number(x.toFixed(8));
  for(let i=0;i<points.length;i++){
    const [minute,requests,errors]=points[i];
    for(const [n,w] of win){
      while(w.head<i&&points[w.head][0]<=minute-n){w.requests-=points[w.head][1];w.errors-=points[w.head++][2];}
      w.requests+=requests;w.errors+=errors;
    }
    for(const [name,short,long,threshold] of RULES){
      const s=win.get(short),l=win.get(long);
      if(Math.min(s.requests,l.requests)<100)continue;
      const sb=s.errors/s.requests/allowedRate,lb=l.errors/l.requests/allowedRate;
      const firing=Math.min(sb,lb)>=threshold-1e-12;
      if(firing===Object.hasOwn(active,name))continue;
      if(firing)active[name]=minute;else delete active[name];
      events.push({minute,rule:name,state:firing?'firing':'resolved',short_burn:round(sb),long_burn:round(lb)});
    }
  }
  const b=win.get(budgetMin),a=b.requests*allowedRate;
  return {last_minute:points.at(-1)[0],target,budget_minutes:budgetMin,budget:{requests:b.requests,errors:b.errors,allowed_errors:round(a),remaining_errors:round(a-b.errors),consumed_fraction:a?round(b.errors/a):null},events,active};
}
if(typeof module!=='undefined')module.exports={replay,parse};
else globalThis.SloReplay={replay};
})();