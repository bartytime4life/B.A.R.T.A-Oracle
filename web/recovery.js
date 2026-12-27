"use strict";
function recovery(){
  const d=globalThis.EquitAI.recovery;
  const select=(id,label,options,x)=>`<label>${label}<select id="${id}">${choose(options,x)}</select></label>`;
  const cite=(url,text)=>`<a href="${esc(url)}" target="_blank" rel="noopener noreferrer">${esc(text)} ↗</a>`;
  const filing=(cik,acc)=>cite("https://www.sec.gov/Archives/edgar/data/"+cik+"/"+acc.replaceAll("-","")+"/"+acc+"-index.htm",acc);
  const ratio=r=>r.observed?pct(r.positive/r.observed,1):"—";
  const range=a=>a?a.map(v=>pct(v,1)).join(" – "):"—";
  let mode="study",period="Development",flag="funded",day="2014-02-13",issuer="YRC";
  function study(){
    const g=d.groups.find(x=>x.period===period&&x.flag===flag);
    const rows=d.signals.filter(x=>(x.year===2013)===(period==="Replication"));
    const extra=d.supplement[period==="Replication"?1:0];
    const labels=flag==="funded"?["Borrowing ≥ repayments","Borrowing < repayments"]:["Cash ≥ current debt","Cash < current debt"];
    exportData={mode,protocol:d.protocol,tradeEligible:false,group:g,sensitivity:flag==="funded"?extra:null,rows,sources:d.receipts};
    return `<section class="card stack">
    ${heading("Did operating cash flow turn positive?",tag("ABSTAIN","gold"))}
    <div class="metrics">${metric("Annual reports",num(d.reports,0),"FY2010–14 · SEC Q1")}
    ${metric("Filing entities",num(d.entities,0),"Distinct CIKs")}
    ${metric("First qualifying reports",d.signals.length,"Across both periods")}
    ${metric("Observed here",g.base.observed+" / "+g.base.n,g.base.missing+" unresolved")}</div>
    <div class="row">${select("rcPeriod","Signal cohort",[["Development","FY2010–12"],["Replication","FY2013 replication"]],period)}
    ${select("rcFlag","Comparison",[["funded","Long-term borrowing"],["liquid","Cash coverage"]],flag)}</div>
    <p>Starting with negative annual operating cash flow, we check for positive cash flow one year later. Borrowing is a funding proxy. It cannot establish which obligations were refinanced.</p>
    ${[g.yes,g.no].map((r,i)=>`<div class="split"><b>${labels[i]}</b><span>${r.positive} / ${r.observed} · ${ratio(r)}</span></div>
      ${r.observed?`<svg role="img" width="100%" viewBox="0 0 500 16" aria-label="${labels[i]} recovery rate and 95% Wilson interval"><rect width="500" height="16" rx="5" fill="currentColor" opacity=".07"/><rect width="${500*r.positive/r.observed}" height="16" rx="5" fill="${i?"#ce9436":"#12ae98"}"/><path d="M${500*r.interval[0]} 3v10m0 -5H${500*r.interval[1]}m0 -5v10" stroke="currentColor" stroke-width="1.5"/></svg>`:""}`).join("")}
    ${table(["Group","Nonpositive","Missing","95% Wilson","Missing extremes"],[g.yes,g.no,g.unknown,g.base].map((r,i)=>[[...labels,"Unknown","Overall"][i],r.nonpositive,r.missing,range(r.interval),range(r.bounds)]))}
    <p>Lines mark uncertainty among observed reports. Extremes count every missing outcome as either a failure or a success. Neither period meets the 30-per-arm minimum. No stock return or survival inference.</p>
    ${flag==="funded"?`<p><b>Separate filing check</b> · Adding negative cash flows from ${period==="Replication"?"three continuing-operations disclosures":"two late reports"} gives ${extra.yes.positive}/${extra.yes.observed} versus ${extra.no.positive}/${extra.no.observed}. Acquisitions and Chapter 11 stay unscored. The frozen comparison above is unchanged.</p>`:""}
    <details><summary>Inspect ${rows.length} historical signals</summary>${table(["Issuer","FY","Group","Original","Next operating cash flow","Follow-up"],rows.map(r=>[esc(r.name),r.year,r[flag]==null?"Unknown":labels[r[flag]?0:1],filing(r.cik,r.accession),r.nextCfo==null?"Unknown":usd(r.nextCfo,0),r.follow?filing(r.cik,r.follow):"—"]))}</details>
    <p>SEC reprocessed data · ${Object.entries(d.receipts).map(([y,r])=>cite(r.url,"FY"+y+" ZIP")).join(" · ")}. Retrospective only. Five separately checked cash flows and corporate exits are in the timeline and excluded from the frozen outcome calculation.</p>
    </section>`;
  }
  function replay(){
    const all=d.events.filter(e=>issuer==="All"||e.name===issuer);
    const visible=all.filter(e=>e.available<=day);
    const next=all.find(e=>e.available>day);
    const prev=all.filter(e=>e.available<day).at(-1);
    exportData={mode,tradeEligible:false,asOf:day,issuer,events:visible,protocol:d.protocol};
    return `<section class="card stack">${heading("Financing and exit disclosures",tag("Historical","gold"))}
    <div class="row">${select("rcCompany","Subject",["All",...new Set(d.events.map(e=>e.name))].map(n=>[n,n]),issuer)}
    <label>Through date<input type="date" id="rcDay" min="2012-01-01" max="2015-12-31" value="${day}"></label>
    <button id="rcBack" ${prev?"":"disabled"}>← Earlier</button><button id="rcNext" ${next?"":"disabled"}>Next disclosure →</button></div>
    <p>Shows reviewed filings through the later of acceptance day and filing day. Event dates can precede public disclosure. Annual review dates mark period ends. This archive cannot certify intraday availability.</p>
    ${visible.length?visible.slice().reverse().map(e=>`<article class="card stack">
    ${heading(esc(e.name)+" · "+esc(e.state),tag(e.available))}
    <p>${esc(e.detail)}</p>
    <div class="small">Event or period ${e.day} · Accepted ${e.accepted} ET · Filed ${e.filed} · ${cite(e.url,e.accession)}</div>
    </article>`).join(""):"No reviewed filing by this date."}
    </section>`;
  }
  function draw(focus){
    main.innerHTML=title("Recovery lab","Financing evidence · historical research",button("export",ico("download")+" Export view"))+
      `<div class="gridy" id="recoveryLab"><div class="row">${select("rcMode","Research view",[["study","Cash-flow recovery"],["replay","Disclosure timeline"]],mode)}</div>${mode==="study"?study():replay()}</div>`;
    for(const [id,set] of Object.entries({rcMode:v=>mode=v,rcFlag:v=>flag=v,rcPeriod:v=>period=v,rcCompany:v=>issuer=v,rcDay:v=>day=v})){
      const el=$("#"+id);
      if(el)el.onchange=()=>{if(el.value&&el.reportValidity())set(el.value);draw(id);};
    }
    for(const [id,forward] of [["rcNext",true],["rcBack",false]]){
      const el=$("#"+id);
      if(el)el.onclick=()=>{
        const choices=d.events.filter(e=>(issuer==="All"||issuer===e.name)&&(forward?e.available>day:e.available<day));
        day=choices.at(forward?0:-1).available;
        draw(id);
      };
    }
    if(focus)$("#"+focus)?.focus();
  }
  draw();
}
