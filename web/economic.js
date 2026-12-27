"use strict";
function economic() {
  const d=globalThis.EquitAI.economic, clocks=[...new Set(d.rows.map(r=>r[2]))].sort();
  let at="2002-04-05T13:30:00Z", mode="known";
  const fmt=n=>n==null?"—":(n>0?"+":"")+num(n,0)+"k";
  const link=(key,label)=>`<a href="${esc(d.sources[key].url)}" target="_blank" rel="noopener noreferrer">${esc(label)} ↗</a>`;
  const month=(s,i)=>new Date(Date.UTC(+s.slice(0,4),+s.slice(5,7)-1-i,1)).toISOString().slice(0,7);
  const label=t=>t.slice(0,16).replace("T"," ");
  function draw() {
    const audit=mode==="audit", visible=d.rows.filter(r=>audit||(r[2]<=at&&(mode==="known"||r[1]===1)));
    const first=new Map(),latest=new Map();
    for(const r of visible){latest.set(r[0],r);if(r[1]===1)first.set(r[0],r);}
    const keys=[...new Set(visible.flatMap(r=>d.sources[r[4]+".pdf"]?[r[4],r[4]+".pdf"]:[r[4]]))];
    exportData=audit?{...d,mode}:{mode,asOf:at,series:d.series,unit:d.unit,rows:visible,
      fields:["period","stage","publishedUTC","changeThousands","source","method"],
      sources:Object.fromEntries(keys.map(k=>[k,d.sources[k]])),tradeEligible:false};
    const prev=clocks.filter(t=>t<at).pop(),next=clocks.find(t=>t>at);
    const tip=[...first.keys()].pop(), dates=tip?[0,1,2].map(j=>month(tip,j)):[];
    const ready=tip && dates.every((m,j)=>first.has(m)&&(mode==="original"||
      (latest.get(m)?.[1]===j+1&&latest.get(m)?.[2]===first.get(tip)[2])));
    const sum=map=>ready?dates.reduce((n,m)=>n+map.get(m)[3],0):null;
    const a=sum(first),b=sum(latest);
    const diff=ready&&((a<0)!==(b<0));
    const rows=[...latest.values()].reverse().slice(0,12);
    const scale=Math.max(1,...rows.flatMap(r=>[Math.abs(r[3]),Math.abs(first.get(r[0])?.[3]??0)]));
    const bars=rows.slice().reverse().map((r,i)=>{
      const x=12+40*i;
      return [first.get(r[0])?.[3],r[3]].map((n,j)=>n==null?"":`<rect x="${x+14*j}" y="${92-Math.max(0,n)*80/scale}" width="12" height="${Math.abs(n)*80/scale}" rx="2" fill="var(--${j?"accent":"muted"})"><title>${r[0]} · ${fmt(n)}</title></rect>`).join("")+
       `<text x="${x+13}" y="189" font-size="10" text-anchor="middle" fill="var(--muted)">${r[0].slice(2)}</text>`;
    }).join("");
    const last=visible.map(v=>v[2]).sort().pop(),newest=visible.filter(r=>r[2]===last);
    const report=newest[0]?.[4];
    const receipt=report?d.sources[report]:null;
    const chart=`<section class="card stack"><div class="split"><h2>Release history</h2>${tag("BLS · SA · thousands")}</div>
      <div class="columns equal"><div>
      <svg viewBox="0 0 500 208" width="100%" role="img" aria-label="First versus selected estimates. Exact values in the adjacent table."><path d="M4 92 H496" stroke="var(--muted)" stroke-dasharray="3 4"/>${bars}</svg>
      <small>Gray · first print &nbsp; / &nbsp; Teal · selected estimate. Last twelve available observations. Missing values are omitted.</small>
      </div>${table(["Month","First","Selected","Stage","Released UTC"],rows.map(([m,j,t,n,k])=>[m,fmt(first.get(m)?.[3]),fmt(n),j,link(k,label(t))]))}</div>
      ${receipt?`<details><summary>Latest evidence · ${link(report,label(newest[0][2])+" UTC")}</summary>
      <p>${esc(d.notes[report]||"BLS Employment Situation")} · ${esc(newest[0][5])}</p>
      <p style="overflow-wrap:anywhere">Retrieved ${receipt.fetched} · SHA-256 ${receipt.sha256}</p>
      ${d.sources[report+".pdf"]?link(report+".pdf","Reviewed PDF"):""}</details>`:"No verified release yet."}</section>`;
    main.innerHTML=title("Economic vintages","US payroll revisions · research only",button("export",ico("download")+" Export evidence"))+
    `<div class="gridy" id="ecoLab"><section class="card stack">
    <div class="split"><label>Evidence mode<select id="ecMode">${choose([["original","Original estimates"],["known","As known · sample releases"],["audit","Reveal retrospective audit"]],mode)}</select></label>${tag("Trading · ABSTAIN","gold")}</div>
    ${audit?`<h2>Full history revealed</h2><p>January 1994 – September 2015 observations. Includes subsequent releases through December 2015. Export includes all estimates and exceptions.</p>
    <div class="metrics">${metric("Verified estimates",d.rows.length,"Release specific")}${metric("Complete months",[...latest.keys()].filter(m=>d.rows.filter(r=>r[0]===m).length===3).length,"Three estimates")}${metric("Withheld",d.issues.length,"Unresolved stages")}</div>
    ${link("rev","BLS revision ledger")}`:
    `<div class="row"><button id="ecPrev" ${prev?"":"disabled"}>← Earlier</button><label>As of · UTC<input id="ecAt" type="datetime-local" min="1994-01-01T00:00" max="2015-12-31T23:59" value="${at.slice(0,16)}"></label>
    <button id="ecNext" ${next?"":"disabled"}>Later →</button></div>
    <div class="metrics" aria-live="polite">${metric("Latest first print",fmt(first.get(tip)?.[3]),tip||"No observation")}${metric("Three first prints",fmt(a),"Trailing sum")}${metric("Selected sum",fmt(b),mode==="original"?"First estimates only":"Stages 3 + 2 + 1",tone(b))}${metric("Sign comparison",ready?(diff?"Changed":"Same"):"ABSTAIN",ready?"Negative vs nonnegative":"Incomplete window")}</div>
    <p>${diff?"Revisions changed whether payrolls fell over these three months. ":""}Sums end at the latest verified first print. Only the first three sample releases are tracked. Annual benchmarks are excluded. Missing stages are never filled. Times are publication boundaries, not proof of delivery.</p>`}
    </section>${audit?`<section class="card stack"><h2>Withheld estimates</h2>
    ${table(["Month","Stage","Reason","Archive / ledger"],d.issues.map(([m,j,k,why,x,y])=>[m,j,link(k,why),x==null?"—":fmt(x)+" / "+fmt(y)]))}
    <h2>Release review</h2>${table(["Source","Review"],Object.entries(d.notes).sort(([a],[b])=>d.sources[a].url.localeCompare(d.sources[b].url)).map(([k,n])=>[link(k,k)+(k==="12072012"?" · "+link(k+".pdf","PDF"):""),esc(n)]))}
    <h2>All verified estimates</h2>${table(["Observation","First","Second","Third"],[...latest.keys()].reverse().map(m=>[m,...[1,2,3].map(j=>{const r=d.rows.find(v=>v[0]===m&&v[1]===j);return r?link(r[4],fmt(r[3])):"—";})]))}</section>`:chart}</div>`;
    $("#ecMode").onchange=e=>{mode=e.target.value;draw();$("#ecMode").focus();};
    if(audit)return;
    const step=(t,id)=>{if(t){at=t;draw();$(id).focus();}};
    $("#ecPrev").onclick=()=>step(prev,"#ecPrev");
    $("#ecNext").onclick=()=>step(next,"#ecNext");
    $("#ecAt").onchange=e=>{
      if(!e.target.value||!e.target.reportValidity()){e.target.value=at.slice(0,16);return;}
      step(e.target.value+":00Z","#ecAt");
    };
  }
  draw();
}
