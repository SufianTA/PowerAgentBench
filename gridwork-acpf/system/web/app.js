"use strict";

const $ = id => document.getElementById(id);
const node = (tag, text, cls) => {
  const e = document.createElement(tag);
  if (text !== undefined) e.textContent = text;
  if (cls) e.className = cls;
  return e;
};
const names = {case9:"WSCC 9-bus",case14:"IEEE 14-bus",case118:"IEEE 118-bus"};
const profiles = {basic:"Basic",qlim:"Q limits"};
const key = "powergrid-study-history-v1";
let model = null, modelName = "", active = null, point = 0, mode = "browser", busy = false;
let loading = false, generation = 0, modeReady = false, savedHere = [];
function status(text,error=false) { $("status").textContent=text; $("status").dataset.error=String(error); }
function availability() { $("run").disabled=busy||loading||!model||!modeReady; }
function format(n,digits=3) { return Number.isFinite(n) ? n.toFixed(digits) : "—"; }
function fmtLoad(n) { return Number.isFinite(n) ? Number(n.toFixed(4))+"×" : "—"; }
function panel(study) {
  $("workspace").hidden=!study; $("history").hidden=study;
  for(const [button,current] of [[$("nav-study"),study],[$("nav-history"),!study]]) {
    if(current) button.setAttribute("aria-current","page"); else button.removeAttribute("aria-current");
  }
}
function clearReport() {active=null; $("results").hidden=true; $("empty").hidden=false;}
function validateCase(data) {
  if(!data||!Array.isArray(data.bus)||!data.bus.length||!Array.isArray(data.branch)||!Array.isArray(data.gen)||
     !Number.isFinite(Number(data.baseMVA))||Number(data.baseMVA)<=0) throw Error("Case must contain a positive baseMVA and MATPOWER bus, branch and gen matrices.");
  for(const [name,width] of [["bus",13],["branch",11],["gen",10]]) {
    if(data[name].some(row=>!Array.isArray(row)||row.length<width)) throw Error("Invalid "+name+" row in case.");
  }
  if(new Set(data.bus.map(row=>Number(row[0]))).size!==data.bus.length) throw Error("Case bus IDs must be unique.");
  return data;
}
const svgEl=(tag,attrs={})=>{const s=document.createElementNS("http://www.w3.org/2000/svg",tag);for(const [k,v] of Object.entries(attrs))s.setAttribute(k,String(v));return s;};
function topology(data) {
  const area=$("topology"); area.replaceChildren();
  if(!data) return;
  const buses=data.bus.filter(b=>+b[1]!==4);
  if(buses.length>150){area.append(node("p","Topology preview available for up to 150 buses.","help"));return;}
  const svg=svgEl("svg",{viewBox:"0 0 300 105",role:"img","aria-label":"Schematic of "+buses.length+" in-service buses. Positions are illustrative."});
  const n=buses.length; if(!n) return;
  const xy=buses.map((b,i)=>({id:Number(b[0]),type:+b[1],x:Math.cos(i*2.4)*Math.sqrt(i+1)*6,y:Math.sin(i*2.4)*Math.sqrt(i+1)*6}));
  const lookup=new Map(xy.map((b,i)=>[b.id,i]));
  const links=data.branch.filter(l=>+l[10]>0&&lookup.has(+l[0])&&lookup.has(+l[1])).map(l=>[lookup.get(+l[0]),lookup.get(+l[1])]);
  for(let t=0;t<70;t++) {
    const dx=new Float64Array(n),dy=new Float64Array(n);
    for(let i=0;i<n;i++)for(let j=i+1;j<n;j++){
      const x=xy[i].x-xy[j].x,y=xy[i].y-xy[j].y;
      const d2=Math.max(4,x*x+y*y),f=110/d2; dx[i]+=x*f;dy[i]+=y*f;dx[j]-=x*f;dy[j]-=y*f;
    }
    for(const [i,j] of links){const x=xy[j].x-xy[i].x,y=xy[j].y-xy[i].y;dx[i]+=x*.095;dy[i]+=y*.095;dx[j]-=x*.095;dy[j]-=y*.095;}
    for(let i=0;i<n;i++){xy[i].x+=Math.max(-4,Math.min(4,dx[i]));xy[i].y+=Math.max(-4,Math.min(4,dy[i]));}
  }
  const xs=xy.map(b=>b.x),ys=xy.map(b=>b.y),xmin=Math.min(...xs),ymin=Math.min(...ys);
  const w=Math.max(...xs)-xmin||1,h=Math.max(...ys)-ymin||1;
  for(const b of xy){b.x=13+274*(b.x-xmin)/w;b.y=10+84*(b.y-ymin)/h;}
  for(const [i,j] of links)svg.append(svgEl("line",{x1:xy[i].x,y1:xy[i].y,x2:xy[j].x,y2:xy[j].y,stroke:"#63846c","stroke-width":n<30?1.6:0.8}));
  for(const b of xy){
    const c=svgEl("circle",{cx:b.x,cy:b.y,r:n<30?4:2,fill:b.type===3?"#e6a25d":b.type===2?"#e8f4df":"#176554",stroke:"#325e48","stroke-width":1});
    const title=svgEl("title");title.textContent="Bus "+b.id;c.append(title);svg.append(c);
  }
  area.append(svg);
}
function showModel(data,name) {
  model=data; modelName=name; $("network-title").textContent=name||"Select a network";
  $("network-facts").replaceChildren();
  if(data) for(const [label,k] of [["Buses","bus"],["Branches","branch"],["Generators","gen"]]){
    const f=node("div");f.append(node("b",data[k].length),node("span",label,"fact-label"));$("network-facts").append(f);
  }
  const sel=$("shunt-bus");const prev=sel.value;sel.replaceChildren();
  if(data){const ids=data.bus.filter(b=>+b[1]!==4).map(b=>String(b[0]));const opts=ids.map(id=>new Option(id,id));sel.replaceChildren(...opts);
    const pq=data.bus.find(b=>+b[1]===1&&Number(b[2])>0);sel.value=ids.includes(prev)?prev:String((pq||data.bus[0])[0]);}
  $("case-badge").textContent=data?"System base "+data.baseMVA+" MVA":"";topology(data);previewInputs();availability();
}
async function selectCase() {
  const ticket=++generation, id=$("case").value;
  clearReport();loading=true;showModel(null,"");$("file-wrap").hidden=id!=="custom";
  if(id==="custom"&&!$("file").files?.length){loading=false;showModel(null,"Import a network");status("Choose a MATPOWER array JSON file.");return;}
  try{
    let d,name;
    if(id==="custom"){const f=$("file").files[0];d=JSON.parse(await f.text());name=f.name.replace(/\.json$/i,"");}
    else {const r=await fetch("cases/"+id+".json");if(!r.ok)throw Error("Could not load the selected network.");d=await r.json();name=names[id];}
    validateCase(d); if(ticket!==generation)return;
    showModel(d,name);$("title").value=(name+" demand sweep").slice(0,80);status("Ready to run.");
  }catch(e){if(ticket===generation){showModel(null,"Network unavailable");status(e.message,true);}}
  finally{if(ticket===generation){loading=false;availability();}}
}
function previewInputs(){
  const box=$("planned");if(!box)return;box.replaceChildren();
  if(!model)return;
  const req=$("loads").value.split(",").map(x=>x.trim());
  const loads=req.map(Number);if(req.some(x=>!x)||loads.length>32||loads.some(x=>!Number.isFinite(x)||x<0||x>3)||new Set(loads).size!==loads.length){box.append(node("p","Enter valid demand multipliers to preview the sweep.","help"));return;}
  const buses=model.bus.filter(b=>Number(b[1])!==4);
  const p=buses.reduce((sum,b)=>sum+Number(b[2]),0),q=buses.reduce((sum,b)=>sum+Number(b[3]),0);
  box.append(makeTable(["Demand","Active demand (MW)","Reactive demand (MVAr)"],loads.sort((a,b)=>a-b).map(x=>[fmtLoad(x),format(x*p,1),format(x*q,1)])));
}
function requestFromForm(){
  const tokens=$("loads").value.split(",").map(x=>x.trim());
  const loads=tokens.map(Number), selected=["basic","qlim"].filter(p=>$(p).checked);
  if(!selected.length)throw Error("Select at least one reactive-limit profile.");
  if(!tokens.length||tokens.some(x=>!x)||loads.some(x=>!Number.isFinite(x)||x<0||x>3)||loads.length>32||new Set(loads).size!==loads.length)
    throw Error("Enter 1–32 distinct demand multipliers between 0 and 3.");
  const request={loads:loads.sort((a,b)=>a-b),profiles:selected};
  if($("shunt").checked){const value=$("mvar").value.trim(),q=Number(value);if(!value||!Number.isFinite(q)||!q)throw Error("Enter a nonzero, finite shunt in MVAr.");
    request.intervention={bus:Number($("shunt-bus").value),shunt_mvar:q};}
  return request;
}
async function api(path,options={}) {
  const res=await fetch(path,{cache:"no-store",...options});
  let body; try{body=await res.json();}catch{throw Error("The server did not return JSON (HTTP "+res.status+").");}
  if(!res.ok)throw Error(typeof body.error==="string"?body.error:"Server request failed (HTTP "+res.status+").");
  return body;
}
async function detect(){
  try{const h=await api("/api/health",{signal:AbortSignal.timeout(2200)});if(h.status==="ok")mode="server";}catch{}
  $("engine").lastElementChild.textContent=mode==="server"?"Local server":"Browser engine";
  modeReady=true;availability();
}
function browserRun(payload) {
  return new Promise((resolve,reject)=>{
    const worker=new Worker("worker.js");
    const stop=(fn,value)=>{worker.terminate();fn(value);};
    worker.onerror=e=>stop(reject,Error(e.message||"The browser solver could not start."));
    worker.onmessage=e=>{
      const m=e.data;
      if(m?.type==="progress")status(m.message||"Solving operating points…");
      if(m?.type==="error")stop(reject,Error(m.message||"Solver error"));
      if(m?.type==="complete")stop(resolve,m.result);
    };
    worker.postMessage(payload);
  });
}
function readLocal(){try{return JSON.parse(localStorage.getItem(key)||"[]").filter(x=>x?.id&&x?.result?.runs);}catch{return savedHere;}}
function saveLocal(row){
  const rows=[row,...readLocal().filter(x=>x.id!==row.id)].slice(0,6);savedHere=rows;
  while(rows.length){try{localStorage.setItem(key,JSON.stringify(rows));return true;}catch{rows.pop();}}
  savedHere=[row];return false;
}
async function run(event){
  event.preventDefault();if(busy||!model)return;
  let request;try{request=requestFromForm();}catch(e){status(e.message,true);return;}
  const name=$("title").value.trim();if(!name){status("Enter a study name.",true);return;}
  const payload={name,case:model,request};let row;
  busy=true;for(const e of $("setup").elements)e.disabled=true;
  clearReport();status("Solving operating points…");$("run").firstChild.textContent="Running… ";
  try{
    if(mode==="server"){
      row=await api("/api/studies",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(payload)});
      const id=row.id;if(!id)throw Error("Server omitted the study ID.");
      while(row.status==="queued"||row.status==="running"){
        status(row.status==="queued"?"Study queued…":"Solving operating points…");
        await new Promise(r=>setTimeout(r,450));row=await api("/api/studies/"+encodeURIComponent(id));
      }
      if(row.status!=="succeeded")throw Error(row.error||"The study failed. See run history for its record.");
    }else{
      row={...payload,id:crypto.randomUUID(),created_at:new Date().toISOString(),status:"succeeded",result:await browserRun(payload),network_name:modelName};
    }
    if(!Array.isArray(row.result?.runs)||!row.result.runs.length)throw Error("The solver returned no operating points.");
    const persisted=mode==="server"||saveLocal(row);
    display({...payload,...row,network_name:modelName});
    status(persisted?"Study complete.":"Study complete. Browser storage is full; export JSON to keep this result.");
  }catch(e){status(e.message||"Study failed.",true);}
  finally{busy=false;for(const e of $("setup").elements)e.disabled=false;$("run").firstChild.textContent="Run study ";availability();}
}
function makeTable(headers,rows) {
  const table=node("table"),head=table.createTHead().insertRow(),body=table.createTBody();
  for(const h of headers){const cell=node("th",h);cell.scope="col";head.append(cell);}
  for(const row of rows){const tr=body.insertRow();for(const item of row){const td=tr.insertCell();if(item instanceof Node)td.append(item);else td.textContent=item??"—";}}
  return table;
}
function verified(r) {return r.converged===true&&r.audit_passed===true;}
function labelStatus(r) {
  if(!verified(r)) return node("span",r.status==="solver_failed"?"Did not converge":"Unverified","pill fail");
  const exceeded=(r.voltage?.violation_count||0)+(r.thermal?.overload_count||0)>0;
  return node("span",exceeded?"Limits exceeded":"Within limits",exceeded?"pill warn":"pill");
}
function renderChart(title,runs,measure,unit,colorLimit){
  const div=node("div",undefined,"chart");div.append(node("p",title,"chart-title"));
  const good=runs.filter(r=>verified(r)&&Number.isFinite(measure(r)));
  if(!good.length){div.append(node("p","No verified measurements.","help"));return div;}
  const xs=[...new Set(runs.map(r=>r.load_multiplier))].sort((a,b)=>a-b),ys=good.map(measure);
  let min=Math.min(...ys),max=Math.max(...ys);if(colorLimit!==null){min=Math.min(min,colorLimit);max=Math.max(max,colorLimit);}
  let pad=(max-min)*.14||Math.max(.005,Math.abs(max)*.035);min-=pad;max+=pad;
  const W=345,H=128,L=47,R=16,T=9,B=24,plotW=W-L-R,plotH=H-T-B;
  const X=x=>L+plotW*(xs.length===1?.5:(x-xs[0])/(xs.at(-1)-xs[0]));
  const Y=y=>T+plotH*(max-y)/(max-min);
  const svg=svgEl("svg",{viewBox:"0 0 "+W+" "+H,role:"img","aria-label":title+" in "+unit+" versus demand multiplier. See operating-point table for values."});
  const add=(t,attrs,txt)=>{const e=svgEl(t,attrs);if(txt!==undefined)e.textContent=txt;svg.append(e);return e;};
  for(let j=0;j<3;j++){const v=min+(max-min)*j/2;add("line",{x1:L,x2:W-R,y1:Y(v),y2:Y(v),stroke:"#dce2d8"});
    add("text",{x:L-5,y:Y(v)+3,fill:"#53665b","font-size":10,"text-anchor":"end"},format(v,unit==="pu"?3:0));}
  const ticks=xs.length<=5?xs:[xs[0],xs[Math.floor(xs.length/2)],xs.at(-1)];
  for(const x of ticks)add("text",{x:X(x),y:H-5,fill:"#53665b","font-size":10,"text-anchor":"middle"},fmtLoad(x));
  if(colorLimit!==null)add("line",{x1:L,x2:W-R,y1:Y(colorLimit),y2:Y(colorLimit),stroke:"#98582f","stroke-dasharray":"2 4"});
  for(const profile of ["basic","qlim"]){
    let prev=null;
    for(const r of runs.filter(r=>r.profile===profile).sort((a,b)=>a.load_multiplier-b.load_multiplier)){
      const y=measure(r);if(!verified(r)||!Number.isFinite(y)){prev=null;continue;}
      const p=[X(r.load_multiplier),Y(y)],color=profile==="basic"?"#126e5e":"#ad6625";
      if(prev)add("line",{x1:prev[0],x2:p[0],y1:prev[1],y2:p[1],stroke:color,"stroke-width":2,"stroke-dasharray":profile==="qlim"?"5 3":"none"});
      const c=add("circle",{cx:p[0],cy:p[1],r:profile==="basic"?3.8:2.3,fill:profile==="basic"?color:"white",stroke:color});
      const tip=svgEl("title");tip.textContent=profiles[profile]+" · "+fmtLoad(r.load_multiplier)+" · "+format(y,unit==="pu"?4:2)+" "+unit;c.append(tip);prev=p;
    }
  }
  div.append(svg);return div;
}
function crossing(profilesUsed,map){
  const box=node("div");
  for(const p of profilesUsed){const cross=map?.[p],available=(active?.result?.runs||[]).filter(x=>x.profile===p);
    const row=node("div",undefined,"cross");row.append(node("strong",profiles[p]||p));
    let text;
    if(cross){text=fmtLoad(cross.load_multiplier)+" demand · "+cross.voltage_violation_count+" voltage violations · "+cross.overload_count+" branch overloads";
      if(cross.lower_unverified_multipliers?.length)text+=" · Lower unverified points: "+cross.lower_unverified_multipliers.map(fmtLoad).join(", ");}
    else{text="No crossing observed at verified sampled points.";if(!available.some(verified))text="No verified operating point.";}
    row.append(document.createTextNode(text));box.append(row);
  }return box;
}
function inspection(r){
  $("point-label").textContent=fmtLoad(r.load_multiplier)+" demand · "+(profiles[r.profile]||r.profile);
  const detail=$("detail");detail.replaceChildren();
  const desc=node("p");desc.append(labelStatus(r),document.createTextNode(" · "+(r.iterations??"—")+" iterations · max mismatch "+(Number.isFinite(r.residual_inf_pu)?r.residual_inf_pu.toExponential(2)+" pu":"—")));detail.append(desc);
  if(r.error)detail.append(node("p",String(r.error)));
  if(!verified(r))return;
  const grid=node("div",undefined,"detail-grid");
  const a=node("div"),b=node("div");
  const gridTable=(heading,cols,rows)=>{const w=node("div",undefined,"scroll");w.append(node("h4",heading));if(rows.length)w.append(makeTable(cols,rows));else w.append(node("p","No rated elements."));return w;};
  a.append(gridTable("Buses nearest a voltage limit",["Bus","Voltage (pu)","Margin (pu)"],(r.voltage?.worst||[]).map(e=>[e.bus,format(e.vm_pu,4),format(e.margin_pu,4)])));
  b.append(gridTable("Highest rated-branch loading",["Branch¹","From → to","Loading"],(r.thermal?.worst||[]).map(e=>[Number(e.branch_index)+1,e.from_bus+" → "+e.to_bus,format(e.loading_pct,1)+"%"])));
  grid.append(a,b);detail.append(grid);
  detail.append(node("p","¹ Branch numbers follow the one-based row order in the input case. "+(r.thermal?.unrated_count||0)+" branches have no rating.","help"));
  if(r.reactive_limited_bus_ids?.length)detail.append(node("p","Buses at reactive limits: "+r.reactive_limited_bus_ids.join(", ")));
  if(r.audit_max_errors){const entries=Object.entries(r.audit_max_errors).filter(([,v])=>Number.isFinite(v));if(entries.length){const d=node("details");d.append(node("summary","Numerical checks"));const w=node("div","", "scroll");w.append(makeTable(["Check","Maximum residual"],entries.map(([k,v])=>[k.replaceAll("_"," "),v.toExponential(2)])));d.append(w);detail.append(d);}}
}
function selectPoint(index){
  point=index;for(const [i,tr] of [...$("points").querySelectorAll("tbody tr")].entries())tr.classList.toggle("selected",i===index);
  inspection(active.result.runs[index]);
}
function signed(n,d=3){return Number.isFinite(n)?(n>0?"+":"")+n.toFixed(d):"—";}
function changes(result,req){
  const v=result.intervention;$("change-card").hidden=!v;
  if(!v)return;
  const comparison=v.comparison||result.comparison||[];
  $("change-note").textContent="Bus "+v.bus+" · "+signed(v.shunt_mvar,1)+" MVAr at nominal voltage. Deltas are modified minus baseline at the same demand and profile.";
  $("changes").replaceChildren(makeTable(["Demand","Profile","Limit outcome","Δ min V (pu)","Δ peak loading (pp)","Δ voltage flags","Δ overloads"],comparison.map(c=>[fmtLoad(c.load_multiplier),profiles[c.profile]||c.profile,({cleared:"Cleared",introduced:"Introduced",persisted:"Persisted",within_limits:"Within limits",unverified:"Unverified"})[c.outcome]||c.outcome,signed(c.delta_min_voltage_pu,4),signed(c.delta_max_loading_pct,2),signed(c.delta_voltage_violations,0),signed(c.delta_overloads,0)])));
  const cross=$("change-crossings");cross.replaceChildren();
  for(const p of req.profiles){const base=result.first_crossing?.[p],after=v.first_crossing?.[p];
    const describe=(x,rows)=>x?fmtLoad(x.load_multiplier):rows?.some(r=>r.profile===p&&verified(r))?"None observed":"Unverified";
    cross.append(node("p",profiles[p]+" first crossing: "+describe(base,result.runs)+" → "+describe(after,v.runs),"help"));
  }
}
function display(row){
  active=row;point=0;const r=row.result,runs=r.runs,ok=runs.filter(verified);
  $("empty").hidden=true;$("results").hidden=false;$("result-title").textContent=row.name||"Demand sweep";
  $("result-context").textContent=(row.network_name||modelName||"Network")+" · "+row.request.loads.length+" demand levels · "+row.request.profiles.map(k=>profiles[k]).join(" / ");
  const mins=ok.map(x=>x.voltage?.min_pu).filter(Number.isFinite),maxs=ok.map(x=>x.thermal?.max_loading_pct).filter(Number.isFinite);
  const tiles=$("tiles");tiles.replaceChildren();
  for(const [title,val] of [["Verified points",ok.length+" / "+runs.length],["Lowest voltage",mins.length?format(Math.min(...mins),3)+" pu":"—"],["Peak branch loading",maxs.length?format(Math.max(...maxs),1)+"%":"—"]]){const t=node("div",undefined,"tile");t.append(node("strong",val),node("small",title));tiles.append(t);}
  $("charts").replaceChildren(renderChart("Minimum bus voltage (pu)",runs,x=>x.voltage?.min_pu,"pu",null),renderChart("Peak rated-branch loading (%)",runs,x=>x.thermal?.max_loading_pct,"%",100));
  $("crossings").replaceChildren(crossing(row.request.profiles,r.first_crossing));
  changes(r,row.request);
  const t=makeTable(["Demand","Profile","Min V (pu)","Peak loading","Physical limits","Solver check"],runs.map((x,i)=>{const btn=node("button",fmtLoad(x.load_multiplier),"point");btn.type="button";btn.title="Inspect "+(profiles[x.profile]||x.profile)+" at "+fmtLoad(x.load_multiplier);btn.addEventListener("click",()=>selectPoint(i));
    return [btn,profiles[x.profile],format(x.voltage?.min_pu,4),Number.isFinite(x.thermal?.max_loading_pct)?format(x.thermal.max_loading_pct,1)+"%":"—",labelStatus(x),verified(x)?"Verified":x.status];}));$("points").replaceChildren(t);selectPoint(0);
}
function download(text,name,type){
  const url=URL.createObjectURL(new Blob([text],{type}));const a=node("a");a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
}
function exportCsv(){
  if(!active)return;
  const fields=["scenario","load_multiplier","profile","status","engineering_status","iterations","residual_inf_pu","min_voltage_pu","max_voltage_pu","peak_loading_pct","voltage_violations","branch_overloads"];
  const entries=[];for(const [scenario,rows] of [["baseline",active.result.runs],["shunt",active.result.intervention?.runs||[]]])for(const r of rows)entries.push([scenario,r.load_multiplier,r.profile,r.status,r.engineering_status,r.iterations,r.residual_inf_pu,r.voltage?.min_pu,r.voltage?.max_pu,r.thermal?.max_loading_pct,r.voltage?.violation_count,r.thermal?.overload_count]);
  const csv=[fields,...entries].map(a=>a.map(x=>'"'+String(x??"").replaceAll('"','""')+'"').join(",")).join("\r\n");download(csv,"powergrid-operating-points.csv","text/csv");
}
async function historyView(){
  panel(false);const list=$("history-list");list.replaceChildren();$("history-note").textContent=mode==="server"?"Runs saved on this local server.":"Up to six recent studies saved in this browser.";
  try{
    const rows=mode==="server"?(await api("/api/studies")).studies:readLocal();
    if(!rows.length){list.append(node("p","No studies yet. Run a demand sweep to create the first record.","help"));return;}
    for(const item of rows){const line=node("div",undefined,"history-row");const left=node("div");left.append(node("strong",item.name||"Study"),node("small",(item.created_at?new Date(item.created_at).toLocaleString()+" · ":"")+(item.status||"succeeded")));line.append(left);
      const button=node("button","Open");button.type="button";button.addEventListener("click",async()=>{try{
        const row=mode==="server"?await api("/api/studies/"+encodeURIComponent(item.id)):item;
        if(!row.result?.runs?.length){$("history-note").textContent=row.error||"This study is "+row.status+".";return;}
        ++generation;loading=false;const data=validateCase(row.case);const name=row.network_name||"Saved network";
        $("case").value="custom";$("file").value="";$("file-wrap").hidden=false;showModel(data,name);$("title").value=row.name;$("loads").value=row.request.loads.join(", ");
        for(const p of ["basic","qlim"])$(p).checked=row.request.profiles.includes(p);
        const sh=row.request.intervention;$("shunt").checked=!!sh;$("shunt-controls").hidden=!sh;if(sh){$("mvar").value=sh.shunt_mvar;$("shunt-bus").value=sh.bus;}
        panel(true);display(row);status("Viewing a saved study.");
      }catch(e){$("history-note").textContent=e.message;}});line.append(button);list.append(line);}
  }catch(e){$("history-note").textContent="Could not read run history. "+e.message;}
}
$("loads").addEventListener("input",previewInputs);$("case").addEventListener("change",selectCase);$("file").addEventListener("change",selectCase);$("setup").addEventListener("submit",run);
$("shunt").addEventListener("change",()=>{$("shunt-controls").hidden=!$("shunt").checked;});
$("json").addEventListener("click",()=>{if(active)download(JSON.stringify(active,null,2),"powergrid-study.json","application/json");});
$("csv").addEventListener("click",exportCsv);$("nav-history").addEventListener("click",historyView);
for(const id of ["nav-study","back"])$(id).addEventListener("click",()=>panel(true));
selectCase();detect();
