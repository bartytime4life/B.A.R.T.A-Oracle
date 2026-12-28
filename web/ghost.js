"use strict";
function ghost(){
  const d=globalThis.EquitAI.ghost,s=d.stats,rows=d.cases,bk=globalThis.EquitAI.bankruptcy,filings=[...bk.cases,...bk.linked].sort((a,b)=>a.signal.localeCompare(b.signal)||a.cik-b.cik);
  const card=(name,body)=>`<section class="card stack" style="min-width:0;overflow-wrap:anywhere">${heading(name,tag("ABSTAIN","gold"))}${body}</section>`;
  const link=(url,label)=>`<a target="_blank" rel="noopener noreferrer" href="${esc(url)}">${esc(label)} ↗</a>`;
  const sel=(id,name,arr,k)=>`<label>${name}<select style="max-width:100%" id="${id}">${choose(arr,k)}</select></label>`;
  const company=(x,i)=>[String(i),x.cik+" · "+x.issuer];
  let mode="review",filter="known",index="0",sample="expanded",term="0",year="all",sector="all";
  const categories={known:"Recovered values",unknown:"Still unknown",exit:"Corporate events",all:"All investigations",...Object.fromEntries(Object.keys(s.groups).map(k=>[k,k]))};
  const choices=k=>[["all","All"],...Array.from(new Set(rows.map(k))).sort().map(v=>[v,v])];
  function review(){
    const list=rows.filter(x=>(year==="all"||year===x.accepted.slice(0,4))&&(sector==="all"||sector===x.sector)&&
      (filter==="all"||filter===x.lead||filter==="known"&&x.outcome||filter==="unknown"&&!x.outcome||filter==="exit"&&x.event));
    const q=list[index];
    Object.assign(exportData,{filter,year,sector,record:q||null});
    const controls=sel("ghFilter","Evidence",Object.entries(categories),filter)+sel("ghYear","Signal year",choices(x=>x.accepted.slice(0,4)),year)+sel("ghSector","Two-digit SIC",choices(x=>x.sector),sector);
    if(!q)return card("No matches",controls+"Change the year, industry or evidence filter.");
    const o=q.outcome,e=q.event;
    const b=filings.find(x=>x.cik===q.cik);
    const facts=o?q.docs.find(x=>x.acc===o.acc).value:null;
    return card("Retrospective case file",controls+sel("ghCompany",list.length+" issuers",list.map(company),index)+
      `<p>${esc(q.issuer)} · ${q.train?"Training":"Evaluation"} · ${esc(q.initial)} · ${esc(q.lead)}</p>
      <p>${q.accepted.slice(0,10)} · Initial signal · ${link("https://www.sec.gov/Archives/edgar/data/"+q.cik+"/"+q.signal+".txt",q.signal)}</p>
      ${q.filing?`<p>${q.filing.accepted.slice(0,10)} · ${link(q.filing.url,q.filing.form)} · filing notice only</p>`:""}
      ${e?`<p>${link(e.url,e.kind)} · ${b?.recorded?esc(b.petition)+" (corrected from "+esc(b.recorded)+")":e.eventDate||"Event date unconfirmed"} · disclosed in reviewed filing ${esc(e.accepted)}</p>`:""}
      ${b?`<p>${link(b.url,"Bankruptcy filing")} · petition ${esc(b.petition)} · ${esc(b.timing)} · hindsight only, not an outcome</p>`:""}
      ${o?`<p>Direct operating cash flow · USD ${num(o.usd,0)} · ${facts.start} through ${facts.end}</p><p>Statement table ${facts.proof.table}, row ${facts.proof.row}, amount column ${facts.proof.column} · ${num(facts.proof.displayed,0)} × ${num(facts.proof.scale,0)} · XBRL context ${esc(facts.context)}</p>`:"<p>Cash flow remains unknown. A filing notice or corporate event cannot determine the sign.</p>"}
      ${q.docs.length?table(["Filing","Accepted","Review"],q.docs.map(x=>[link(x.url,x.acc),esc(x.accepted||"Withheld"),esc(x.result)])):"No candidate in the search window. Further review required."}
      <p>SEC records through 2015 · use Recovery replay for date-limited signal review. Export includes source hashes.</p>`);
  }
  function study(){
    const r=s[sample];
    exportData.comparison=r;
    return card("Does recovering records improve the model?",sel("ghSample","Evaluation set",[["expanded","386 expanded pairs"],["original","377 original pairs"]],sample)+
      table(["Model","Brier loss","ROC AUC","Predicted","Observed"],Object.entries(r.scores).map(([k,v])=>[({forward:"Refit · 628",frequency:"Refit frequency",frozen:"Frozen · 613",priorFrequency:"Frozen frequency"})[k],num(v.brier,6),num(v.auc,3),pct(v.average,1),pct(v.actual,1)]))+
      `<p>Lower loss is better. Refit minus frequency · ${num(r.contrast.delta,6)}. Industry bootstrap interval ${r.contrast.interval.map(v=>num(v,6)).join(" to ")}. The interval includes zero.</p><p>The expanded model missed 81 of 81 positive cases at 50%. Operating recovery alone cannot establish shareholder value.</p>`);
  }
  function groups(){
    exportData.groups=s.groups;
    return card("Where the additional records came from",table(["Lead","Reviewed","Recovered","Still unknown"],Object.entries(s.groups).map(([k,v])=>[esc(k),v.n,v.resolved,v.n-v.resolved]))+
      table(["Separate event evidence","Issuers"],Object.entries(s.events).map(([k,n])=>[esc(k),n]))+
      "<p>Events may overlap financial labels. No payment, trading price or legal cancellation inferred from a notice.</p>");
  }
  function bankruptcy(){
    exportData.bankruptcy=bk;
    const count=k=>filings.filter(x=>x.timing===k).length;
    return card("Bankruptcies among the unknown cases",`<p>${filings.length} of the ${bk.unknown} companies with no known outcome have a recorded bankruptcy petition. ${count("Petition after signal")} came after the study signal. ${count("Already in bankruptcy at signal")} came before it.</p>
      <p><strong>This is hindsight, not an outcome.</strong> A petition does not reveal next year's operating cash flow, so every case stays unknown. No label, model or score uses it. Treat a petition as public from the SEC filing date, not the petition date.</p>`+
      ["Petition after signal","Already in bankruptcy at signal"].map(k=>`<h3>${k} · ${count(k)}</h3>`+table(["Company","Signal","Petition","Made public","Chapter","Source"],filings.filter(x=>x.timing===k).map(x=>[esc(x.issuer),esc(x.signal),esc(x.petition),esc(x.filed||"See filing"),esc(x.chapter||11),link(x.url,x.acc)]))).join("").replaceAll('class="scroll"','class="scroll" style="max-height:none"')+
      "<h3>Review notes</h3><ul>"+[...bk.cases.filter(x=>x.note).map(x=>[esc(x.issuer),esc(x.note)]),...bk.corrections.map(x=>[esc(filings.find(y=>y.cik===x.cik).issuer),`Petition date corrected on ${esc(x.made)} from ${esc(x.recorded)} to ${esc(x.corrected)}, as stated in ${link(x.url,"the company's 8-K")}. ${esc(x.note)} The original record is unchanged.`])].map(([name,note])=>`<li>${name}: ${note}</li>`).join("")+"</ul>"+
      `<p>Leads and cross-checks: ${bk.sources.map(x=>link(x.url,x.name)+" ("+esc(x.license)+")").join(", ")}. Petition details for the ${bk.cases.length} new cases were read from the linked SEC filings.</p>`);
  }
  function terms(){
    const options=rows.filter(x=>x.event?.eligibleCents),q=options[term],e=q.event;
    exportData.event=e;
    return card("Gross cash consideration",sel("ghTerm","Merger",options.map(company),term)+
       `<p>${link(e.url,e.acc)} · accepted ${esc(e.accepted)} · USD ${num(e.eligibleCents/100,2)} per eligible common share.</p>
       <label>Eligible whole shares<input id="ghCount" type="number" min="0" max="1000000000" step="1" value="100"></label>
       <strong id="ghValue" aria-live="polite"></strong><p>Conditional terms only. Exclude dissenting, rollover or other ineligible holdings as specified by the filing. No taxes, transaction costs, verified settlement or investment return.</p>`);
  }
  function draw(id){
    exportData={mode,protocol:d.protocol,tradeEligible:false};
    main.innerHTML=title("Financial ghost registry","SEC evidence · 2009–15",button("export",ico("download")+" Export view"))+
      `<div class="gridy" id="ghostLab" style="grid-template-columns:minmax(0,1fr)"><div class="metrics">${metric("Cases","461","Original unknowns")}${metric("Recovered","28","6 positive · 22 nonpositive")}${metric("Unresolved","433","Kept unknown")}${metric("Events","34","Separate evidence")}</div>
      ${sel("ghMode","Workspace",[["review","Issuer investigation"],["groups","Coverage and events"],["bankruptcy","Bankruptcy evidence"],["study","Model comparison"],["terms","Merger terms"]],mode)}${({review,groups,bankruptcy,study,terms})[mode]()}</div>`;
    for(const [key,fn] of Object.entries({ghMode:v=>mode=v,ghFilter:v=>filter=v,ghYear:v=>year=v,ghSector:v=>sector=v,ghCompany:v=>index=v,ghTerm:v=>term=v,ghSample:v=>sample=v})){
      const el=$("#"+key);
      if(el)el.onchange=()=>{fn(el.value);if(["ghFilter","ghYear","ghSector"].includes(key))index="0";draw(key);};
    }
    const input=$("#ghCount");
    if(input){
      input.oninput=()=>{
        const n=input.valueAsNumber;
        const valid=Number.isInteger(n)&&n>=0&&n<=1e9;
        exportData.eligibleShares=valid?n:null;
        exportData.grossCents=valid?n*exportData.event.eligibleCents:null;
        $("#ghValue").textContent=valid?"Gross USD "+(exportData.grossCents/100).toLocaleString("en-US",{minimumFractionDigits:2,maximumFractionDigits:2}):"Enter a nonnegative whole share count up to one billion.";
      };
      input.oninput();
    }
    if(id)$("#"+id)?.focus();
  }
  draw();
}
