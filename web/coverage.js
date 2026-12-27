"use strict";
function coverageLab(){
  const d=globalThis.EquitAI.coverage, studies=d.studies;
  const select=(id,label,options,v)=>`<label>${label}<select id="${id}">${choose(options,v)}</select></label>`;
  const cite=(url,name)=>`<a href="${esc(url)}" target="_blank" rel="noopener noreferrer">${esc(name)} ↗</a>`;
  const filing=(cik,acc)=>acc?cite("https://www.sec.gov/Archives/edgar/data/"+cik+"/"+acc.replaceAll("-","")+"/"+acc+"-index.htm",acc):"Unmatched";
  const labels=[["A","A · Original Q1"],["B","B · All quarters, December 31"],["C","C · All fiscal ends"],["D","D · Continuing operations sensitivity"]];
  const range=a=>a?a.map(n=>pct(n,1)).join(" – "):"—";
  let mode="flow",code="C",scope="all",key="",shares=1000;
  function flow(s){
    const a=s.stages[0],last=s.stages.at(-1);
    const gates=s.stages.filter(x=>x.kind==="data").sort((x,y)=>y.removed-x.removed);
    const missing=s.stages.find(r=>r.label==="Current long-term debt reported").removed;
    return `<section class="card stack">${heading("From filings to evidence",tag("Study "+code))}
      <div class="metrics">${metric("Annual reports",num(a.n,0),"After duplicate controls")}
      ${metric("Filing CIKs",num(a.entities,0),"Distinct SEC identifiers")}
      ${metric("First signals",last.n,s.new+" outside study A")}
      ${metric("Outcome known",s.groups.reduce((n,g)=>n+g.observed,0),"Next operating cash flow")}</div>
      <p>US business addresses · SIC 1000–5999 · SEC packages 2011–15. Each step uses the survivors of the previous step. Bars show the share of starting reports.</p>
      ${s.stages.map((r,i)=>`<div><div class="split"><span>${esc(r.label)}</span><b>${num(r.n,0)} · ${num(r.entities,0)} CIKs</b></div>
      <svg role="img" aria-label="${esc(r.label)} · ${r.n} reports" width="100%" height="9"><rect width="100%" height="9" rx="3" fill="currentColor" opacity=".07"/><rect width="${r.n*100/a.n}%" height="9" rx="3" fill="${r.kind==="data"?"#db9c42":"#16b89e"}"/></svg>
      ${i?`<div class="small">${num(r.removed,0)} removed · ${r.kind==="data"?"missing or ambiguous evidence":esc(r.kind)}</div>`:""}</div>`).join("")}
      ${heading("Where to look next")}
      ${table(["Field required","Reports lost"],gates.map(r=>[esc(r.label),num(r.removed,0)]))}
      ${code==="A"?"<p>Choose B or C to inspect alternate tags in the expanded archive.</p>":`<p>${num(missing,0)} negative operating cash flow reports lack unambiguous current long-term debt. These overlapping leads are for review only.</p>
      ${table(["Alternative tag","Reports"],Object.entries(s.leads).map(([k,n])=>[esc(d.concepts[k][0]),n]))}`}
      </section>`;
  }
  function compare(s){
    const groups=scope==="all"?s.groups:s.newGroups;
    return `<section class="card stack">${heading("Positive cash flow one year later",tag("ABSTAIN","gold"))}
      ${select("cvScope","Sample",[["all","All eligible"],["new","CIKs outside study A"]],scope)}
      <p>Coverage means annual long-term borrowing equaled or exceeded principal repayments. The denominator below includes only observed follow-ups.</p>
      ${table(["Period","Coverage","Positive","Missing","95% Wilson","Missing extremes"],groups.map((g,i)=>[i<2?"2010–12":"2013",i%2?"Below":"Covered",g.observed?g.positive+" / "+g.observed:"—",g.missing,range(g.interval),range(g.bounds)]))}
      <p>Minimum 30 observed per group in each period. No design clears this gate. D substitutes continuing operations where total operating cash flow is absent. It is a separate sensitivity test.</p>
      ${heading("All designs · counts")}
      ${table(["Study","Signals","Observed","New CIKs"],studies.map((x,i)=>[labels[i][1],x.signals.length,x.groups.reduce((n,g)=>n+g.observed,0),x.new]))}
      <p>Figures reflect reporting coverage, selection and fiscal timing. No trade, bankruptcy or profitability conclusion.</p></section>`;
  }
  function inspect(s){
    const r=s.signals.find(x=>x.acc===key)||s.signals[0];
    key=r.acc;
    exportData={mode,code,signal:r,protocol:d.protocol,tradeEligible:false};
    return `<section class="card stack">${heading("Filing record",tag(r.status))}
      ${select("cvRecord","Signal and period end",s.signals.map(x=>[x.acc,x.name+" · "+x.end]),key)}
      <p>CIK ${r.cik} · SEC acceptance ${esc(r.accepted)} · ${filing(r.cik,r.acc)}</p>
      ${lines(["Operating cash flow","Current long-term debt","Long-term borrowing","Principal repayments"].map((n,i)=>[n,usd(r.inputs[i],0)]))}
      <p>${r.proxySignal?"Continuing operations proxy":"Total operating cash flow"} · ${r.funded?"Borrowing covered repayments":"Borrowing below repayments"}</p>
      ${heading("Subsequent evidence")}
      ${lines([["Next cash flow",r.nextCfo==null?"Unknown":usd(r.nextCfo,0)]])}
      <p>${filing(r.cik,r.follow)} · ${r.proxyOutcome?"Continuing operations proxy":esc(r.status)}</p>
      <p>Unmatched reports do not establish bankruptcy. Inspect original units and reporting scope in EDGAR. The SQLite archive retains the reported taxonomy and accession.</p>
      </section>`;
  }
  function identity(){
    const e=d.security,units=shares*(e.initialTenThousandths+e.additionalTenThousandths)/10000;
    exportData={mode,shares,approximateUnits:units,source:e,tradeEligible:false};
    return `<section class="card stack">${heading("One CIK, two securities",tag("AMR · 6201"))}
    <div class="metrics">${metric("Canceled common","AAMRQ","OTCQB")}${metric("Successor common","AAL","NASDAQ")}${metric("Reorganization",e.date,"No continuous price splice")}</div>
    <p>The old common was canceled. Eligible holders received distributions of successor shares. Reconstruct units separately from market value.</p>
    <label>Hypothetical original shares<input type="number" id="cvShares" min="1" max="10000000" step="1" value="${shares}"></label>
    ${lines([["Initial · approximately 0.0665 each",num(shares*665/10000,4)],["Additional · approximately 0.6776 each",num(shares*6776/10000,4)],["Approximate shares through "+e.until,num(units,4)],["Final monetary recovery","Unresolved"]])}
    <p>Rounded distribution ratios. No assumption about fractional settlement or later distributions. ${e.sources.map(x=>cite(x.url,x.acc)).join(" · ")}</p>
    <p>${num(d.aliases,0)} CIKs have multiple reported name strings. Spelling differences and reorganizations require separate review.</p></section>`;
  }
  function sources(){
    exportData={mode,concepts:d.concepts,sources:d.sources,forms:d.forms,tradeEligible:false};
    return `<section class="card stack">${heading("SEC archive · 2011–15")}
      <div class="metrics">${Object.entries(d.forms).map(([k,v])=>metric(esc(k),num(v,0),k==="10-K"?"Annual facts":"Index only")).join("")}</div>
      <p>${num(d.filers,0)} distinct CIKs. ${d.excludedDuplicates} duplicate annual reports excluded. ${d.conflicts} reports with withheld facts. ${d.mismatches} unequal balance totals for review.</p>
      ${table(["Concept","Quarters","Treatment"],Object.values(d.concepts).map(([name,q,note])=>[esc(name),q||"Instant",esc(note)]))}
      <p>Reprocessed SEC snapshots. Download links open large ZIPs. Export the view for SHA-256 receipts.</p>
      ${table(["Package","Reports","Size"],Object.entries(d.sources).map(([k,x])=>[cite(x.url,k),num(x.records,0),num(x.bytes/1048576,1)+" MiB"]))}</section>`;
  }
  function draw(focus){
    const s=studies.find(x=>x.code===code);
    exportData={mode,scope,code,study:s,protocol:d.protocol,tradeEligible:false};
    main.innerHTML=title("Coverage lab","Historical research · 2010–15",button("export",ico("download")+" Export view"))+
      `<div id="coverageLab" class="gridy"><div class="row">${select("cvMode","Workspace",[["flow","Coverage waterfall"],["compare","Study comparisons"],["inspect","Filing explorer"],["identity","Security history"],["sources","Sources & definitions"]],mode)}
      ${["flow","compare","inspect"].includes(mode)?select("cvStudy","Study",labels,code):""}</div>
      ${({flow,compare,inspect,identity,sources})[mode](s)}</div>`;
    for(const [id,fn] of Object.entries({cvMode:v=>mode=v,cvStudy:v=>code=v,cvRecord:v=>key=v,cvShares:v=>shares=+v,cvScope:v=>scope=v})){
      const el=$("#"+id);
      if(el)el.onchange=()=>{if(el.value&&el.reportValidity())fn(el.value);draw(id);};
    }
    if(focus)$("#"+focus)?.focus();
  }
  draw();
}
