"use strict";
function xray(){
  const d=globalThis.EquitAI.xray;
  const select=(id,label,options,v)=>`<label>${label}<select id="${id}">${choose(options,v)}</select></label>`;
  const link=(r,a=r.acc)=>a?`<a href="https://www.sec.gov/Archives/edgar/data/${r.cik}/${a.replaceAll("-","")}/${a}-index.htm" target="_blank" rel="noopener noreferrer">${esc(a)} ↗</a>`:"—";
  const fmt=x=>x==null?"—":num(+x,Number.isInteger(+x)?0:3);
  const range=a=>a?a.map(x=>pct(x,1)).join(" – "):"—";
  const companies=[...new Map(d.history.map(r=>[String(r.cik),r.name])).entries()].sort((a,b)=>a[1].localeCompare(b[1]));
  let mode="history",id=companies[0][0],field="working",key="0";
  function history(){
    const rows=d.history.filter(r=>String(r.cik)===id).sort((a,b)=>a.end.localeCompare(b.end));
    exportData.rows=rows;
    const peak=Math.max(1,...rows.map(r=>Math.abs(r[field]??0)));
    return `<section class="card stack">${heading("Quarterly history",tag("SEC · 10-Q"))}
      <div class="row">${select("xrCompany","Selected filing histories",companies,id)}
      ${select("xrField","Measure · USD",[["working","Working capital"],["cash","Cash & equivalents"],["due","Current long-term debt"],["cfo","Quarter operating cash flow"],["freeCash","Quarter free cash flow"]],field)}</div>
      <p>Bars show magnitude relative to this issuer’s peak absolute value. Signed amounts appear beside them. A dash means unavailable. SEC period ends are rounded.</p>
      ${table(["Period","Magnitude","USD","Cash / due","Current ratio","Accepted","Source"],rows.map(r=>[esc(r.end),r[field]==null?"—":`<meter min="0" max="${peak}" value="${Math.abs(r[field])}" aria-label="Absolute USD"></meter>`,fmt(r[field]),fmt(r.cashCoverage),fmt(r.current),esc(r.accepted),link(r)]))}
      ${heading("Cash flow reconciliation")}
      ${table(["Fiscal period","Quarter CFO","Year to date CFO","Quarter capex","Quarter free cash"],rows.map(r=>[esc(r.fy+" "+r.fp),fmt(r.cfo),fmt(r.cfoYtd),fmt(r.capex),fmt(r.freeCash)]))}
      <p>Free cash = operating cash flow less reported capital spending. Cash may be restricted. These selected histories illustrate the research. The database includes all indexed reports.</p></section>`;
  }
  function dna(){
    const rows=d.history.filter(r=>String(r.cik)===id).sort((a,b)=>b.accepted.localeCompare(a.accepted));
    const fields=["current","cashCoverage","interestCover","margin"];
    const anchor=rows.find(r=>fields.filter(k=>r[k]!=null).length>=3);
    const candidates=[];
    if(anchor){
      const used=fields.filter(k=>anchor[k]!=null);
      for(const [peer] of companies){
        if(peer===id)continue;
        const r=d.history.filter(r=>String(r.cik)===peer&&r.accepted<=anchor.accepted&&r.accepted.slice(0,4)===anchor.accepted.slice(0,4))
          .sort((a,b)=>b.accepted.localeCompare(a.accepted))[0];
        if(!r||used.some(k=>r[k]==null))continue;
        const distance=used.reduce((n,k)=>n+Math.abs(Math.asinh(+anchor[k])-Math.asinh(+r[k])),0)/used.length;
        candidates.push({...r,distance});
      }
    }
    const shown=anchor?[anchor,...candidates.sort((a,b)=>a.distance-b.distance)]:[];
    exportData.rows=shown;
    return `<section class="card stack">${heading("Financial DNA",tag("Exploratory"))}
      ${select("xrCompany","Reference issuer",companies,id)}
      <p>Latest reference with at least three available ratios. Compare each peer’s latest filing accepted in the same calendar year by that timestamp. Require every reference ratio. Distance is the mean absolute difference after inverse hyperbolic sine transformation. This selected sample spans industries and cannot predict returns.</p>
      ${candidates.length?"":"<p>ABSTAIN · Insufficient comparable observations.</p>"}
      ${table(["Issuer","Accepted","Distance","Current","Cash / due","Interest cover","Margin","Source"],shown.map(r=>[esc(r.name),esc(r.accepted),fmt(r.distance),...fields.map(k=>fmt(r[k])),link(r)]))}</section>`;
  }
  function study(){
    const s=d.signals[+key];
    exportData.study=d.study;exportData.signal=s;
    return `<section class="card stack">${heading("Did operating cash flow turn positive?",tag("ABSTAIN","gold"))}
      <p>First negative quarter per eligible issuer. Covered means cash equaled or exceeded current long-term debt. Only 10 of 443 next-quarter results were directly observed. No period supports a comparison. For 375 missing Q1 follow-ups, a six-month total awaits duration and scope review.</p>
      ${table(["Signal","Arm","Positive / seen","Missing","Wilson 95%","Missing extremes"],d.study.flatMap((g,i)=>g.map((a,j)=>[i?"2014":"2011–13",["Covered","Below","All"][j],a.observed?a.positive+" / "+a.observed:"—",a.missing,range(a.interval),range(a.bounds)])))}
      ${select("xrKey","Inspect a signal",d.signals.map((r,i)=>[String(i),r.name+" · "+r.end+(r.positive==null?"":" · observed")]),key)}
      <p>Accepted ${esc(s.accepted)} · ${link(s)} · Follow-up ${link(s,s.follow)}</p>
      ${table(["Cash","Due","Quarter CFO","Next CFO"],[[s.cash,s.due,s.cfo,s.nextCfo].map(fmt)])}</section>`;
  }
  function debt(){
    exportData.rows=d.reviews;
    return `<section class="card stack">${heading("Debt review",tag("INVESTIGATE","gold"))}
      <p>Of 3,030 reports lacking the exact debt tag, 59 also passed the borrowing and repayment filters. Original cohorts remain frozen. Separate lines need independent review. Estimates are excluded.</p>
      ${table(["Issuer","Period","Status","USD","Estimated USD","Basis","10-K"],d.reviews.map(r=>[esc(r.name),esc(r.actualEnd||r.end),esc(r.status),fmt(r.usd),fmt(r.estimate),esc(r.note||"—"),link(r)]))}</section>`;
  }
  function audit(){
    exportData.rows=[...d.exceptions,...d.previous];
    return `<section class="card stack">${heading("Balance sheet exceptions",tag("INVESTIGATE","gold"))}
      <p>Assets less liabilities and equity. Unequal tags can reflect scope or tagging differences. No inference of misconduct. ${fmt(d.counts.balanceDifference)} original quarterly reports had both totals.</p>
      ${table(["Form","Issuer","Period","Difference · USD","Filing"],exportData.rows.map(r=>[r.difference==null?"10-Q":"10-K",esc(r.name),esc(r.end),fmt(r.difference??(r.assets-r.balance)),link(r)]))}</section>`;
  }
  function draw(focus){
    exportData={mode,field,protocol:d.protocol,tradeEligible:false,archives:d.hashes,tags:d.tags};
    main.innerHTML=title("Financial X-Ray","SEC financial statements · 2011–15 packages",button("export",ico("download")+" Export view"))+
      `<div id="xrLab" class="gridy"><div class="metrics">${metric("Original 10-Qs",fmt(d.forms["10-Q"].indexed),"SEC archive")}
      ${metric("Issuers",fmt(d.entities),"Distinct CIKs")}${metric("Quarter CFO",fmt(d.counts.cfo),"Direct observations")}${metric("YTD CFO",fmt(d.counts.cfoYtd),"Includes first quarters")}</div>
      ${select("xrMode","Workspace",[["history","Issuer history"],["dna","Financial DNA"],["study","Recovery test"],["debt","Debt review"],["audit","Balance exceptions"]],mode)}
      ${({history,dna,study,debt,audit})[mode]()}</div>`;
    for(const [k,fn] of Object.entries({xrMode:v=>mode=v,xrCompany:v=>id=v,xrField:v=>field=v,xrKey:v=>key=v})){
      const el=$("#"+k);
      if(el)el.onchange=()=>{fn(el.value);draw(k);};
    }
    if(focus)$("#"+focus)?.focus();
  }
  draw();
}
