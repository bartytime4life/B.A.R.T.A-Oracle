"use strict";
function payroll() {
  const d=globalThis.EquitAI.payroll, prints=d.tape.filter(r=>r.released);
  const link=(r,label)=>`<a href="${esc(r.url)}" target="_blank" rel="noopener noreferrer">${esc(label)} ↗</a>`;
  const fmt=x=>x==null?"—":(x>0?"+":"")+x+"k";
  let i=prints.findIndex(r=>r.period==="2008-12");
  const serial=p=>12*Number(p.slice(0,4))+Number(p.slice(5));
  const rev=d.receipts.rev;
  function draw(audit=false) {
    const r=prints[i], doc=d.receipts[r.source], seen=prints.slice(0,i+1);
    const recent=seen.slice(-3), total=recent.length===3 && serial(r.period)-serial(recent[0].period)===2?
      recent.reduce((n,x)=>n+x.first,0):null;
    const trail=seen.filter(t=>serial(r.period)-serial(t.period)<12);
    const bound=Math.max(1,...trail.map(t=>Math.abs(t.first)));
    const st=d.stats, count=st.negativeToOther+st.otherToNegative;
    const changes=Object.entries(d.retrospective).filter(([,v])=>(v[0]<0)!==(v[2]<0));
    const bars=trail.map(t=>{
      const n=serial(r.period)-serial(t.period), height=76*Math.abs(t.first)/bound;
      return `<g><title>${t.period} · ${fmt(t.first)}</title><rect x="${13+(11-n)*40}" y="${t.first<0?90:90-height}" width="24" height="${height}" rx="3" fill="var(--${t.first<0?"red":"accent"})"/><text x="${25+(11-n)*40}" y="188" text-anchor="middle" fill="var(--muted)" font-size="11">${t.period.slice(5)}</text></g>`;
    }).join("");
    exportData=audit?{mode:"retrospective",...d}:{mode:"first prints",asOf:r.released,threeMonth:total,tradeEligible:false,
      prints:seen.map(t=>({...t,receipt:d.receipts[t.source]}))};
    main.innerHTML=title("Payroll replay","Phase 30C-1 · frozen baseline · see Economic vintages for reviewed corrections",button("export",ico("download")+" Export evidence"))+
    `<div class="gridy" id="payLab"><section class="card stack">
    <div class="split"><div class="row"><button id="payPrev" ${i===0?"disabled":""}>← Earlier</button>
    <label>Archived release · UTC<select id="payDate">${choose(prints.map((t,j)=>[j,t.released.slice(0,16).replace("T"," ")]),i)}</select></label>
    <button id="payNext" ${i===prints.length-1?"disabled":""}>Later →</button></div>${tag("Trading · ABSTAIN","gold")}</div>
    <div class="metrics" aria-live="polite">${metric("Observation",r.period,"US nonfarm payrolls")}${metric("First estimate",fmt(r.first),"Change in jobs",tone(r.first))}${metric("Three first estimates",fmt(total),total===null?"ABSTAIN · incomplete window":total<0?"Net contraction":"No net contraction")}${metric("Released · UTC",r.released.slice(11,16),r.released.slice(0,10))}</div>
    <div class="columns equal"><div><h2>First reports · thousands of jobs</h2>
    <svg viewBox="0 0 490 202" width="100%" role="img" aria-label="First payroll estimates for the trailing year. Data in adjacent table."><path d="M4 90H486" stroke="var(--muted)"/>${bars}</svg>
    <small>Month numbers · trailing year ending ${r.period}. Blank slots lack an eligible release. Each bar uses the first estimate only.</small></div>
    <div>${table(["Month","Change","BLS release UTC"],trail.slice().reverse().map(t=>[t.period,fmt(t.first),link(d.receipts[t.source],t.released.slice(0,16).replace("T"," "))]))}</div></div>
    <p>${link(doc,"Bureau of Labor Statistics")} · CES seasonally adjusted monthly changes. Archive headline agrees with BLS revision history. The embargo time is the stated publication boundary. Delivery latency is unknown. The rolling sum excludes later revisions.</p>
    <details><summary>Source receipt</summary><p style="overflow-wrap:anywhere">Fetched ${doc.fetched} · SHA-256 ${doc.sha256}</p></details></section>
    <section class="card stack"><div class="split"><h2>Revision audit</h2><button id="payAudit">${audit?"Return to first reports":"Reveal later estimates"}</button></div>
    ${audit?`<p>Retrospective only · January 1979 – September 2015. Exports now include the entire study. Third estimates precede annual benchmarking.</p>
    <div class="metrics">${metric("Changed classification",count+" / "+st.n,"Negative versus nonnegative")}${metric("Contraction disappeared",st.negativeToOther,"First negative, third ≥ 0")}${metric("Contraction appeared",st.otherToNegative,"First ≥ 0, third negative")}${metric("Three-month changes",st.rollingChanges+" / "+st.rollingN,"Overlapping windows")}</div>
    <p>Mean absolute revision · ${num(st.absoluteThousands/st.n,1)}k jobs. March and April 2003 lack complete revisions. No rolling window crosses the break.</p>
    ${table(["Changed month","First","Second","Third"],changes.map(([m,v])=>[m,...v.map(fmt)]))}
    <h2>Excluded releases</h2>${table(["Observation","Reason","Archive"],d.tape.filter(t=>t.excluded).map(t=>[t.period,esc(t.excluded),link(d.receipts[t.source],"Inspect")]))}
    ${link(rev,"BLS revision history")} · Retrieved ${rev.fetched}`:"Later estimates remain hidden. Revealing them leaves the historical replay and changes the export."}</section></div>`;
    $("#payDate").onchange=e=>{i=Number(e.target.value);draw();$("#payDate").focus();};
    $("#payPrev").onclick=()=>{i--;draw();$("#payPrev").focus();};
    $("#payNext").onclick=()=>{i++;draw();$("#payNext").focus();};
    $("#payAudit").onclick=()=>{draw(!audit);$("#payAudit").focus();};
  }
  draw();
}
