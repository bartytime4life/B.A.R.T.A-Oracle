"use strict";
function reconstruction(){
  const d=globalThis.EquitAI.reconstruction;
  const pick=(id,label,items,v)=>`<label>${label}<select id="${id}">${choose(items,v)}</select></label>`;
  const fmt=x=>x==null?"—":num(x,Number.isInteger(x)?0:4);
  const filing=(r,a=r.acc)=>a?`<a target="_blank" rel="noopener noreferrer" href="https://www.sec.gov/Archives/edgar/data/${r.cik}/${a.replaceAll("-","")}/${a}-index.htm">${esc(a)} ↗</a>`:"—";
  let mode="bridge",filter="all",at=d.rows.find(s=>s.calc&&s.candidate).acc,step="1";
  const card=(name,body)=>`<section class="card stack">${heading(name,tag("Research only","gold"))}${body}</section>`;
  function bridge(){
    const rows=d.rows.filter(s=>filter==="all"||s.status===filter);
    const s=rows.find(s=>s.acc===at)||rows[0],v=s.calc;
    at=s.acc;
    const later=step==="2";
    const first={name:s.name,cik:s.cik,acc:s.acc,cash:s.cash,due:s.due,cfo:s.cfo,accepted:s.accepted,covered:s.covered};
    exportData.record=later?s:first;
    const entries=later&&v?[["Cumulative",v.ytd],["Less Q1",-v.prior],["Q2 estimate",v.value]]:[["Cash",s.cash],["Due",s.due],["Quarter CFO",s.cfo]];
    const peak=Math.max(...entries.map(e=>Math.abs(e[1])),1);
    return card("Follow the filing",`
      <div class="row">${pick("rcFilter","Retrospective filter",[["all","All signals"],...[...new Set(d.rows.map(r=>r.status))].map(t=>[t,t])],filter)}
      ${pick("rcIssuer","Issuer",rows.map(r=>[r.acc,r.name+" · "+r.end]),at)}
      ${pick("rcStep","Disclosure",[["1","Signal only"],["2","Reveal follow-up"]],step)}</div>
      <p>Selected retrospectively. Rounded SEC periods. Signal accepted ${esc(s.accepted)} · ${filing(s)}</p>
      <div class="metrics">${metric("Cash",fmt(s.cash),"USD")}${metric("Current debt",fmt(s.due),"USD")}${metric("Cash coverage",s.covered?"Covered":"Below","No trade")}</div>
      ${table(["Component","Magnitude","Signed USD"],entries.map(([name,x])=>[name,`<meter max="${peak}" value="${Math.abs(x)}" aria-label="Absolute USD"></meter>`,fmt(x)]))}
      ${later?`<p>${esc(s.status)} · ${esc(s.reason)} · ${filing(s,s.follow)}</p>
      <p>Direct CFO · ${fmt(s.nextCfo)} USD. Original follow-up timestamp (EDGAR YYYYMMDDHHMMSS) · ${esc(s.followTime||"unavailable")}</p>
      ${v?`<p>Fiscal start ${esc(s.fiscalStart)} · Q2 ${esc(v.start)} through ${esc(s.followEnd)}. Rounding radius ±${esc(v.radius)} USD. No independent scope clearance.</p>`:""}`:"<p>Reveal the next filing to inspect the outcome. This replay hides future amounts visually. The offline file contains retrospective results.</p>"}`);
  }
  function study(){
    exportData.studies=d.studies;
    return card("Recovery after negative operating cash flow",`<p>E uses direct disclosure. F admits independently verified additions. G includes provisional arithmetic. H remains sealed. Matrix order is TP, FP, FN, TN.</p>
    ${table(["Study","Period","Seen","Matrix","Precision","Recall","Specificity","MCC"],Object.entries(d.studies).flatMap(([k,r])=>["early","later"].map(g=>{
      const m=r[g];return [k,g==="early"?"2011–13":"2014",m.seen+" / "+m.n,m.matrix.join(", "),fmt(m.precision),fmt(m.recall),fmt(m.specificity),fmt(m.mcc)];
    })))}
    ${heading("2014 Brier loss · lower is better")}
    ${table(["Study","Base","Industry","Coverage"],Object.entries(d.studies).map(([k,r])=>[k,...["unconditional","sector","covered"].map(f=>fmt(r.brier[f]))]))}
    <p>G is sensitive to selection and accounting differences. No strategy or return estimate is authorized.</p>`);
  }
  function controls(){
    exportData.controls=d.controls;
    return card("Direct amount comparison",`<p>Cross-checks by concept. Distinct line items from the same filing are dependent. Rounding bounds combine precision of all three disclosures.</p>
    ${table(["Concept","Pairs","Exact","Within bounds","Sign reversals","Mean absolute Δ · USD"],Object.entries(d.controls).map(([k,r])=>[esc(k),r.n,r.exact,r.within,r.reversal,fmt(r.meanAbsolute)]))}`);
  }
  function audit(){
    const rows=mode==="debt"?d.reviews:d.flags;
    exportData.rows=rows;
    return card(mode==="debt"?"Debt evidence":"Balance exceptions",table(["Issuer","Period","Finding","Filing"],rows.map(r=>[esc(r.name),esc(r.end),esc(r.screen||r.review),filing(r)])));
  }
  function draw(id){
    exportData={mode,design:d.design,state:d.state,tradeEligible:false};
    main.innerHTML=title("Quarter bridge","2011–15 · Historical evidence · ABSTAIN",button("export",ico("download")+" Export view"))+
      `<div class="gridy" id="rcLab"><div class="metrics">${Object.entries(d.counts).map(([k,n])=>metric(k==="RECONSTRUCTED_PROVISIONAL"?"Provisional":k==="CONFLICTING_EVIDENCE"?"Conflicts":k==="INSUFFICIENT_EVIDENCE"?"Insufficient":"Rejected",fmt(n),"Of 375 candidates")).join("")}</div>
      ${pick("rcMode","Review",[["bridge","Quarter replay"],["study","Study comparison"],["controls","Validation"],["debt","Debt review"],["balance","Balance exceptions"]],mode)}
      ${({bridge,study,controls,debt:audit,balance:audit})[mode]()}</div>`;
    for(const [k,fn] of Object.entries({rcMode:v=>mode=v,rcIssuer:v=>at=v,rcFilter:v=>filter=v,rcStep:v=>step=v})){
      const el=$("#"+k);
      if(el)el.onchange=()=>{fn(el.value);if(k!=="rcStep")step="1";draw(k);};
    }
    if(id)$("#"+id)?.focus();
  }
  draw();
}
