"use strict";
const el=id=>document.getElementById(id);
const create=(tag,text,cls)=>{const e=document.createElement(tag);if(text!==undefined)e.textContent=text;if(cls)e.className=cls;return e;};
const profileName=p=>({"pf-basic-v1":"Basic","pf-qlim-v1":"Q limits",basic:"Basic",qlim:"Q limits"}[p]||p);
const fieldNames={vm_pu:"Voltage magnitude",va_deg:"Voltage angle",p_mw:"Generator P by bus",q_mvar:"Generator Q by bus",p_from_mw:"Branch P, from end",q_from_mvar:"Branch Q, from end",p_to_mw:"Branch P, to end",q_to_mvar:"Branch Q, to end"};
const prettyValue=n=>Number.isFinite(n)?(n===0?"0":(Math.abs(n)<.001||Math.abs(n)>9999?n.toExponential(3):Number(n.toPrecision(4)).toString())):"—";
function link(url,title){let u;try{u=new URL(url);}catch{return create("span",title);}
  if(u.protocol!=="https:")return create("span",title);const a=create("a",title);a.href=u.href;a.target="_blank";a.rel="noopener noreferrer";return a;}
function table(cols,rows){const t=create("table"),h=t.createTHead().insertRow(),b=t.createTBody();for(const c of cols){const col=create("th",c);col.scope="col";h.append(col);}for(const row of rows){const tr=b.insertRow();for(const v of row){const td=tr.insertCell();if(v instanceof Node)td.append(v);else td.textContent=v??"—";}}return t;}
let data, visible=[], selected=null;
function verdict(r){if(r.solver==="matpower")return create("span","Reference");return r.result==="match"?create("span","Within tolerance","pill"):r.result==="field_difference"?create("span","Field difference","pill warn"):create("span",String(r.result),"pill fail");}
const reportsBase = "https://github.com/SufianTA/PowerAgentBench/tree/gridwork-acpf-solver-v1/gridwork-acpf/conformance/";
function publishedExperiment(run) {
  if (run.result !== "field_difference") return null;
  if (run.case === "case118" && run.solver === "pypsa") {
    return ["Voltage-angle reference", "Aligning slack bus 69 removes the 30° offset from all 118 buses. All 186 branch angle differences already agree within 1.67 × 10⁻¹⁵ radians.", "forensics"];
  }
  if (run.case === "ACTIVSg2000" && run.profile === "pf-qlim-v1") {
    return ["Generator reactive limits", "Starting from the Texas solution with 195 fixed controls, permitting regulators to resume voltage control reduced the largest reconstructed terminal-power difference against MATPOWER from 1.223 pu to 6.92 × 10⁻¹³ pu. Sienna also exhibits a separate residual.", "texas"];
  }
  if (["lightsim2grid", "pandapower"].includes(run.solver)) {
    return ["Transformer charging", "Reconstructing reactive power at both circuit ends accounts for the affected bus balances. A two-bus fixture reproduces the reporting convention through PowerIO 0.12.5 and pandapower 3.3.2. The experiment records the auxiliary shunts separately.", "forensics"];
  }
  return ["Remaining discrepancy", "The quantified source of this complete difference is still open. The Texas report records residuals for Sienna after checking the control-policy explanation.", "texas"];
}
function choose(r,scroll=false){
  selected=r;
  const detail=el("run-detail");detail.replaceChildren();
  for(const [i,tr] of [...el("runs-list").querySelectorAll("tbody tr")].entries()){tr.classList.toggle("selected",visible[i]===r);tr.querySelector("button")?.setAttribute("aria-pressed",String(visible[i]===r));}
  if(!r){el("detail-title").textContent="Run detail";detail.append(create("p","Select a different filter to inspect a run."));return;}
  el("detail-title").textContent=r.solver+" · "+r.case;
  const h=create("p");h.append(verdict(r),document.createTextNode(" · "+profileName(r.profile)));detail.append(h);
  const fields=Object.keys(r.peaks||{}).sort((a,b)=>(r.peaks[b]?.max||0)-(r.peaks[a]?.max||0));
  const rows=fields.map(k=>{const v=r.peaks[k],unit=k==="va_deg"?"rad":"pu";return [fieldNames[k]||k,prettyValue(v?.max)+" "+unit,v?.example??"—",r.field_counts?.[k]??0];});
  const wrap=create("div",undefined,"scroll");if(rows.length)wrap.append(table(["Quantity","Max difference","Element ID","Over limit"],rows));else wrap.append(create("p",r.solver==="matpower"?"This run supplies the MATPOWER reference for this grid and profile.":"All compared fields stayed within tolerance. The dataset records peak errors for fields that exceeded the threshold.","help"));detail.append(wrap);
  detail.append(create("h4","Individual generator rows"),create("p","Active-power differences: "+(r.unit_p??"—")+" · Reactive-power differences: "+(r.unit_q??"—")));
  const experiment = publishedExperiment(r);
  if (experiment) {
    const [title, explanation, report] = experiment;
    detail.append(create("h4", title), create("p", explanation), link(reportsBase + report, "December 21 release experiment ↗"));
  }
  const links=create("div",undefined,"source-links");
  if(r.url)links.append(link(r.url.endsWith("/")?r.url+"summary.json":r.url,"Published run ↗"));
  links.append(link("https://powerarena.dev/cases/"+encodeURIComponent(r.case)+"/#"+encodeURIComponent(r.profile),"Case and references ↗"));detail.append(links);
  if(scroll&&window.matchMedia("(max-width:990px)").matches)el("detail-title").scrollIntoView({block:"start"});
}
function filters(){
  const values={case:el("network").value,profile:el("profile").value,solver:el("solver").value,result:el("outcome").value};
  visible=data.records.filter(r=>Object.entries(values).every(([k,v])=>!v||(k==="result"&&v==="unit_split"?r.result==="match"&&(r.unit_p>0||r.unit_q>0):r[k]===v)));
  const diff=visible.filter(r=>r.result==="field_difference").length,match=visible.filter(r=>r.result==="match").length;
  const referenceCount=visible.filter(r=>r.solver==="matpower").length;el("coverage").textContent=visible.length+" of "+data.records.length+" published runs · "+(match-referenceCount)+" matched MATPOWER · "+diff+" with field differences"+(referenceCount?" · "+referenceCount+" MATPOWER references":"");
  const list=el("runs-list");list.replaceChildren();
  if(!visible.length){list.append(create("p","No published run matches these filters.","help"));choose(null);return;}
  const entries=visible.map(r=>{const b=create("button",r.solver,"point");b.type="button";b.title="Inspect "+r.solver+" on "+r.case+", "+profileName(r.profile);b.addEventListener("click",()=>choose(r,true));return [b,r.case,profileName(r.profile),verdict(r)];});
  list.append(table(["Solver","Grid","Profile","Result"],entries));
  choose(visible.includes(selected)?selected:(visible.find(r=>r.result==="field_difference")||visible[0]));
}
function populate(id,key,name){const s=el(id),opts=[new Option("All "+name,"")];
  for(const v of [...new Set(data.records.map(r=>r[key]))].sort((a,b)=>String(a).localeCompare(String(b),undefined,{numeric:true})))
    opts.push(new Option(key==="profile"?profileName(v):v,v));s.replaceChildren(...opts);}
async function init(){
  try{const r=await fetch("evidence.json");if(!r.ok)throw Error("HTTP "+r.status);data=await r.json();if(!Array.isArray(data.records)||!data.records.length)throw Error("The published dataset is empty.");
    const external=data.records.filter(r=>r.solver!=="matpower"), matches=external.filter(r=>r.result==="match"), unitOnly=matches.filter(r=>r.unit_p>0||r.unit_q>0);
    const tiles=el("bench-totals");for(const [value,title] of [[matches.length+" / "+external.length,"Other solver runs within tolerance"],[external.filter(r=>r.result==="field_difference").length,"Runs with field differences"],[unitOnly.length,"Matched bus totals, differing unit splits"]]){const card=create("div",undefined,"tile");card.append(create("strong",value),create("small",title));tiles.append(card);}
    populate("network","case","grids");populate("solver","solver","solvers");populate("profile","profile","profiles");
    for(const id of ["network","solver","profile","outcome"])el(id).addEventListener("change",filters);
    el("clear").addEventListener("click",()=>{for(const id of ["network","solver","profile","outcome"])el(id).value="";filters();});
    el("method-copy").textContent="A match means the compared fields stayed within "+(typeof data.threshold==="number"?data.threshold:"0.0001")+" pu for voltage magnitudes and powers, or the same numerical tolerance in radians for wrapped angles. PowerArena independently reports verifier checks and commercial-reference verdicts.";
    if(data.run_url)el("report-source").append(link(data.run_url,"Reproducible analysis ↗"));
    filters();el("explorer").hidden=false;el("load-status").textContent="";
  }catch(err){el("load-status").textContent="Could not load published benchmark records. "+err.message;el("load-status").dataset.error="true";}
}
init();