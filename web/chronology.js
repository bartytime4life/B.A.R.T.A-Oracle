"use strict";
function chronology(){
  const d=globalThis.EquitAI.chronology,s=d.study,diag=s.diagnostics,forms=globalThis.EquitAI.filingReview;
  const select=(id,label,items,v)=>`<label>${label}<select id="${id}" style="max-width:100%">${choose(items,v)}</select></label>`;
  const card=(name,body)=>`<section class="card stack" style="min-width:0;overflow-wrap:anywhere">${heading(name,tag("ABSTAIN","gold"))}${body}</section>`;
  const link=(url,label)=>`<a target="_blank" rel="noopener noreferrer" href="${esc(url)}">${esc(label)} ↗</a>`;
  const sec="https://www.sec.gov/Archives/";
  const filing=(r,a)=>link(sec+"edgar/data/"+r[0]+"/"+a+".txt",a);
  const bar=(name,n,total)=>`<label>${esc(name)} · ${n}<progress style="display:block;width:100%;accent-color:#00bc91" max="${total}" value="${n}"></progress></label>`;
  const withChance=[-0.034299,0.045247];  // From missing_intervals.py. A test keeps them equal.
  let mode="study",idx="0",sample="primary",threshold="50",day="2014-12-31",form="0",reveal="no";
  function study(){
    const c=s[sample],m=c.scores.forward;
    Object.assign(exportData,{sample,comparison:c});
    return card("Can the two ratios beat a constant forecast?",`<p>Predicting positive operating cash flow next Q1. A smaller Brier loss means less probability error. The interval includes zero improvement.</p>
      ${select("crSample","2014 comparison",[["primary","377 observable pairs"],["same159","159 previous cases"]],sample)}
      ${table(["Model","Brier","Skill","ROC AUC","Mean forecast","Observed"],Object.entries(c.scores).map(([k,x])=>[({original:"Lean · 65",reduced:"Lean · 414",expanded:"Lean · 438",forward:"Chronological · 613",frequency:"Training frequency"})[k],num(x.brier,6),pct(x.skill,1),num(x.auc,3),pct(x.average,1),pct(x.actual,1)]))}
      <p>Chronological minus frequency · ${num(c.contrast.delta,6)}. Industry bootstrap 95% interval ${c.contrast.interval.map(x=>num(x,6)).join(" to ")}. Missed recoveries at 50% · ${m.matrix[2]}.</p>`)+
      card("What changed?",`<p>Excluding issuers using later study membership left 13 recoveries in 13 observed 2011 cases, down from 31 in 114. The new rule freezes eligibility before matching outcomes. It also removes earlier panel exclusions, so the populations differ.</p>
      ${table(["Signal year","First signals","Positive","Nonpositive","Unknown"],Object.entries(s.years).map(([y,x])=>[y,x.n,x.yes,x.no,x.unknown]))}`);
  }
  function decision(){
    const a=d.records.filter(r=>!r[8]&&r[12]!=null&&r[15]!=null);
    const t=threshold==="train"?s.model.positive/s.model.n:Number(threshold)/100;
    const counts=[0,0,0,0];
    for(const x of a)counts[(x[15]>=t?0:2)+(x[12]?0:1)]++;
    Object.assign(exportData,{threshold:t,counts,calibration:diag.bins});
    return card("Recovery threshold · exploratory",select("crThreshold","Classify as positive at or above",[["50","50% · frozen"],["train","Training prevalence"],["10","10%"],["20","20%"],["30","30%"],["40","40%"]],threshold)+
      `<p>${pct(t,2)} threshold · 377 observations. Changing this display cannot save a strategy.</p>`+
      ["True positives","False positives","Missed recoveries","True negatives"].map((k,i)=>bar(k,counts[i],a.length)).join("")+
      table(["Forecast bin","Cases","Mean forecast","Observed"],diag.bins.map(x=>[pct(x.lower,0)+" – "+pct(x.lower+.1,0),x.n,pct(x.pred,1),pct(x.observed,1)]))+
      "<p>Cash flow is an operating outcome. These labels cannot establish shareholder returns.</p>");
  }
  function issuer(){
    const a=d.records.filter(x=>x[3].slice(0,10)<=day),r=a[idx];
    exportData.asOf=day;
    let text=`<label>Signal available by<input id="crDay" type="date" min="2009-01-01" max="2015-12-31" value="${day}"></label>`;
    if(!r)return card("Issuer replay",text+"No qualifying signal available.");
    const record={cik:r[0],issuer:r[1],accession:r[2],accepted:r[3],period:r[14],assets:r[4],cash:r[5],cfo:r[6],forecast:r[15],source:d.files[r[13]]};
    exportData.record=record;
    text+=select("crCompany","First signal",a.map((x,i)=>[String(i),x[0]+" · "+x[1]]),idx)+
      `<p>${esc(r[1])} · ${r[8]?"training":"evaluation"} · period ended ${esc(r[14])}. Accepted ${esc(r[3])}.</p>
      ${table(["Cash USD","Assets USD","Operating cash flow USD","Forecast"],[[...r.slice(4,7).map((_,i)=>r[[5,4,6][i]]==null?"Unknown":num(r[[5,4,6][i]],0)),r[15]==null?"Unavailable":pct(r[15],2)]])}
      <p>${filing(r,r[2])} · ${link(record.source.url,r[13])}</p><small>SHA-256 · ${esc(record.source.sha256)}</small>`;
    if(r[11]&&r[11].slice(0,10)<=day){
      text+=select("crReveal","Follow-up",[["no","Hide outcome"],["yes","Reveal available filing"]],reveal);
      if(reveal==="yes"){
        record.follow={accepted:r[11],status:r[9],accession:r[10]};
        return card("Issuer replay",text+`<p>${esc(r[9])} · ${esc(r[11])} · ${filing(r,r[10])}</p>`);
      }
    }
    return card("Issuer replay",text+"<p>Outcome hidden or unavailable on this date. Historical extracts can incorporate later corrections.</p>");
  }
  function unknown(){
    const f=forms[form];
    Object.assign(exportData,{lead:f,counts:s.leadCounts,bounds:s.missingDelta,boundsWithChance:withChance});
    return card("461 unknown results",Object.entries(s.leadCounts).map(([k,v])=>bar(k,v,461)).join("")+
      `<p>Among 579 evaluation signals with forecasts, 202 targets are unknown. Allowing every possible assignment puts the Brier difference between ${s.missingDelta.map(x=>num(x,5)).join(" and ")}. Adding chance widens that to ${withChance.map(x=>num(x,5)).join(" and ")}, with 95% certainty. Zero is inside both, so this cannot show that the forecast helps.</p>`)+
      card("94 original filing headers",select("crForm","Retrospective review",forms.map((x,i)=>[String(i),x.cik+" · "+x.form+" · "+x.accepted.slice(0,10)]),form)+
      `<p>CIK ${f.cik} · ${filing([f.cik],f.signal)} → ${link(f.url,f.accession)}</p><p>${esc(f.form)} accepted ${esc(f.accepted)}. A filing alone cannot establish bankruptcy, cause of disappearance or a shareholder payout.</p><small>SHA-256 · ${esc(f.sha256)}</small>`);
  }
  function cohorts(){
    exportData.groups=s.groups;
    return card("Cohorts and exclusions",table(["Group","Rows","CIKs","Positive","Nonpositive","Unknown"],Object.entries(s.groups).map(([k,{y:x}])=>[esc(k),x.n,x.ciks,x.yes,x.no,x.unknown]))+
      table(["Decision","Count"],Object.entries(d.counts).map(([k,x])=>[esc(k),x]))+
      "<p>Controls have positive cash flow and comparable sector, year and assets. Repeated issuers are descriptive only. Controls may later experience distress.</p>");
  }
  function draw(id){
    exportData={mode,protocol:d.design,roster:d.roster,tradeEligible:false};
    main.innerHTML=title("Recovery replay","Frozen signals · SEC 2009–15",button("export",ico("download")+" Export view"))+
      `<div class="gridy" id="crLab" style="grid-template-columns:minmax(0,1fr)"><div class="metrics">${metric("Filings","12,722","Decision log")}${metric("First signals","1,574","Distinct CIKs")}${metric("Training","613","Complete pairs")}${metric("Evaluation","377","78 positive")}</div>
      ${select("crMode","Workspace",[["study","Model comparison"],["decision","Threshold and calibration"],["issuer","Issuer replay"],["unknown","Missing outcomes"],["cohorts","Cohort audit"]],mode)}
      ${({study,decision,issuer,unknown,cohorts})[mode]()}</div>`;
    for(const [k,fn] of Object.entries({crMode:v=>mode=v,crSample:v=>sample=v,crCompany:v=>idx=v,crReveal:v=>reveal=v,crForm:v=>form=v,crThreshold:v=>threshold=v,crDay:v=>{if(v>="2009-01-01"&&v<="2015-12-31")day=v;idx="0";}})){
      const el=$("#"+k);
      if(el)el.onchange=()=>{fn(el.value);if(k!=="crReveal")reveal="no";draw(k);};
    }
    if(id)$("#"+id)?.focus();
  }
  draw();
}
