"use strict";
function population(){
  const d=globalThis.EquitAI.population, e=d.experiment;
  const select=(id,label,items,v)=>`<label>${label}<select id="${id}" style="max-width:100%">${choose(items,v)}</select></label>`;
  const card=(name,body)=>`<section class="card stack" style="min-width:0;overflow-wrap:anywhere">${heading(name,tag("ABSTAIN","gold"))}${body}</section>`;
  const link=(url,label)=>`<a target="_blank" rel="noopener noreferrer" href="${esc(url)}">${esc(label)} ↗</a>`;
  let mode="study",idx="0",group="train",sample="paired";
  function study(){
    exportData.experiment=e;
    exportData.sample=sample;
    const titles={original:"Lean · 65",reduced:"Lean · 414",expanded:"Lean · 438",oldCombined:"v10 combined"};
    return card("Does more history help predict cash flow?",`<p>2014 signals → positive operating cash flow next Q1. Lower Brier loss is better. The expanded model missed all 43 recoveries at a 50% threshold on the original comparison.</p>
      ${select("poSample","Evaluation",[["paired","159 original cases"],["wider","293 with both inputs"]],sample)}
      ${table(["Training set","Brier loss","ROC AUC","Mean forecast","Observed","Misses"],Object.entries(e[sample]).map(([k,m])=>[titles[k]||"Frequency · "+e.models[k.replace("Base","")].n,num(m.brier,6),num(m.auc,3),pct(m.average,1),pct(m.actual,1),m.matrix[2]]))}
      <p>Original 159 only · expanded minus original lean loss ${num(e.primary.delta,5)}. Conditional industry bootstrap interval ${e.primary.interval.map(x=>num(x,5)).join(" to ")}. The evaluation period has been used before.</p>`)+
      card("Selection warning",`<p>Removing issuers already in v10 can remove earlier failures to recover. The apparent improvement cannot establish a reliable forecasting advantage.</p>
      ${table(["First signal","Before exclusion","After exclusion"],Object.entries(d.selection.before).map(([y,m])=>[y,...[m,d.selection.after[y]].map(x=>x.positive+" of "+x.observed+" recovered")]))}<p>Known targets before requiring cash. No prices or investment returns inferred.</p>`);
  }
  function coverage(){
    exportData.structure=d.structure;
    const t=d.structure.train;
    return card("Where the training cases went",table(["Original filter","Remaining"],t.steps)+
      `<p>Of the 877 signals, 189 have a later candidate beyond the training cutoff. An unavailable annual cash flow change alone blocks 209 otherwise complete cases with outcomes.</p>`+
      table(["Required fields","Inputs present","Outcome known","Missing outcome","Possible recovery share"],Object.entries(t.families).map(([k,v])=>[esc(k),v.n,v.observed,v.missing,v.bounds?.map(x=>pct(x,1)).join(" – ")||"—"]))+
      "<p>Bounds assign every missing outcome first to non-recovery, then recovery. Lean uses cash and operating cash flow divided by assets. Zero coverage describes this extract only.</p>");
  }
  function issuer(){
    const a=d.records.filter(r=>group==="earlier"?r[4]==="earlier":r[4]==="v10"&&r[5]===(group==="train"));
    const r=a[idx];
    exportData.fields=["CIK","issuer","accession","accepted","origin","training","status","cash","assets","operatingCashFlow","target","historyGaps"];
    exportData.record=r;
    return card("Signal review",select("poGroup","Partition",[["train","Original training"],["test","Evaluation"],["earlier","Earlier additions"]],group)+
      select("poCompany","Issuer",a.map((x,i)=>[String(i),x[0]+" · "+x[1]]),idx)+
      `<p>Accepted ${esc(r[3])} · ${link("https://www.sec.gov/Archives/edgar/data/"+r[0]+"/"+r[2].replaceAll("-","")+"/"+r[2]+"-index.htm",r[2])}</p>`+
      table(["Cash · USD","Assets · USD","Operating cash flow · USD"],[r.slice(7,10).map(x=>x==null?"Unknown":num(x,0))])+
      `<p>History gaps · ${r[11]?esc(r[11].join(", ")||"None"):"Earlier cohort evaluated on lean inputs only"}</p><p>Subsequent outcome · ${esc(r[6])} ${r[10]==null?"":r[10]?"· positive":"· nonpositive"}</p>`);
  }
  function sources(){
    Object.assign(exportData,{packages:d.packages,index:d.index,pilot:d.pilot,event:d.event});
    return card("SEC archive · historical coverage",table(["Package","Selected reports","Fact entries"],Object.entries(d.packages).map(([k,v])=>[link(v.url,k),v.selected,v.facts]))+
      `<p>35 newly encountered registrants. Earlier indexes contain filing metadata only. Eight of 24 sampled annual reports had candidate Article 5 schedules. None entered the model.</p>`+
      table(["Q1 index","Filers","Selected entries"],Object.entries(d.index).map(([k,v])=>[link(v.url,k),v.ciks,Object.values(v.counts).reduce((a,b)=>a+b)]))+
      table(["Annual filing","Filed","Candidate schedules"],d.pilot.map(x=>[link(x.url,x.name),x.day,x.schedules.length])))+
      card("Dell · separate entitlements",`<p>${link(d.event.url,d.event.acc)} · October 29, 2013. Eligible converted shares received $13.75 each under the merger terms. The $0.13 dividend has a separate October 28 record date. Excluded and dissenting shares require separate review. No shareholder return calculated.</p>`);
  }
  function draw(id){
    exportData={mode,protocol:d.protocol,tradeEligible:false};
    main.innerHTML=title("Population lab","SEC filings · development sample through 2015",button("export",ico("download")+" Export view"))+
      `<div class="gridy" id="poLab" style="grid-template-columns:minmax(0,1fr)"><div class="metrics">${metric("Signals","1,462","One per CIK")}${metric("Original","65","Complete histories")}${metric("Lean","414","Two ratios")}${metric("Expanded","438","Selection warning")}</div>
      ${select("poMode","Workspace",[["study","Prediction errors"],["coverage","Missing inputs"],["issuer","Issuer review"],["sources","Source archive"]],mode)}
      ${({study,coverage,issuer,sources})[mode]()}</div>`;
    for(const [k,fn] of Object.entries({poMode:v=>mode=v,poSample:v=>sample=v,poCompany:v=>idx=v,poGroup:v=>{group=v;idx="0";}})){
      const el=$("#"+k);
      if(el)el.onchange=()=>{fn(el.value);draw(k);};
    }
    if(id)$("#"+id)?.focus();
  }
  draw();
}
