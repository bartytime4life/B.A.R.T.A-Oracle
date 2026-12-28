"use strict";
// Incremental shocks are cash sensitivities in whole USD. Excluded sources are
// never assumed drawable. The annual maturity bucket has no assumed due day.
const radarFields={
  roll:["Principal refinanced","%",100,10,0], draw:["Accessible line used","%",100,10,0],
  liquid:["Reported cash usable","%",100,5,100], haircut:["Collateral haircut","%",100,5,0],
  rate:["Rate increase"," bp",500,100,0], floating:["Floating share proxy","%",100,1,50],
  sales:["Revenue decline","%",50,10,0], costs:["Extra costs / sales","%",20,1,0],
  delay:["Collection delay"," days",90,5,0], defaults:["Extra credit losses / sales","%",10,1,0]
};
function liquidityScenario(r,p){
  for(const [k,[,,max,step]] of Object.entries(radarFields))
    if(!Number.isInteger(p[k])||p[k]<0||p[k]>max||p[k]%step) throw Error("Invalid scenario input");
  const missing=[];
  const need=(value,label)=>{
    if(!Number.isSafeInteger(value))missing.push(label);
  };
  need(r.cash,"cash");need(r.cfo,"operating cash");need(r.capex,"capital expenditure");
  if(p.sales||p.delay||p.defaults||p.costs)need(r.revenue,"revenue");
  if(p.draw)need(r.facility,"reviewed facility");
  if(p.rate&&p.floating){need(r.current,"current debt");need(r.long,"long-term debt");}
  if(missing.length)return {state:"ABSTAIN",missing};
  const cash=Math.round(r.cash*p.liquid/100);
  const draw=p.draw?Math.round(r.facility*p.draw/100*(1-p.haircut/100)):0;
  const interest=p.rate&&p.floating?Math.round((r.current+r.long)*p.floating/100*p.rate/10000):0;
  const sales=p.sales?Math.round(r.revenue*p.sales/100*.3):0;
  const costs=p.costs?Math.round(r.revenue*p.costs/100):0;
  const delay=p.delay?Math.round(r.revenue*(1-p.sales/100)*p.delay/365):0;
  const defaults=p.defaults?Math.round(r.revenue*p.defaults/100):0;
  const flow=r.cfo-r.capex-interest-sales-costs-defaults;
  const funds=cash+draw-delay, burn=Math.max(0,-flow);
  const due=r.schedule[0], principal=Number.isSafeInteger(due)?Math.round(due*(1-p.roll/100)):null;
  const balance=principal===null?null:funds+flow-principal;
  return {state:balance===null?"ABSTAIN":balance<0?"INVESTIGATE":"ANSWER",
    cash,draw,interest,sales,costs,defaults,delay,flow,principal,balance,
    gap:balance===null?null:Math.max(0,-balance),
    months:funds<=0?0:burn?12*funds/burn:null};
}

function radar(){
  const d=globalThis.EquitAI.liquidity;
  const names={YELL:"Yellow",SAVE:"Spirit Airlines",PTRA:"Proterra",HTZ:"Hertz",DAL:"Delta Air Lines",LUV:"Southwest",JBLU:"JetBlue",AAL:"American Airlines",UAL:"United Airlines",JBHT:"J.B. Hunt",ODFL:"Old Dominion",CAR:"Avis Budget"};
  const money=v=>Number.isFinite(v)?usd(v/1e6,1)+"m":"—";
  const ratio=(a,b)=>Number.isFinite(a)&&b>0?num(a/b,2)+"×":"—";
  const change=(a,b)=>a==null||b==null?null:a-b;
  const link=(o,label)=>'<a href="'+esc(o.url)+'" target="_blank" rel="noopener noreferrer">'+esc(label)+' ↗</a>';
  const matched=d.test.matched, model=d.test.model;
  const keys={cashDown:"Cash fell",negativeCfo:"Operating outflow",yearOne:"Year 1 > cash",twoYears:"Years 1 + 2 > cash",combined:"Cash fell + years 1–2 > cash",strict:"Three warnings",two:"At least two",problem:"Problem assets up",loss:"Losses up",cashDebt:"Cash / debt fell",both:"Problem assets + cash / debt"};
  const matrix=o=>table(["Rule","Caught","Missed","False alerts","Correct negatives","Excluded","Precision","Recall","FPR","FNR"],
    Object.entries(o).map(([k,s])=>[keys[k],s.tp,s.fn,s.fp,s.tn,s.missing,pct(s.precision,1),pct(s.recall,1),pct(s.fpr,1),pct(s.fnr,1)]));
  const byKey=k=>d.rows.find(r=>r.key===k);
  let r=byKey("YELL2022"),p={},h=365;
  const summary=(row)=>{
    const [a,b]=row.schedule;
    if([a,b,row.cash,row.prior.cash].some(x=>x==null))return "ABSTAIN";
    return row.cash<row.prior.cash && a+b>row.cash?"INVESTIGATE":"No flag";
  };
  function reset(){
    p=Object.fromEntries(Object.entries(radarFields).map(([k,a])=>[k,a[4]]));
    if(r.fixedPct!=null)p.floating=100-r.fixedPct;
  }
  function update(){
    const s=liquidityScenario(r,p);
    const out=document.getElementById("radarResult");
    out.innerHTML=s.missing?tag("ABSTAIN","gold")+" Missing "+s.missing.join(", "):
      `<div class="radarStats">${metric("12-month gap",money(s.gap),s.principal===null?"Principal unavailable":s.state,s.gap?"red":"")}
      ${metric("Operating runway",s.months==null?"No burn":s.months>12?">12 mo":num(s.months,1)+" mo","Before principal payments")}
      ${metric("Stressed annual flow",money(s.flow),"After investment and shocks",s.flow<0?"red":"green")}</div>
      <details><summary>Cash bridge · USD millions</summary>${lines([["Usable cash",money(s.cash)],["Line draw",money(s.draw)],["Collection delay",money(-s.delay)],["Baseline cash after investment",money(r.cfo-r.capex)],["Additional interest",money(-s.interest)],["Lost contribution",money(-s.sales)],["Additional expenses",money(-s.costs)],["Credit loss",money(-s.defaults)],["Principal to fund",money(s.principal)],["Ending cash",money(s.balance)]])}</details>`;
    exportData={researchOnly:true,tradeEligible:false,release:d,selected:r.key,scenario:{...p},result:s,horizon:h};
  }
  function research(){
    const scores=d.test.horizons[h];
    document.getElementById("radarScores").innerHTML=matrix(scores)+
      '<p>Combined warning lead times · '+(scores.combined.leads.map(([k,n])=>esc(k)+" · "+n+" days").join(" / ")||"No detected cases")+'</p>'+
      '<p>False alerts · '+(d.rows.filter(x=>summary(x)==="INVESTIGATE" && (!x.event || (Date.parse(x.event.day)-Date.parse(x.report.filed))/86400000>h)).map(x=>link(x.report,x.key)).join(" · ")||"None")+'</p>';
    update();
  }
  function render(){
    const {report,schedule:a}=r, peak=Math.max(1,...a.filter(Number.isFinite));
    const wc=change(r.assets,r.liabilities),old=change(r.prior.assets,r.prior.liabilities);
    const history=d.rows.filter(x=>x.symbol===r.symbol);
    const metrics=model.metrics;
    const known=history.filter(x=>x.report.filed<=report.filed);
    const bar=a.map((v,i)=>`<div class="radarBar"><b>${money(v)}</b><div><i style="height:${v==null?0:100*v/peak}%"></i></div><span>${i===5?"Later":"Year "+(i+1)}</span></div>`).join("");
    main.innerHTML=title("Distress radar","Historical research · reported USD · live trading disabled",button("export",ico("download")+" Export study"))+
    `<div id="radarLab" class="gridy">
    <div class="split"><div class="row"><label>Company<select id="radarName">${choose(Object.entries(names),r.symbol)}</select></label>
    <label>Annual filing<select id="radarDate">${choose(history.map(x=>[x.key,x.report.filed]),r.key)}</select></label></div>
    <div>${tag(summary(r),"gold")} · ${esc(r.sector)} · period end ${report.period}</div></div>
    <div class="metrics">
    ${metric("Reported cash",money(r.cash),"Prior "+money(r.prior.cash))}
    ${metric("Operating cash",money(r.cfo),"Prior "+money(r.prior.cfo))}
    ${metric("Cash after investment",money(change(r.cfo,r.capex)),"Operating cash − capex")}
    ${metric("Cash / 2-year principal",ratio(r.cash,a[0]==null||a[1]==null?null:a[0]+a[1]),"No assumed refinancing")}</div>
    <div class="columns equal"><section class="card stack">
    ${heading("Principal due",tag("From period end"))}
    <div class="radarBars" role="group" aria-label="Principal by annual bucket">${bar}</div>
    <p>Missing buckets show —. No 30, 90 or 180-day allocation inferred. Annual amounts can already be partly due when the filing arrives.</p>
    ${source(link(report,"SEC 10-K · "+report.filed)+" · accepted "+report.accepted+" · CIK "+r.cik)}
    </section>
    <section class="card stack">${heading("Funding access",tag(r.warning?"Note reviewed":"XBRL only","gold"))}
    ${lines([["Disclosed restricted balance",money(r.restricted)],["Short-term investments",money(r.investments)],["Tagged remaining capacity",money(r.capacity)],["Reviewed draw scenario ceiling",money(r.facility)]])}
    <p>${esc(r.warning||"Access conditions have not been verified. No facility proceeds included.")}</p>
    <small>Cash is a consolidated proxy. Restricted balances and investments are never added. A draw ceiling is conditional.</small></section></div>
    <section class="card stack">${heading("Survival simulator",tag("Hypothetical","gold"))}
    <div class="row"><button id="radarReset">Reset · no rollover</button><button id="radarShock">Combined shock</button></div>
    <div id="radarResult" aria-live="polite"></div>
    <div class="radarInputs">${Object.entries(radarFields).map(([k,[label,unit,max,step]])=>
      `<label>${label} <output id="rv-${k}">${p[k]}${unit}</output><input type="range" min="0" max="${max}" step="${step}" value="${p[k]}" data-risk="${k}" aria-label="${label}" aria-describedby="rv-${k}" ${(k==="draw"||k==="haircut")&&r.facility==null?"disabled":""}></label>`).join("")}</div>
    <small>Starting at the balance sheet date. No refinancing or line draw by default. Runway assumes uniform burn before principal. The gap includes the year-one bucket. Neither estimates default probability.</small>
    <details><summary>Assumptions and debt service</summary><p>Repeat annual operating cash less capital spending. Lost sales reduce cash by 30% of lost revenue. Apply incremental expenses and credit losses to original revenue. Delay a proportion of remaining sales once. Apply incremental interest to the selected floating share of current plus noncurrent long-term debt. Default share is 50% when unknown. Haircut applies to the requested line draw only. No additional fees, taxes, asset sales or interest on new borrowing modeled. Negative ending cash is a funding need.</p>
    ${lines([["Working capital",money(wc)],["Working capital change",money(change(wc,old))],["Payables change",money(change(r.payables,r.prior.payables))],["Commercial paper",money(r.cp)],["Current long-term debt",money(r.current)],["Noncurrent long-term debt",money(r.long)],["Operating profit / interest",ratio(r.income,r.interest)],["CFO / scheduled year-one principal",ratio(r.cfo,a[0])]])}
    <p>Payables growth alone cannot establish supplier arrears. Interest and principal coverage are separate measures. Review the original agreement for covenant definitions.</p></details></section>
    <section class="card stack">${heading("Financial autopsy",tag("As filed"))}
    ${table(["Filing","Cash","Operating cash","Year 1","Year 2","Screen"],known.map(x=>[link(x.report,x.report.filed),money(x.cash),money(x.cfo),money(x.schedule[0]),money(x.schedule[1]),summary(x)]))}
    <p>Investigate when cash fell and the next two annual principal buckets together exceed cash. Missing inputs force abstention. The selector resets assumptions.</p>
    <details><summary>Reveal subsequent outcome and recovery comparison</summary>
    <p>${r.event?link(r.event,"Chapter 11 · "+r.event.day)+" · 8-K filed "+r.event.filed:"No Item 1.03 petition identified through "+r.through+". This is not proof of financial health."}</p>
    ${r.event?"<p>"+link(r.event.subsequent,r.event.subsequent.filed)+" · "+esc(r.event.subsequent.summary)+"</p>":""}
    <p>Delta moved from negative to positive operating cash following pandemic support. Its later filing still triggered a warning. A rebound does not identify the cause or establish a shareholder recovery.</p>
    ${table(["Delta","Cash","Operating cash","Year 1","Year 2","Screen"],["DAL2020","DAL2022"].map(k=>{const x=byKey(k);return [link(x.report,k),money(x.cash),money(x.cfo),money(x.schedule[0]),money(x.schedule[1]),summary(x)]}))}
    </details></section>
    <section class="card stack">${heading("Historical warning tests",tag("ABSTAIN","gold"))}
    <label>Days after annual filing<select id="radarHorizon">${choose([30,90,180,365,730].map(x=>[x,x+" days"]),h)}</select></label>
    <div id="radarScores"></div>
    <p>74 annual reports · 12 selected operating companies · FY 2017–23. Windows count filing observations. Multiple filings can precede the same event. Missing inputs or incomplete follow-up are excluded.</p>
    <details><summary>Same filings · 365 days</summary>${matrix(matched)}
    <p>Proterra lacks a complete maturity pair. The same-filings comparison omits that bankruptcy. Sensitivity to missing filings limits all conclusions.</p></details>
    <details><summary>Lenders · original rules and cash coverage</summary>${matrix(d.lenderTest.matched)}
    <p>Complete comparisons only. Two acquisitions censored. Falling cash relative to borrowings missed two bankruptcies. Lender funding structures differ from operating companies.</p>
    ${table(["Lender","Annual filing","Previous cash","Current cash","Cash / debt fell","Outcome"],d.lenders.map(x=>[esc(x.name),link(x.report,x.report.filed),money(x.cash[1]),money(x.cash[0]),x.falling?"Yes":"No",esc(x.label)]))}</details>
    <details><summary>Sector and period sensitivity · 365 days</summary>
    <p>Combined rule by filing year and sector. Calendar periods describe timing only. The 2024 window contains one filing year.</p>
    ${table(["Group","Detected","Missed","False alerts","Correct negatives","Excluded"],Object.entries({...d.test.sectors,...d.test.eras}).map(([k,v])=>[esc(/^20/.test(k)&&k!=="2024"?k+"–"+(+k+1):k),v.combined.tp,v.combined.fn,v.combined.fp,v.combined.tn,v.combined.missing]))}</details>
    <details><summary>Forward tests and uncertainty</summary>
    ${table(["Logistic model","Brier ↓","Mean estimate","Observed"],Object.entries(metrics).map(([k,x])=>[({cfo:"Operating cash only · ridge",plain:"Expanded · unpenalized",ridge:"Expanded · ridge"})[k],num(x.brier,4),pct(x.mean,1),pct(x.observed,1)]))}
    <p>${model.folds.length} held-out filings across ${model.issuers} issuers. Prior training reports exclude the test company. Expanded models add cash decline and two-year pressure. The approximate 95% issuer bootstrap interval for the Brier change is ${model.deltaInterval.map(x=>num(x,4)).join(" to ")}. It includes zero. No validated improvement.</p></details>
    ${source("SEC submissions and Companyfacts · as-of annual accessions · exact tags, folds, period groups and hashes in export")}
    </section></div>`;
    const el=id=>document.getElementById(id);
    el("radarName").onchange=e=>{r=d.rows.find(x=>x.symbol===e.target.value);reset();render();el("radarName").focus({preventScroll:true});};
    el("radarDate").onchange=e=>{r=byKey(e.target.value);reset();render();el("radarDate").focus({preventScroll:true});};
    el("radarHorizon").onchange=e=>{h=Number(e.target.value);research();};
    const inputs=main.querySelectorAll("[data-risk]");
    function sync(){
      for(const slider of inputs){
        const k=slider.dataset.risk;
        slider.value=p[k];el("rv-"+k).textContent=p[k]+radarFields[k][1];
      }
      update();
    }
    for(const slider of inputs)slider.oninput=()=>{p[slider.dataset.risk]=Number(slider.value);sync();};
    el("radarReset").onclick=()=>{reset();sync();};
    el("radarShock").onclick=()=>{reset();Object.assign(p,{rate:300,sales:20,delay:30,costs:2,defaults:1,liquid:80});sync();};
    research();
  }
  reset();render();
}
if(typeof module!=="undefined")module.exports={liquidityScenario,radarFields};
