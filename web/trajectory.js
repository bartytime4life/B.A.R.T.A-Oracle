"use strict";
function trajectory(){
  const d=globalThis.EquitAI.trajectory, stats=d.stats;
  const fmt=(x,n=4)=>x==null?"—":num(x,n);
  const select=(id,label,items,v)=>`<label>${label}<select id="${id}">${choose(items,v)}</select></label>`;
  const link=(c,a)=>`<a target="_blank" rel="noopener noreferrer" href="https://www.sec.gov/Archives/edgar/data/${c}/${a.replaceAll("-","")}/${a}-index.htm">${esc(a)} ↗</a>`;
  const card=(name,body)=>`<section class="card stack">${heading(name,tag("ABSTAIN","gold"))}${body}</section>`;
  let mode="study",idx="0",step="asof",group="all",choice="0";
  function study(){
    exportData.study=stats;
    const p=stats.primary;
    return card("Did changes in liquidity help?",`<p>Predicting positive operating cash flow in the same fiscal quarter one year later. Lower Brier loss is better. All models use the same 159 observations.</p>
      ${table(["Model","Brier loss","ROC AUC","Mean forecast","False positives","Missed recoveries"],Object.entries(stats.metrics).sort((a,b)=>a[1].brier-b[1].brier).map(([k,m])=>[esc(k),fmt(m.brier,6),fmt(m.auc),pct(m.average,1),m.matrix[1],m.matrix[2]]))}
      <p>Velocity minus levels · ${fmt(p.delta,6)} loss. Industry bootstrap interval ${fmt(p.interval[0],6)} to ${fmt(p.interval[1],6)}. The historical frequency performed best on Brier loss. Only 14 training recoveries.</p>
      ${heading("Evidence coverage")}
      ${table(["Partition","Signals","All inputs","Target known","Both","Possible recovery rate¹"],Object.entries(stats.groups).map(([k,r])=>[esc(k),r.total,r.features,r.seen,r.complete,r.bounds.bounds.map(x=>pct(x,1)).join(" – ")]))}
      <p>¹ Bounds among complete inputs if all missing targets failed or recovered. Prior-study exclusions removed every eligible cash-coverage comparison.</p>`);
  }
  function issuer(){
    const s=d.examples[+idx],later=step==="later";
    const points=s.points.slice(0,later?5:4);
    exportData.record={name:s.name,cik:s.cik,accepted:s.accepted,values:s.values,points,p:s.p};
    const peak=Math.max(1,...points.slice(1,4).map(r=>Math.abs(r.working/r.assets)));
    return card("Liquidity seismograph",`<div class="row">${select("trCompany","Evaluation case",d.examples.map((v,i)=>[String(i),v.name+" · "+v.cik]),idx)}${select("trWhen","Replay",[["asof","Signal"],["later","Reveal next Q1"]],step)}</div>
      <p>Accepted ${esc(s.accepted)} · Historical calculation. The sample was selected retrospectively and this offline file contains later observations.</p>
      ${table(["Period","Working capital / assets","Magnitude","Cash / assets","Source"],points.slice(1,4).map(r=>[esc(r.period),pct(r.working/r.assets,2),`<meter aria-label="Absolute working capital ratio" max="${peak}" value="${Math.abs(r.working/r.assets)}"></meter>`,pct(r.cash/r.assets,2),link(s.cik,r.acc)]))}
      <p>Working capital ratio change ${pct(s.values[3],2)} · second difference ${pct(s.values[5],2)}. These are differences in ratios across Q3, year end and Q1.</p>
      ${table(["Q1","Operating cash flow · USD","Assets · USD","Filing"],points.filter((r,i)=>[0,3,4].includes(i)).map(r=>[esc(r.period),fmt(r.cfo,0),fmt(r.assets,0),link(s.cik,r.acc)]))}
      ${table(["Training frequency","Levels","Velocity","Acceleration","Combined"],[["base","levels","velocity","acceleration","combined"].map(k=>pct(s.p[k],1))])}
      <p>${later?(s.y?"Positive next Q1":"Nonpositive next Q1")+" · "+esc(points[4].accepted):"Target hidden. These estimates are experimental."}</p>`);
  }
  function controls(){
    const counts={};
    for(const r of d.controls)counts[r.status]=(counts[r.status]||0)+1;
    const rows=d.controls.filter(r=>group==="all"||r.status===group);
    const s=rows[+choice];
    exportData.record=s;
    return card("Independent cash-flow controls",`<p>250 candidate pairs across 63 issuers. Selection required reported inputs, before comparing amounts. Repeated quarters are dependent.</p>
      <div class="row">${select("trGroup","Finding",[["all","All pairs"],...Object.entries(counts).map(([k,n])=>[k,k+" · "+n])],group)}
      ${select("trPair","Source pair",rows.map((r,i)=>[String(i),r.cik+" · "+r.fp+" · "+r.b]),choice)}</div>
      <p>${esc(s.status)} · ${link(s.cik,s.a)} → ${link(s.cik,s.b)}</p>
      ${table(["YTD","Less previous YTD","Direct quarter","Dataset difference"],[[s.ytd,s.prior,s.direct,s.datasetDelta].map(n=>fmt(n,0))])}
      <p>${s.start?esc(s.start)+" to "+esc(s.end)+" · reconstructed "+fmt(s.value,0)+" USD":"Subtraction withheld. Dataset discrepancy is for inspection only."}</p><p>${esc(s.finding||"")}</p>`);
  }
  function audit(){
    exportData.issues=d.issues;
    return card("Accounting review",table(["Issuer","Line","Implied less original","Finding","Source"],d.issues.map(r=>[esc(r.name),esc(r.key),fmt(r.delta,0),esc(r.note),link(r.cik,r.follow)])));
  }
  function draw(id){
    exportData={mode,protocol:d.protocol,tradeEligible:false};
    main.innerHTML=title("Financial trajectories","Historical research · 2011–15",button("export",ico("download")+" Export view"))+
      `<div id="trLab" class="gridy"><div class="metrics">${metric("Signals","1,408","Distinct registrants")}${metric("Training","65","Complete cases")}${metric("Evaluation","159","2014 signals")}${metric("Positive next Q1","43","Directly reported")}</div>
      ${select("trMode","Workspace",[["study","Model comparison"],["issuer","Filing replay"],["controls","Direct controls"],["audit","Accounting review"]],mode)}
      ${({study,issuer,controls,audit})[mode]()}</div>`;
    for(const [k,fn] of Object.entries({trMode:v=>mode=v,trCompany:v=>idx=v,trWhen:v=>step=v,trGroup:v=>{group=v;choice="0";},trPair:v=>choice=v})){
      const el=$("#"+k);
      if(el)el.onchange=()=>{fn(el.value);if(k!=="trWhen")step="asof";draw(k);};
    }
    if(id)$("#"+id)?.focus();
  }
  draw();
}
