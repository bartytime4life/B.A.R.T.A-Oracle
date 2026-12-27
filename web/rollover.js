"use strict";
function capitalAudit(){
  const d=globalThis.EquitAI.rollover, rows=d.rows;
  const select=(id,name,options,val)=>`<label>${name}<select id="${id}">${choose(options,val)}</select></label>`;
  const cite=(r,label)=>`<a href="${esc(r.url)}" target="_blank" rel="noopener noreferrer">${esc(label)} ↗</a>`;
  const report=k=>rows.find(r=>r.issuer===k&&r.year===2014);
  const cash=v=>v==null?"Undisclosed":usd(v,0);
  const p=v=>num(v,2)+"%";
  let mode="study",rule=0,bp=25,yr=2014,id=rows.find(r=>r.issuer==="ODFL"&&r.year===2011).accession;
  function study(){
    const a=d.cases.find(c=>c.rule===rule&&c.bp===bp).annual.find(x=>x.year===yr);
    const sample=rows.filter(r=>r.year===yr-2);
    const [hold,exit,half,match,delta,selection]=a.pct;
    exportData={mode,tradeEligible:false,rule,bp,year:yr,results:a,
      columns:["held","exit","half","matched","exit minus held","exit minus matched"],
      unit:"percent or percentage points",sample,sourceReports:sample.map(r=>report(r.issuer)),
      protocol:d.protocol,images:d.images};
    return `<section class="card stack">
      ${heading("Did the warning protect capital?",tag("ABSTAIN","gold"))}
      <div class="row">${select("raYear","Return year",[[2013,2013],[2014,2014]],yr)}
      ${select("raRule","Warning",[[0,"≥30% due in years 1–2"],[1,"≥20% due in year 1"]],rule)}
      ${select("raCost","Cost per side",[0,10,25,50].map(b=>[b,b+" bp"]),bp)}</div>
      <div class="metrics">${metric("Eligible",a.n+" / 8","FY"+(yr-2)+" schedules")}
      ${metric("Warnings",a.warnings,a.missed+" missed gains")}
      ${metric("Exit vs hold",num(delta,2)+" pp",a.protected+" losses avoided")}
      ${metric("Exit vs equal cash",num(selection,2)+" pp","Selection effect")}</div>
      ${table(["Policy","Annual proxy","Per $10,000"],[["Keep holdings",hold],["Exit warned",exit],["Reduce by half",half],["Same cash across all",match]].map(([name,v])=>[name,p(v),usd(10000+100*v,2)]))}
      <p>Existing holder at December ${yr-1} through December ${yr}. Equal weights. Switched dollars earn zero and incur two compounded charges. The equal-cash control spreads the same reduction over every company.</p>
      <p>${a.warnings?"All flagged names rose. No evidence of protection in this sample.":"No eligible warnings. This period cannot distinguish policies."} Annual issuer total returns are rounded proxies. No executable prices, taxes or measured spreads. Four issuers across two years. No pooled estimate.</p>
      ${heading("All eight candidates")}
      ${table(["SEC filing","Warning","Return","Evidence"],sample.map(r=>[cite(r,r.issuer+" · "+r.year),r.flags?(r.flags[rule]?"Yes":"No"):"—",r.pair?p(100*(r.pair[1]/r.pair[0]-1)):"—",r.pair?cite(r.issuer==="UAL"?d.images.UAL0:report(r.issuer),"FY14 graph"):esc(r.reason)]))}
      ${rule===0&&bp===25?`<details><summary>Remove one issuer · exit minus equal cash</summary>${lines(Object.entries(d.sensitivity).map(([k,x])=>[esc(k),num(x.find(z=>z.year===yr).pct[5],2)+" pp"]))}</details>`:""}
      <p>SEC annual reports · retrospective through 2015. Survivorship and missing outcomes limit this comparison. No model promotion.</p></section>`;
  }
  function audit(){
    const r=rows.find(x=>x.accession===id), amounts=r.leases||r.usd;
    const f=r.facilityReview;
    exportData={mode,tradeEligible:false,review:r,protocol:d.protocol,followUp:report(r.issuer)};
    return `<section class="card stack">${heading("Schedule reconciliation",cite(r,"SEC original"))}
      <p>32 reports · 23 original schedules + 3 recovered · 3 partial · 3 report no long-term debt. Lease commitments remain separate.</p>
      <div class="row">${select("raReport","Report",rows.map(x=>[x.accession,x.issuer+" "+x.year+" · "+x.status]),id)}</div>
      <p>${esc(r.scope)} · ${r.filed} · ${r.accession}</p>
      ${heading(r.leases?"Lease principal only":"Scheduled principal")}
      ${r.leases||r.flags||r.status==="Partial"?lines(amounts.map((v,i)=>[i===5?"After "+(r.year+5):r.year+1+i,cash(v)])):"No applicable long-term debt ladder."}
      ${r.paid!=null?`<h2>Payments in ${r.year+1}</h2>${lines([["Scheduled",cash(r.usd[0])],["Reported principal paid",cash(r.paid)],["Difference",cash(r.paid-r.usd[0])]])}
      <p>${cite(report("ODFL"),"2014 cash flows")} · aggregate comparison only. ${r.paid===r.usd[0]?"Totals agree.":"Difference unresolved."} Revolver flows excluded.</p>`:""}
      ${f?`<h2>Financing closed before filing</h2>
      <p>The ${f.event} transaction preceded this 10-K. The year-end ladder was already stale. The amounts below use subsequent full-year cash flows.</p>
      ${lines([["2014 ABL and notes paid",cash(f.priorABL+f.notes)],["Other scheduled in 2014 · unassigned",cash(r.usd[0]-f.priorABL-f.notes)],["2015 term principal paid early",cash(f.termDue2015)],["Series A repaid in 2014",cash(f.seriesAPaid)],["Other 2014 repayments",cash(f.totalPaid2014-f.seriesAPaid-f.termDue2015-f.priorABL-f.notes)],["2014 repayments",cash(f.totalPaid2014)],["Replacement term loan",cash(f.issued)],["Debt issuance costs",cash(f.issuanceCosts)]])}
      <p>LIBOR option · ${f.liborFloorBp} bp floor plus ${f.liborMarginBp} bp. Actual election unknown. Repayments exclude accrued interest. Cash uses at closing differ.</p>`:""}
      ${r.issuer==="YELL"?`<p>${cite(report("YELL"),"YRC FY14")} confirms refinancing of prior facilities on February 13, 2014. Individual maturity allocations remain unresolved.</p>`:""}
      <p>Retrospective review · ${esc(r.reason)}. Missing principal never counts as zero.</p></section>`;
  }
  function draw(focus){
    main.innerHTML=title("Capital review","Historical evidence · research only",button("export",ico("download")+" Export view"))+
      `<div class="gridy" id="capitalLab"><div class="row">${select("raMode","Workspace",[["study","After-cost test"],["audit","Filing review"]],mode)}</div>${mode==="study"?study():audit()}</div>`;
    for(const [key,set] of Object.entries({raMode:x=>mode=x,raRule:x=>rule=+x,raYear:x=>yr=+x,raCost:x=>bp=+x,raReport:x=>id=x})){
      const node=$("#"+key);
      if(node)node.onchange=()=>{set(node.value);draw(key);};
    }
    if(focus)$("#"+focus)?.focus();
  }
  draw();
}
