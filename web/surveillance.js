"use strict";
function surveillance(){
  const d=globalThis.EquitAI.surveillance;
  const link=(url,text)=>`<a href="${esc(url)}" target="_blank" rel="noopener noreferrer">${esc(text)} ↗</a>`;
  const select=(id,label,options,current)=>`<label>${label}<select id="${id}">${choose(options,current)}</select></label>`;
  const all=values=>[["","All"],...Array.from(new Set(values)).sort().map(x=>[x,x])];
  const names={cashDown:"Cash fell",negativeCfo:"Negative operating cash flow",yearOne:"Year 1 debt > cash",twoYears:"Years 1–2 debt > cash",combined:"Cash fell + two-year pressure",flowDown:"Operating cash flow fell",dual:"Cash and operating flow fell"};
  let symbol="",term="",h="365",key="dual";
  function show(){
    const rows=d.records.filter(x=>(!symbol||symbol===x.symbol)&&(!term||x.counts?.[term]));
    const {samples,summary}=d.study[h],s=summary[key];
    const calls=samples.map(x=>{
      const alarm=x.rules[key],actual=x.target;
      const label=alarm==null||actual==null?"Unknown":alarm?(actual?"Detected":"False alarm"):(actual?"Missed":"Quiet");
      return [link(x.report.url,x.symbol),x.report.filed,tag(label,label==="Detected"?"accent":label==="Quiet"?"grey":"gold"),actual?x.lag+" days":actual===false?"No petition in window":"Incomplete"];
    });
    exportData={...d,selection:{symbol,term,h,key}};
    main.innerHTML=title("Disclosure lab","Historical SEC review · "+d.asOf+" · research only",button("export",ico("download")+" Export evidence"))+
    `<div class="gridy" id="watch27">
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
        <p>Operating income from FY24 comparative statements. These figures cannot establish original shareholder returns. Royal Caribbean originally reported a FY22 loss of $763.976m in its ${link(d.recoveries.find(x=>x.original).original.url,"FY22 report")}. The later comparison differs.</p>
        <p>Proterra · Class 8 received no distribution under the ${link(d.exhibits[0].url,"confirmed plan")}. ${link(d.exhibits[1].url,"Effective March 13, 2024")}.</p>
      </section>
      <section class="card stack">${heading("Disclosure queue",tag(rows.length+" / "+d.records.length))}
        <div class="row">${select("svIssuer","Issuer",all(d.records.map(x=>x.symbol)),symbol)}
        ${select("svTerm","Topic",all(d.records.flatMap(x=>Object.keys(x.counts||{}))),term)}</div>
        <p>Topic counts include boilerplate and negated statements. Changes compare the previous queued document of the same form, which may discuss a different event. All filings remain open for review.</p>
        <div id="svRows">${rows.map(x=>`<details><summary>${x.day} · ${x.symbol} · ${x.form} · ${esc(x.finding?"Evidence note":Object.keys(x.counts||{}).join(" / ")||"Needs reading")}</summary>
          <p>${esc(x.finding||"Materiality unresolved")} · ${x.state}</p>
          <p>${Object.entries(x.counts||{}).map(([a,b])=>esc(a)+" × "+b).join(" · ")}</p>
          ${x.previous?`<p>Compared with ${link(d.records.find(v=>v.accession===x.previous).url,x.previous)} · Added ${esc(x.added.join(", ")||"none")} · Removed ${esc(x.removed.join(", ")||"none")}</p>`:""}
          <p>${link(x.url,x.accession)} · ${link(x.index,"Exhibits")} · Accepted ${esc(x.accepted)}</p>
          <small style="overflow-wrap:anywhere">SHA-256 ${esc(x.sha256||"Missing")}</small></details>`).join("")||"No matches"}</div>
      </section></div>`;
    for(const [id,fn] of Object.entries({svIssuer:v=>symbol=v,svTerm:v=>term=v,svRule:v=>key=v,svDays:v=>h=v})){
      document.getElementById(id).onchange=e=>{fn(e.target.value);show();document.getElementById(id).focus({preventScroll:true});};
    }
  }
  show();
}
