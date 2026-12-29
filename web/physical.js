"use strict";

// All predictions use a fixed rule. The following observation supplies only the label.
function freightExperiment(rows, trade, country) {
  const periods = [], models = ["flat", "persistence", "fleet", "capital", "imports"];
  const annual = year => {
    let total = 0;
    for (let m=1; m<=12; m++) {
      const pair = trade[country]?.[year+"-"+String(m).padStart(2,"0")];
      if (!pair || !Number.isSafeInteger(pair[1]) || pair[1]<0) throw Error("Incomplete trade series");
      total += pair[1];
    }
    if (!Number.isSafeInteger(total) || total<=0) throw Error("Invalid annual imports");
    return total;
  };
  const growth = (x,y) => x/y-1;
  const series = rows.map((row,i) => {
    if (![row.units,row.revenue,row.capital].every(v=>Number.isSafeInteger(v) && v>0) ||
        !Number.isFinite(Date.parse(row.accepted)) ||
        (i && (row.year!==rows[i-1].year+1 || row.accepted<=rows[i-1].accepted)))
      throw Error("Check consecutive filings and measurements");
    return {...row, imports:annual(row.year)};
  });
  for (let i=1;i+1<series.length;i++) {
    const a=series[i-1], b=series[i], c=series[i+1];
    const last=growth(b.revenue,a.revenue);
    const blend = field => (last+growth(b[field],a[field]))/2;
    periods.push({origin:b.accepted,year:c.year,revealed:c.accepted,
      estimates:{flat:0,persistence:last,fleet:blend("units"),capital:blend("capital"),imports:blend("imports")},
      actual:growth(c.revenue,b.revenue)});
  }
  const errors = Object.fromEntries(models.map(k=>[k,periods.length ?
    periods.reduce((total,r)=>total+Math.abs(r.actual-r.estimates[k]),0)/periods.length : null]));
  return {series, periods, errors, verdict:"ABSTAIN", rule:"freight-growth-v1"};
}

const economyState = {ticker:"ODFL",country:"Mexico",year:2025};
function changeEconomy(value) {
  const model=globalThis.EquitAI.physical;
  if (Object.hasOwn(model.companies,value)) economyState.ticker=value;
  else if (Object.hasOwn(model.trade,value)) economyState.country=value;
  else if (/^20(19|2[0-5])$/.test(value)) economyState.year=Number(value);
  else throw Error("Unknown physical research selection");
  physical();
}
function freightPlot(rows) {
  const values=rows.map(r=>["units","revenue"].map(k=>r[k]/rows[0][k]*100));
  const low=Math.floor(Math.min(...values.flat())/10)*10-5;
  const high=Math.ceil(Math.max(...values.flat())/10)*10+5;
  const x=i=>47+565*i/(rows.length-1), y=v=>18+164*(high-v)/(high-low);
  const colors=["accent","blue"];
  let markup="";
  for (let t=low+5;t<high;t+=10)
    markup+='<path d="M40 '+y(t)+'H625" stroke="var(--line)"/><text x="4" y="'+(y(t)+4)+'">'+t+'</text>';
  rows.forEach((r,i)=>markup+='<text y="209" text-anchor="middle" x="'+x(i)+'">'+r.year+'</text>');
  colors.forEach((c,j)=>{
    const points=values.map((v,i)=>x(i)+","+y(v[j])).join(" ");
    markup+='<polyline fill="none" stroke="var(--'+c+')" stroke-width="3" points="'+points+'"/>';
    values.forEach((v,i)=>markup+='<circle cx="'+x(i)+'" cy="'+y(v[j])+'" r="4" stroke="var(--panel)" fill="var(--'+c+')"><title>'+rows[i].year+' · '+(j?'Sales':'Tractors')+' index '+num(v[j],1)+'</title></circle>');
  });
  return '<svg role="img" viewBox="0 0 640 220" width="100%" font-size="12" fill="var(--muted)" aria-label="Owned tractors and revenue since 2018. Figures in the filing table below.">'+markup+'</svg>';
}
let fleetFeed = null;
function fleetPanel(ticker,series,link) {
  const feed=fleetFeed, last=feed?.latest, current=last?.carriers[ticker];
  const state=!connected?"Offline preview":feed?.failed?"Unavailable":!last?"Awaiting baseline":feed.stale?"Stale snapshot":"Local snapshot";
  const events=(feed?.events||[]).filter(e=>e.symbol===ticker);
  const status=feed?.attempt;
  const annual=series.slice(1).map((r,i)=>{
    const diff=r.units-series[i].units;
    return [r.year,r.accepted.slice(0,10),num(r.units,0),sign(diff)+num(diff,0),pct(diff/series[i].units,1),
      diff>0?"Expansion":diff<0?"Contraction":"Unchanged"];
  }).reverse();
  const old=current && Date.parse(last.observed)-Date.parse(current.form)>365*86400000;
  return `<section class="card stack" id="fleetMonitor">
    ${heading("Fleet monitor",tag(state,"gold"))}
    <div class="split"><b>${ticker} · reported power units · latest local census</b>${connected?button("go:physical","Refresh local history"):""}</div>
    ${status?`<p>API attempt · ${esc(status.at)} · ${esc(status.status)}${status.reason?" · "+esc(status.reason):""} · next eligible ${esc(status.due)}</p>`:""}
    ${current?`<p>Observed ${esc(last.observed)}${last.published?" · release "+esc(last.published.slice(0,10)):""} · ${num(current.units,0)} power units · ${num(current.drivers,0)} drivers · MCS-150 ${esc(current.form)}${old?" · Stale form":""}</p>`:
    "<p>No local observations available. The standalone preview cannot read the private fleet journal.</p>"}
    ${events.length?table(["Observed","MCS-150","Power units","Change","Drivers Δ","Review"],events.map(e=>[esc(e.day),esc(e.form),num(e.units,0),sign(e.delta)+num(e.delta,0),num(e.driverDelta,0),esc(e.direction)])):"<p>No recorded changes in this window.</p>"}
    ${source(link("https://data.transportation.gov/d/az4n-8mr2","FMCSA")+" · up to 40 recent changes for this carrier in 366 observations. Same-form revisions require review.")}
    <details open><summary>Annual owned tractors · ${ticker} · through ${series.at(-1).year}</summary>
    ${table(["FY","Filed UTC","Tractors","Change","Growth","Direction"],annual)}
    ${source("SEC annual reports · "+globalThis.EquitAI.physical.companies[ticker].scope+" · excludes FMCSA counts")}</details>
  </section>`;
}

function financingPanel(link,money) {
  const data=globalThis.EquitAI.financing, co=data.colorado, cat=data.cat;
  return `<div class="columns equal" id="equipmentFinance"><section class="card stack">
    ${heading("Equipment financing",tag("Issuer data"))}
    <p>Cat Financial · year-end retail receivables in USD millions</p>
    ${table(["December","Loans","Finance leases"],Object.entries(cat.usdMillions).map(([year,v])=>[year,...v.map(n=>money(n*1e6))]))}
    <p>Balances include existing business. Retail loans include failed sale leasebacks. No link to either carrier is established.</p>
    ${source(link(data.sources.sec.url,"SEC · Finance receivables")+" · 2025 10-K accepted "+cat.accepted)}
    </section><section class="card stack">
    ${heading("Colorado UCC",tag("Sample","gold"))}
    ${metric("Filings with equipment terms",num(co.mentioned,0),num(co.linked,0)+" linked initial UCC filings")}
    ${lines(Object.entries(co.counts).map(([k,v])=>[k,num(v,0)]))}
    <p>Two unordered samples of 50,000 rows. Categories overlap. A mention cannot establish a purchase, current lien, financing amount or statewide trend.</p>
    ${source("Colorado Department of State · public domain · "+link("https://data.colorado.gov/d/wffy-3uut","Filings")+" · "+link("https://data.colorado.gov/d/4am6-w6u4","Collateral")+" · reviewed "+data.asOf)}
  </section></div>`;
}

function qualityPanel(link){
  const d=globalThis.EquitAI.assetQuality;
  const ratio=(a,b)=>a+" / "+(a+b);
  const labels={loss:"Net losses up",late:"Problem assets up",both:"Both up",both10:"Both up ≥10 bp"};
  const cells=Object.entries(labels).map(([key,label])=>{
    const a=d.scores[key],m=d.matched[key];
    return [label,ratio(a.tp,a.fn),ratio(a.fp,a.tn),a.missing,ratio(m.fp,m.tn)];
  });
  const change=pair=>{
    if(!pair)return "Unavailable";
    const delta=pair[0]-pair[1];
    return (pair[1]/100).toFixed(2)+"% → "+(pair[0]/100).toFixed(2)+"% ("+(delta>0?"+":"")+delta+" bp)";
  };
  const reports=rows=>table(["Lender","Annual filing","Net loss rate","Problem measure","Problem rate","365-day outcome"],
    rows.map(r=>[esc(r.name),link(r.report.url,r.report.filed),change(r.loss),esc(r.kind),change(r.late),esc(r.label)]));
  return `<section id="assetQuality" class="card stack">
    ${heading("Do problem loans give earlier warning?",tag(d.verdict,"gold"))}
    <p>Problem asset rates rose before all three Chapter 11 cases. They also rose in 18 of 35 comparison filings. FINOVA’s write-off rate fell as nonaccruing assets rose.</p>
    ${table(["Year-over-year rule","Detected","False alerts","Missing","False alerts · same filings"],cells)}
    <p>The last column compares all rules on the same 22 non-event filings. Two acquisitions are excluded. A 10 basis point rise equals 0.10 percentage points. That threshold is exploratory.</p>
    ${reports(d.rows.filter(r=>r.label==="Chapter 11"))}
    ${source("SEC annual filings · 1999–2025 · 49 reports from eight selected lenders · definitions vary by issuer")}
    <details><summary>Inspect all 49 filings and missing rates</summary>
      <p>Prior → current within each filing. Delinquency, nonaccrual and nonperformance are different measures. A missing rate never counts as zero. Repeated reports from a selected sample cannot establish default probabilities.</p>
      ${reports(d.rows)}
    </details>
  </section>`;
}

function distressPanel(link){
  const d=globalThis.EquitAI.distressStudy, [strict,loose]=d.scores;
  const ratio=(a,b)=>a+" / "+(a+b);
  const marks=r=>r.flags.map((v,i)=>v?["Financing","Debt","Cash"][i]:"").filter(Boolean).join(" · ")||"None";
  const result=r=>r.label==="No observed filing"?"None observed":link(r.event.url,r.label+" · "+r.event.period);
  const pair=a=>a.slice().reverse().map(x=>num(x/1e6,2)).join(" → ");
  return `<section class="card stack" id="distressStudy">
    ${heading("Can lender filings warn of bankruptcy?",tag(d.verdict,"gold"))}
    <p>Watch for falling financing volume, rising borrowings and weaker operating cash flow. Compare each annual report with the prior year, then look forward 365 days for Chapter 11.</p>
    ${lines([["All three · detected",ratio(strict.tp,strict.fn)],["Two or more · detected",ratio(loose.tp,loose.fn)],["Two or more · false alerts",ratio(loose.fp,loose.tn)],["Acquisitions excluded",strict.censored]])}
    <p>The strict rule never fired. Counting only CIT’s long-term debt would create one hit. Including commercial paper removes it. Both acquisitions triggered two warnings.</p>
    ${table(["Lender","Annual filing","Warnings","Outcome"],d.rows.filter(r=>r.event && r.label===r.event.kind).map(r=>[r.name,link(r.report.url,r.report.filed),marks(r),result(r)]))}
    ${source("SEC annual reports and 8-Ks · 1999–2025 annual filing dates · seven selected lenders · repeated observations and mixed financing proxies")}
    <details><summary>Compare rules and inspect all ${d.rows.length} observations</summary>
      <p>Each row counts annual filings. Acquisitions inside the window leave the comparison. An 8-K can arrive after the event. At 180 days there are no bankruptcy cases to test.</p>
      ${table(["Rule","Detected","Missed","False alerts","Correct negatives","Excluded"],d.scores.map(s=>[esc(s.name),s.tp,s.fn,s.fp,s.tn,s.censored]))}
      <p>Prior → current, USD millions. DVI reports percentage growth. Operating cash uses signed levels. Cat and PACCAR use finance receivable purchases. No observed filing means no identified Chapter 11 in the window.</p>
      ${table(["Lender","Filed","Financing","Debt","Operating cash","Warnings","Outcome"],d.rows.map(r=>[r.name,link(r.report.url,r.report.filed),r.volume?pair(r.volume):r.reportedPct+"%",pair(r.debt),pair(r.cash),marks(r),result(r)]))}
    </details>
  </section>`;
}

function returnPanel(link){
  const d=globalThis.EquitAI.returnStudy, t=d.test, base=t.scores.find(s=>s.bps===10);
  const apr=v=>pct(v**(1/t.observations.length)-1,2);
  const tables=Object.entries(d.schedules).map(([key,s])=>{
    const dates=s.records.map(r=>r.day).sort();
    return [link(d.sources[key].url,key==="yrc"?"YRC Worldwide":"Casella Waste"),s.accepted.slice(0,10),
      dates[0],dates.at(-1),s.records.length,s.hold.length];
  });
  const states=[...new Set(Object.values(d.schedules).flatMap(s=>Object.keys(s.counts)))].sort();
  const failures=Object.entries(d.failed).flatMap(([key,f])=>f.cases.map(r=>[
    link(d.sources[key+"bk"].url,key==="yrc"?"Yellow / YRC":"Hertz"),f.petition,
    link(r.filing,r.known.slice(0,10)),r.prior==null?"Review":usd(r.prior/1e6,1)+"m",usd(r.current/1e6,1)+"m",
    r.year,...[r.entry,r.exit].map(m=>link(d.sources[m.source].url,usd(m.cents/100,2))),pct(r.priceNet,2)
  ]));
  const path=(data,color)=>'<polyline fill="none" stroke="var(--'+color+')" stroke-width="3" points="'+
    [1,...data].map((v,i)=>(45+47*i)+','+(205-26*v)).join(" ")+'"/>';
  return `<section class="card stack" id="returnStudy">
    ${heading("Does financing growth predict returns?",tag(d.verdict,"gold"))}
    <p>2014–2025 · compare Caterpillar and PACCAR each December using the last complete pair of annual reports. Hold the faster-growing finance arm’s parent for one calendar year. Dividends reinvested.</p>
    <div class="columns equal"><div>
    <div class="row"><span style="color:var(--accent)">Financing rule</span><span style="color:var(--blue)">Equal weights</span> · growth of $100</div>
    <svg viewBox="0 0 635 238" role="img" aria-label="Value of a hypothetical $100 at 10 basis points per side. Annual values in the table." width="100%" font-size="12" fill="var(--muted)">
    ${[1,2,3,4,5,6,7].map(i=>'<path d="M40 '+(205-26*i)+'H618" stroke="var(--line)"/><text x="2" y="'+(209-26*i)+'">$'+100*i+'</text>').join("")}
    ${[2013,2015,2017,2019,2021,2023,2025].map(y=>'<text text-anchor="middle" x="'+(45+47*(y-2013))+'" y="227">'+y+'</text>').join("")}
    ${path(base.equal.path,"blue")}${path(base.active.path,"accent")}</svg>
    ${source("SEC 10-K total return tables · through Dec 2025 · assumed 10 bp per side")}
    </div><div>${lines([["Financing rule",apr(base.active.wealth)],["Equal weights",apr(base.equal.wealth)],["Correct picks",t.wins+" / "+t.observations.length],["Switches",t.switches]])}
    <p>Annualized after modeled costs. Of ${num(t.paths,0)} possible annual sequences, ${num(t.atLeast,0)} matched or beat the rule. This comparison uses two selected survivors. It cannot establish a market-wide edge.</p></div></div>
    ${table(["Cost per side","Financing rule","Annual 50/50","Hold 50/50","S&P 500 proxy"],t.scores.map(s=>[s.bps+" bp",apr(s.active.wealth),apr(s.equal.wealth),apr(s.hold),apr(s.index)]))}
    <p>One basis point is 0.01%. Entry, changes in holdings and final sale incur costs. Taxes, fund expenses and execution constraints are excluded.</p>
    <details><summary>Inspect financing growth, gross returns and net balances</summary>
    ${table(["Year","CAT growth","PCAR growth","Pick","CAT return","PCAR return","Rule · $100","Equal · $100"],t.observations.map((r,i)=>[r.year,pct(r.signals.CAT,2),pct(r.signals.PCAR,2),r.pick,...["CAT","PCAR"].map(k=>link(d.sources[k+r.inputs[k].report].url,pct(r.factors[k]-1,2))),usd(100*base.active.path[i],2),usd(100*base.equal.path[i],2)]))}
    </details>${source("Financing growth uses same-report comparative figures from two fiscal years before each return year. SEC · reviewed "+d.asOf)}
    </section><section class="card stack" id="historicalUcc">
    ${heading("Historical UCC schedules",tag("Exhibit samples"))}
    ${table(["SEC exhibit","Disclosed UTC","Earliest","Latest","Included","Held"],tables)}
    <p>YRC includes original UCC rows. Casella includes selected Caterpillar Financial and Deere Credit filings. These are historical disclosures with different coverage. No filing counts enter the return model.</p>
    <details><summary>Explore jurisdictions and dates</summary>
    ${table(["Jurisdiction","YRC","Casella"],states.map(k=>[k,d.schedules.yrc.counts[k]??"—",d.schedules.other.counts[k]??"—"]))}
    <p>Delaware 20135162830 is held because its stated filing date follows the search cutoff. Open the SEC exhibits above or export the study for the included identifiers.</p></details>
    ${source("SEC loan agreement schedules · YRC 2014 and Casella 2016 · reviewed "+d.asOf)}</section>
    <section class="card stack" id="failedCases">
    ${heading("Bankruptcy cases",tag("Separate borrower test"))}
    <p>Capital lease obligations incurred by borrowers measure a different activity from lender receivables. Compare these five outcomes separately. Price changes include 10 bp each way and omit distributions, rights and recoveries.</p>
    ${table(["Company","Chapter 11","Signal filed","Prior leases","Leases","Year","Start","End","Net price change"],failures)}
    <p>Yellow’s 2012 report has a nonstandard prior period. Hertz’s 2020 price is a bankruptcy-year observation. Neither series establishes final shareholder recovery or realistic trading liquidity.</p>
    ${source("SEC annual reports, proxy statements and bankruptcy notices · reviewed "+d.asOf)}
    </section>`;
}

function creditPanel(link) {
  const d=globalThis.EquitAI.creditStudy;
  const markets=[["co","Colorado"],["ct","Connecticut"],["or","Oregon"]];
  const sourceLinks=markets.map(([k,name])=>link(d.sources[k+"meta"].url,name)).join(" · ");
  const fmt=x=>num(x,2);
  const estimates=[], audits=[];
  for(const [ticker,issuer] of Object.entries(d.issuers)){
    for(const m of ["revenue","earnings"]){
      const {mae,tests,wins,omitRange,gain}=issuer[m];
      estimates.push([ticker+" · "+m,...["flat","persistence","average","financing"].map(k=>fmt(mae[k])),
        sign(gain)+fmt(gain),wins+" / "+tests.length]);
      audits.push(`<details><summary>${ticker} · ${m} · inspect forecasts</summary>
        ${table(["Origin UTC","Target FY","Training pairs","Financing growth","Mean","Model","Actual"],
          tests.map(t=>[t.origin.slice(0,10),t.target,t.training,fmt(t.signal)+"%",fmt(t.average),fmt(t.financing),fmt(t.actual)]))}
        <p>Gain vs mean when omitting one scored year · ${omitRange.map(fmt).join(" to ")} pp. Using separate annual vintages instead · ${fmt(issuer.crossVintageSensitivity[m])} pp.</p></details>`);
    }
    audits.push(`<details><summary>${ticker} · 15 annual filing pairs</summary>
      ${table(["FY","Parent","Finance arm","Revenue","Earnings","Financing","Prior financing as recast"],
       issuer.history.map(r=>[r.year,link(r.parent.url,r.parent.accepted.slice(0,10)),link(r.subsidiary.url,r.subsidiary.accepted.slice(0,10)),
       ...[r.revenue,r.earnings,r.financing,r.prior?.financing].map(v=>v==null?"—":num(v/1e6,1))]))}
      <p>USD millions · original reports and same-report comparative figures. Export study for source hashes and exact amounts.</p></details>`);
  }
  return `<section class="card stack" id="stateCredit">
    ${heading("Secured parties by state",tag("FY 2025 ownership"))}
    <p>Original filings with organization names · separate state samples, independent of the selected carrier and year.</p>
    ${table(["Source","Earliest","Latest","Eligible filings","Name matches"],markets.map(([k,name])=>{
      const s=d.states[k];return [name,s.first,s.last,num(s.initial,0),num(s.linked,0)];
    }))}
    ${table(["Secured party","Listed parent","CO","CT","OR","Ownership evidence"],d.links.map(l=>[
      esc(l.name),l.symbol,...markets.map(([k])=>d.states[k].counts[l.name]),link(l.url,l.accepted.slice(0,10))]))}
    <p>Names are candidates. Ownership is documented at the cited disclosure date. These records cannot establish the parent at every filing date, the borrower, a purchase or a dollar amount.</p>
    <p>Colorado uses a separate secured-party join. Connecticut omits many lapsed records. Oregon covers one month. Counts cannot be ranked as market shares or used as historical predictors.</p>
    ${source(sourceLinks+" · public domain · reviewed "+d.asOf)}
  </section><section class="card stack" id="creditTest">
    ${heading("Does equipment financing help?",tag(d.verdict,"gold"))}
    <p>Forecasts for 2019–2025 · each uses only earlier filings. The predictor is growth in cash spent acquiring finance receivables. It includes activity beyond equipment purchases. State filing counts are excluded.</p>
    ${table(["Outcome","Flat","Repeat","Mean","Financing","Gain vs mean","Wins vs mean"],estimates)}
    <p>Mean absolute error in percentage points · lower is better. Revenue uses annual growth. Earnings uses the annual dollar change divided by prior-year revenue. Positive gain means lower error.</p>
    <p>PACCAR improved on average but beat the historical mean in only three years per outcome. Flat forecasts beat the financing model for both Caterpillar outcomes. Seven shared years provide little evidence of a repeatable advantage.</p>
    ${audits.join("")}
    ${source("SEC · original 10-Ks · "+d.rule+" · reviewed "+d.asOf+" · SHA-256 "+d.sha256)}
  </section>`;
}

function physical() {
  const data=globalThis.EquitAI.physical, {country,ticker,year}=economyState;
  const co=data.companies[ticker], snap=co.snapshot;
  const lab=freightExperiment(co.rows.filter(r=>r.year<=year),data.trade,country);
  const {series,periods,errors}=lab, last=series.at(-1), prev=series.at(-2);
  const rate=k=>last[k]/prev[k]-1;
  const money=n=>usd(n/1e6,1)+"m";
  const change=k=>sign(rate(k))+pct(rate(k),1)+" YoY";
  const pick=(choices,current)=>'<div class="row">'+choices.map(c=>button("economy:"+c,c,c===current?"primary":"",'aria-pressed="'+(c===current)+'"')).join("")+'</div>';
  const link=(href,label)=>'<a href="'+esc(href)+'" target="_blank" rel="noopener noreferrer">'+esc(label)+' ↗</a>';
  const filing=r=>link(data.sources[r.key].url,r.year+" 10-K");
  const sep=last.units>prev.units && last.revenue<prev.revenue;
  const lag=Math.round((Date.parse(snap.asOf)-Date.parse(snap.form))/86400000);
  const contract=data.contracts[year]/100;
  const labels={flat:"Flat revenue",persistence:"Repeat revenue growth",fleet:"Add tractor growth",capital:"Add capital spending",imports:"Add imports · revised"};
  const rows=Object.keys(labels).map(k=>[labels[k],errors[k]===null?"—":num(errors[k]*100,2)+" pp",
    errors[k]===null?"—":num((errors.persistence-errors[k])*100,2)+" pp"]);
  exportData={researchOnly:true,tradeEligible:false,sourceSha256:data.sha256,reviewed:data.reviewed,
    assetQuality:globalThis.EquitAI.assetQuality, distressStudy:globalThis.EquitAI.distressStudy, returnStudy:globalThis.EquitAI.returnStudy, creditStudy:globalThis.EquitAI.creditStudy, financing:globalThis.EquitAI.financing, fleet:fleetFeed, ticker,scope:co.scope,year,country,lab,snapshot:snap,regime:"Descriptive only. Current trade vintage.",
    obligationsCents:data.contracts[year],filters:data.awardFilter,sources:data.sources};
  main.innerHTML=title("Physical economy","Freight research · US carriers · reviewed "+data.reviewed,
    button("export",ico("download")+" Export study"))+
  `<div class="gridy" id="physical">
    <div class="split">${pick(Object.keys(data.companies),ticker)}${pick([2019,2020,2021,2022,2023,2024,2025],year)}</div>
    <div class="metrics">
    ${metric("Owned tractors",num(last.units,0),change("units"),"green")}
    ${metric("Issuer revenue",money(last.revenue),change("revenue"))}
    ${metric("Operating margin",pct(last.income/last.revenue,1),num(100*(last.income/last.revenue-prev.income/prev.revenue),2)+" pp YoY")}
    ${metric("Capital spending",money(last.capital),change("capital"))}</div>
    <div class="columns"><section class="card stack">
    ${heading(co.name,tag("FY "+year))}
    ${legend([["Tractors","accent"],["Issuer revenue","blue"]])}
    ${freightPlot(series)}
    <p>${co.scope}. Both lines start at 100 in 2018. A segment's fleet can move differently from consolidated sales.</p>
    ${source(filing(last)+" · Accepted "+last.accepted+" · SEC annual filings · fiscal-year view, not an as-of replay")}
    </section><section class="card stack">
    ${heading("Carrier identity",tag("Snapshot","gold"))}
    <div class="econChain"><b>${ticker} · CIK ${co.cik}</b><small>${co.relation} · ${filing(co.rows.at(-1))}</small><b>${co.carrier}</b><small>USDOT ${co.dot}</small></div>
    ${lines([["Reported power units",num(snap.power,0)],["Reported drivers",num(snap.drivers,0)],["MCS-150 form",snap.form],["Form age at snapshot",lag+" days"]])}
    <p>Latest reviewed snapshot stays fixed across year selections. Power units and owned tractors have different definitions. One snapshot cannot establish expansion.</p>
    ${source(link(snap.url,"FMCSA SAFER")+" · as of "+snap.asOf)}
    </section></div>
    ${fleetPanel(ticker,series,link)}
    ${financingPanel(link,money)}
    ${qualityPanel(link)}
    ${distressPanel(link)}
    ${returnPanel(link)}
    ${creditPanel(link)}
    <section class="card stack">${heading("Filing timeline",tag("Original accessions"))}
    ${table(["Annual report","Accepted UTC","Tractors","Revenue","Operating cash","Capital spending","Margin"],series.slice().reverse().map(r=>[filing(r),r.accepted.slice(0,10),num(r.units,0),money(r.revenue),money(r.cash),money(r.capital),pct(r.income/r.revenue,1)]))}
    ${source(link(data.sources[ticker+".facts"].url,"Companyfacts")+" · "+link(data.sources[ticker+".sub"].url,"Filing history")+" · USD millions · "+co.capitalTag)}
    </section>
    <div class="columns equal"><section class="card stack">${heading("US goods imports",tag("CY "+year))}
    ${pick(Object.keys(data.trade),country)}
    ${metric(country,usd(last.imports/1e9,2)+"bn",change("imports"))}
    <details><summary>Inspect 12 months</summary>${table(["Month","Exports","Imports"],Object.entries(data.trade[country]).filter(([k])=>k.startsWith(year+"-")).map(([k,v])=>[k,...v.map(money)]))}</details>
    ${source(link(data.sources[country].url,"Census")+" · nominal USD · unadjusted · current vintage")}</section>
    <section class="card stack">${heading("Federal trucking contracts",tag("FY "+year))}
    ${metric("Net obligations",money(contract),"General and specialized trucking")}
    <p>NAICS 4841 + 4842 · federal fiscal year ending September. These commitments may change. No allocation to either company is assumed.</p>
    ${source(link("https://api.usaspending.gov/","USAspending")+" · award types A–D · query in export · reviewed "+data.reviewed)}</section></div>
    <section class="card stack" id="freightStudy">${heading("Can fleet growth help estimate revenue?",tag("ABSTAIN","gold"))}
    <p>${periods.length} retrospective comparisons through FY ${year}. Each challenger averages the previous revenue growth rate with one indicator's growth. Lower mean absolute error is better. Positive improvement means less error than repeating prior revenue growth.</p>
    ${table(["Rule","Mean absolute error","Improvement"],rows)}
    <details><summary>Inspect each estimate · percentage points (pp)</summary>${table(["FY","Origin filing","Revenue growth","Repeat","Fleet blend","Capital blend","Import blend"],periods.map(r=>[r.year,r.origin.slice(0,10),...[r.actual,r.estimates.persistence,r.estimates.fleet,r.estimates.capital,r.estimates.imports].map(v=>pct(v))]))}</details>
    <p>Risk review · Two surviving issuers, shared economic shocks and a very small sample. Each 10-K arrives after the next year starts. Current Census revisions could leak information. No return forecast or trading permission.</p>
    ${source("freight-growth-v1 · SEC 10-Ks + Census "+country+" · "+data.reviewed)}
    </section>
    <section class="card stack">${heading("Evidence review",tag("Rule-based"))}
    <p><b>Analyst</b> · ${sep?"Tractors increased while revenue declined. Investigate utilization.":"Tractor growth minus consolidated revenue growth was "+num((rate("units")-rate("revenue"))*100,2)+" pp."}</p>
    <p><b>Skeptic</b> · Replacement cycles, outsourcing, freight rates and acquisitions could explain this pattern. Check shipment counts and revenue per load before treating capacity as demand.</p>
    <p><b>Auditor</b> · The filing narrative and XBRL amounts share a source. Procurement and national trade aggregates cannot establish a customer relationship.</p>
    ${source(filing(last)+" · "+data.reviewed+" · SHA-256 "+data.sha256)}
    </section></div>`;
}
if(typeof module!=="undefined") module.exports={freightExperiment};
