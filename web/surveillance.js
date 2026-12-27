"use strict";
function surveillance(){
  const d=globalThis.EquitAI.surveillance;
  const p=globalThis.EquitAI.preservation;
  const pair=v=>v.map(x=>x==null?"—":num(x/1e6,1)).join(" → ");
  const reviewed=d.records.map(x=>({...x,...p.review.find(a=>a.accession===x.accession)}));
  let rule="cash",cost="25",category="";
  const link=(url,text)=>`<a href="${esc(url)}" target="_blank" rel="noopener noreferrer">${esc(text)} ↗</a>`;
  const select=(id,label,options,current)=>`<label>${label}<select id="${id}">${choose(options,current)}</select></label>`;
  const all=values=>[["","All"],...Array.from(new Set(values)).sort().map(x=>[x,x])];
  const names={cashDown:"Cash fell",negativeCfo:"Negative operating cash flow",yearOne:"Year 1 debt > cash",twoYears:"Years 1–2 debt > cash",combined:"Cash fell + two-year pressure",flowDown:"Operating cash flow fell",dual:"Cash and operating flow fell"};
  let symbol="",term="",h="365",key="dual";
  function show(){
    const test=p.tests[rule][cost];
    const rows=reviewed.filter(x=>(!category||category===x.category)&&(!symbol||symbol===x.symbol)&&(!term||x.counts?.[term]));
    const {samples,summary}=d.study[h],s=summary[key];
    const calls=samples.map(x=>{
      const alarm=x.rules[key],actual=x.target;
      const label=alarm==null||actual==null?"Unknown":alarm?(actual?"Detected":"False alarm"):(actual?"Missed":"Quiet");
      return [link(x.report.url,x.symbol),x.report.filed,tag(label,label==="Detected"?"accent":label==="Quiet"?"grey":"gold"),actual?x.lag+" days":actual===false?"No petition in window":"Incomplete"];
    });
    exportData={...d,preservation:p,selection:{rule,cost,category,symbol,term,h,key}};
    main.innerHTML=title("Disclosure lab","Historical SEC review · "+d.asOf+" · research only",button("export",ico("download")+" Export evidence"))+
    `<div class="gridy" id="watch27">
      <section class="card stack">
        ${heading("Did the warnings protect capital?",tag("2024 · ABSTAIN","gold"))}
        <div class="row">${select("svCapital","Avoid if",[["cash","Cash fell"],["dual","Cash and operating flow fell"]],rule)}
        ${select("svCost","Cost per side",Object.keys(p.tests[rule]).map(v=>[v,v+" bp"]),cost)}</div>
        <div class="metrics">${metric("Buy and hold",pct(test.hold),"Six equal allocations")}${metric("With warning",pct(test.screen),"Skipped slots stay in cash")}
        ${metric("Difference",num(test.difference*100,2)+" pp","After assumed costs")}${metric("Impact per $1,000",usd(test.difference*1000),"Hypothetical · pre-tax")}</div>
        <p>Both screens kept Spirit and skipped JetBlue. Remove JetBlue to see how the result changes. The last column shows the portfolio difference if that row is omitted.</p>
        ${table(["Issuer","FY22 signal","Decision","Hold","With rule","Without issuer"],test.details.map(x=>{
          const v=p.rows.find(r=>r.symbol===x.symbol);
          return [link(v.source.url,x.symbol),link(v.report.url,v.report.filed),v[rule]?"Cash":"Hold",pct(x.hold),pct(x.screen),num(x.without*100,2)+" pp"];
        }))}
        <details><summary>Method and five exclusions</summary>
        <p>FY22 disclosures filed in 2023. Invest at year-end 2023 and value at year-end 2024 using each issuer’s reported total-return table with dividends reinvested. Rounded annual levels, zero cash yield, no taxes. Identical cost on purchases and sales. Execution at these marks is unverified.</p>
        <p>Assuming each printed level was rounded to the nearest displayed unit, the difference ranges from ${test.rounding.map(v=>num(v*100,2)).join(" to ")} pp. This range covers rounding alone.</p>
        ${table(["Excluded","Reason"],p.rows.filter(x=>x.excluded).map(x=>[x.symbol,x.excluded]))}
        <p>Two bankruptcies predate entry. This selected sample cannot measure losses avoided at the time of the original warning.</p></details>
      </section>
      <section class="card stack">${heading("Additional bankruptcy cases",tag("Selected after failure"))}
        <p>Last annual report before petition. Compare prior and current cash and operating cash flow in USD millions. These cases are excluded from the portfolio test.</p>
        ${table(["Issuer","10-K","Cash","Operating flow","Petition","Lead"],p.failures.map(x=>[x.symbol,link(x.report.url,x.report.filed),pair(x.cash),pair(x.flow),link(x.event.url,x.day),x.days+" d"]))}
        <p>Lead measures time since filing. Rising cash did not rule out bankruptcy. Missing operating cash flow stays unknown.</p>
      </section>
      <section class="card stack">${heading("Would the warning have helped?",tag("ABSTAIN","gold"))}
        <div class="row">${select("svRule","Warning rule",Object.entries(names),key)}
        ${select("svDays","Petition window",Object.keys(d.study).map(x=>[x,x+" days"]),h)}</div>
        <div class="metrics">${metric("Detected",s.tp,s.fn+" missed")}${metric("False alarms",s.fp,s.tn+" quiet")}
        ${metric("Precision",pct(s.precision,0),s.missing+" excluded")}${metric("Recall",pct(s.recall,0),s.interval?"95% Wilson "+s.interval.map(v=>pct(v,0)).join(" – "):"No events")}</div>
        <p>Median lead among detections · ${s.medianDays==null?"Unavailable":s.medianDays+" days"}. One FY2022 report per issuer filed in 2023. Selected cases, too few events to estimate investment value.</p>
        <details><summary>Investigate false alarms and misses</summary>${table(["Issuer","Filed","Result","Petition from filing"],calls)}</details>
      </section>
      <section class="card stack">${heading("Operating recoveries",tag("USD millions"))}
        ${table(["Issuer","FY22","FY23","FY24","FY24 filing"],d.recoveries.map(x=>[x.symbol,...x.operatingMillions.map(v=>`<strong class="${tone(v)}">${num(v,0)}</strong>`),link(x.report.url,x.report.filed)]))}
        ${table(["Additional case","Years","Operating income · USD m","Filed"],p.recoveries.map(x=>[x.symbol,(x.year-2)+"–"+x.year,x.series.map(v=>num(v,0)).join(" → "),link(x.report.url,x.report.filed)]))}
        <p>DoorDash narrowed its losses and remained unprofitable on this measure. Comparative figures became available on the linked filing dates.</p>
        <p>First table only · Operating income from FY24 comparative statements. These figures cannot establish original shareholder returns. Royal Caribbean originally reported a FY22 loss of $763.976m in its ${link(d.recoveries.find(x=>x.original).original.url,"FY22 report")}. The later comparison differs.</p>
        <p>Proterra · Class 8 received no distribution under the ${link(d.exhibits[0].url,"confirmed plan")}. ${link(d.exhibits[1].url,"Effective March 13, 2024")}.</p>
      </section>
      <section class="card stack">${heading("Reviewed disclosures",tag(rows.length+" / "+d.records.length))}
        <div class="row">${select("svIssuer","Issuer",all(d.records.map(x=>x.symbol)),symbol)}
        ${select("svTerm","Topic",all(d.records.flatMap(x=>Object.keys(x.counts||{}))),term)}${select("svCategory","Review",all(reviewed.map(x=>x.category)),category)}</div>
        <p>Topic counts include boilerplate and negated statements. Changes compare the previous queued document of the same form, which may discuss a different event. Each primary has a classification. Linked HTML exhibits were screened for topics. Contract interpretation remains separate.</p>
        <div id="svRows">${rows.map(x=>`<details><summary>${x.day} · ${x.symbol} · ${x.form} · ${esc(x.category)}</summary>
          <p>${esc(x.note)} · ${esc(x.items||x.form)}</p>
          <p>${x.exhibits.map(e=>link(x.url.slice(0,x.url.lastIndexOf("/")+1)+e.file,e.file)+" "+esc(e.topics.join(", "))).join("<br>")}</p>
          <p>${Object.entries(x.counts||{}).map(([a,b])=>esc(a)+" × "+b).join(" · ")}</p>
          ${x.previous?`<p>Compared with ${link(d.records.find(v=>v.accession===x.previous).url,x.previous)} · Added ${esc(x.added.join(", ")||"none")} · Removed ${esc(x.removed.join(", ")||"none")}</p>`:""}
          <p>${link(x.url,x.accession)} · ${link(x.index,"Exhibits")} · Accepted ${esc(x.accepted)}</p>
          <small style="overflow-wrap:anywhere">SHA-256 ${esc(x.sha256||"Missing")}</small></details>`).join("")||"No matches"}</div>
      </section></div>`;
    for(const [id,fn] of Object.entries({svCost:v=>cost=v,svCapital:v=>rule=v,svCategory:v=>category=v,svIssuer:v=>symbol=v,svTerm:v=>term=v,svRule:v=>key=v,svDays:v=>h=v})){
      document.getElementById(id).onchange=e=>{fn(e.target.value);show();document.getElementById(id).focus({preventScroll:true});};
    }
  }
  show();
}
