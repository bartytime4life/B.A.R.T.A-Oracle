"use strict";
function proof(){
  const d=globalThis.EquitAI.proof;
  const select=(id,label,items,v)=>`<label>${label}<select id="${id}">${choose(items,v)}</select></label>`;
  const fmt=x=>x==null?"—":num(x,Number.isInteger(x)?0:6);
  const url=(href,text)=>`<a target="_blank" rel="noopener noreferrer" href="${esc(href)}">${esc(text)} ↗</a>`;
  const filing=(r,a=r.acc)=>a?url("https://www.sec.gov/Archives/edgar/data/"+r.cik+"/"+a.replaceAll("-","")+"/"+a+"-index.htm",a):"—";
  const card=(title,body)=>`<section class="card stack">${heading(title,tag("Research · ABSTAIN","gold"))}${body}</section>`;
  let mode="math",filter="EXACT_EQUIVALENCE",at="",line="";
  function math(){
    const choices=[["EXACT_EQUIVALENCE","Matching definitions"],["CONDITIONAL_EQUIVALENCE","Wording changes"],["SAME_VERSION","Same version"],["review","Unresolved"],["miss","False alarms and misses"]];
    const rows=d.rows.filter(r=>filter==="review"?!r.calc:filter==="miss"?r.conditional!=null&&r.conditional!==r.covered:r.mapping===filter);
    const s=rows.find(x=>x.acc===at)||rows[0];
    at=s.acc;
    exportData.record=s;
    const v=s.calc;
    const loc=a=>a?.table?"Table "+a.table+" · row "+a.row+" · "+a.state:esc(a?.state||"Unavailable");
    const peak=v?Math.max(1,Math.abs(v.prior),Math.abs(v.ytd),Math.abs(v.value)):1;
    return card("Show me the math",`<div class="row">${select("pfFilter","Evidence",choices,filter)}
        ${select("pfIssuer","Signal",rows.map(x=>[x.acc,x.name+" · "+x.end]),s.acc)}</div>
      <p>${esc(s.pair||s.reason)} · ${s.covered?"Cash covered debt":"Cash below debt"} · Direct next CFO ${fmt(s.nextCfo)} USD</p>
      ${v?`${table(["Operating cash flow","Magnitude","USD"],[["Six months",v.ytd],["Less first quarter",-v.prior],["Second quarter",v.value]].map(([k,n])=>[k,`<meter max="${peak}" value="${Math.abs(n)}" aria-label="Absolute dollars"></meter>`,fmt(n)]))}
      <p>${esc(v.start)} through ${esc(s.end2)} · Rounding radius ±${esc(v.radius)} USD · Diagnostic only</p>
      ${table(["End","Context","Rendered comparison","Filing"],[[esc(s.end1),esc(v.priorRef),loc(s.first),filing(s)],[esc(s.end2),esc(v.ytdRef),loc(s.second),filing(s,s.follow)]])}
      <p>Explicit means a single matching row with table units. A lead needs further review. Neither establishes unchanged accounting scope.</p>`:`<p>No subtraction released · ${filing(s)} · ${filing(s,s.follow)}</p>`}
      <p>Disclosure terms to inspect · ${esc(s.alerts?.join(", ")||"No flagged terms available")}. These are search leads only.</p>`);
  }
  function versions(){
    exportData.registry=d.registry;
    return card("Operating cash flow across versions",`${table(["Taxonomy","Definition SHA-256 prefix","Source"],Object.values(d.registry).map(r=>[r.year,esc(r.concepts.NetCashProvidedByUsedInOperatingActivities.definition.slice(0,14)),Object.keys(r.files).map((u,i)=>url(u,i?"Documentation":"Schema")).join(" · ")]))}
      <p>Matching declaration and documentation fingerprints establish concept consistency only. Conditional mappings retain differences in wording.</p>
      ${table(["Transition","Candidate pairs","Mapping"],[...new Set(d.rows.filter(r=>r.pair&&r.candidate).map(r=>r.pair))].sort().map(k=>[esc(k),d.rows.filter(r=>r.pair===k&&r.candidate).length,esc(d.rows.find(r=>r.pair===k).mapping)]))}`);
  }
  function review(){
    const list=d.disagreements,items=list.map((r,i)=>[String(i),r.name+" · "+r.key]);
    if(!line)line=String(list.findIndex(r=>r.state==="SCOPE_TIE"));
    const r=list[+line];
    exportData.record=r;
    return card("84 differences beyond rounding",`${select("pfLine","Line review",items,line)}
      ${table(["Original Q1","Six months","Direct Q2","Implied Q1","Difference"],[[r.original,r.ytd,r.direct,r.implied,r.delta].map(fmt)])}
      <p>${filing(r)} · ${filing(r,r.follow)} · Combined radius ±${esc(r.radius)} USD</p>
      <p>${r.table?"U.S. Pipe was reclassified. Follow-up table 14 shows discontinued activity. Q2 "+fmt(r.segmentQ2)+" less six months "+fmt(r.segmentYtd)+" matches the difference. Keep original values separate.":r.state==="SIGN_REVIEW"?"Opposite signs. Inspect the original presentation and tag.":"Unresolved. No automatic correction."}</p>`);
  }
  function study(){
    exportData.studies=d.studies;
    return card("Did coverage predict recovery?",`<p>2014 observations · probabilities fitted to 2011–13 only. Lower Brier loss is better. Each row uses a different sample.</p>
    ${table(["Diagnostic","Seen","Balanced accuracy","Base loss","Rule loss"],Object.entries(d.studies).map(([k,v])=>[esc(k),v.later.seen,fmt(v.later.balanced),fmt(v.brier.unconditional),fmt(v.brier.covered)]))}
    <p>G is the frozen provisional study. Strict adds matching definitions. Conditional includes wording changes. None validates an investment decision.</p>`);
  }
  function debt(){
    exportData.rows=d.debt;
    return card("Debt source review",table(["Issuer","Screen","HTML table / row","Source"],d.debt.map(r=>[esc(r.name),esc(r.screen),r.locations.map(v=>v.table+" / "+v.row).join(", ")||"—",filing(r)])));
  }
  function draw(id){
    exportData={mode,protocol:d.protocol,tradeEligible:false};
    main.innerHTML=title("Accounting proof","SEC filings · 2011–15 · retrospective",button("export",ico("download")+" Export view"))+
      `<div id="pfLab" class="gridy"><div class="metrics">${metric("Version changes","168","CFO pairs")}${metric("Exact","101","Definition matches")}${metric("Conditional","67","Wording changes")}${metric("Verified additions","0","Scope review pending")}</div>
      ${select("pfMode","Workspace",[["math","Show me the math"],["versions","Taxonomy history"],["review","Line discrepancies"],["study","Sensitivity study"],["debt","Debt evidence"]],mode)}
      ${({math,versions,review,study,debt})[mode]()}</div>`;
    for(const [key,fn] of Object.entries({pfMode:v=>mode=v,pfIssuer:v=>at=v,pfFilter:v=>filter=v,pfLine:v=>line=v})){
      const el=$("#"+key);
      if(el)el.onchange=()=>{fn(el.value);draw(key);};
    }
    if(id)$("#"+id)?.focus();
  }
  draw();
}
