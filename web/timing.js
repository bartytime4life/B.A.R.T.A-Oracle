"use strict";
function timing(){
  const d=globalThis.EquitAI.timing;
  const link=(u,t)=>`<a href="${esc(u)}" target="_blank" rel="noopener noreferrer">${esc(t)} ↗</a>`;
  const pick=(id,label,v,list)=>`<label>${label}<select id="${id}">${choose(list,v)}</select></label>`;
  const options=arr=>arr.map(v=>[String(v),String(v)]);
  const points=v=>num(v*100,2)+" pp";
  const repeat=d.rows.filter(x=>x.group==="Repeat");
  const cases=d.rows.filter(x=>x.group==="Case");
  const values={tmRule:"cash",tmDelay:"0",tmDays:"20",tmCost:"25",tmEvent:"Case-IRBT"};
  let reveal=false;
  function paint(){
    const {tmRule:rule,tmDelay:a,tmDays:h,tmCost:c,tmEvent:id}=values;
    const score=(delay,length)=>d.scores[[rule,delay,length,c].join("-")];
    const s=score(a,h);
    const path=x=>x.paths?.find(p=>p.delay===+a&&p.length===+h);
    const list=repeat.filter(x=>!x.excluded).map(x=>{
      const v=path(x),r=v.net[c];
      return [link(x.report.url,x.symbol),x.phase,v.entry,v.exit,x[rule]?tag("Skip","gold"):"Hold",
        pct(r),pct(x[rule]?0:r),points(s.without[x.symbol])];
    });
    const x=d.rows.find(t=>t.group+"-"+t.symbol===id),v=path(x);
    const pulse=[0,1,5].map(i=>[i===0?"First eligible open":"+"+i+" sessions",...[1,5,20].map(j=>{
      const n=score(i,j).difference;
      return `<b class="${tone(n)}">${points(n)}</b>`;
    })]);
    exportData={...d,selection:{...values}};
    main.innerHTML=title("Event timing","2025 filing study · SEC EDGAR and Market History · research only",button("export",ico("download")+" Export study"))+
    `<div id="timing29" class="gridy">
      <section class="card stack">
        ${heading("Did waiting change the result?",tag("ABSTAIN","gold"))}
        <div class="row">${pick("tmRule","Skip when",rule,[["cash","Cash fell"],["dual","Cash and operating flow fell"]])}
        ${pick("tmDelay","Extra sessions",a,options([0,1,5]))}${pick("tmDays","Holding sessions",h,options([1,5,20]))}
        ${pick("tmCost","Cost per side · bp",c,options([0,10,25,50,100]))}</div>
        <div class="metrics">${metric("Always invest",pct(s.hold),s.n+" annual reports")}${metric("With warning",pct(s.screen),"Skipped events earn 0%")}
        ${metric("Difference",points(s.difference),"Mean across events",tone(s.difference))}${metric("Per $1,000",usd(s.difference*1000),"Hypothetical · pre-tax")}</div>
        ${lines([["Same cash allocation · remaining funds split evenly",pct(s.matched)],["Selection effect",points(s.selection)],["Subsets matching or beating the rule",s.atLeast+" of "+s.masks]])}
        <p>Follow-up check · ${s.invested} of ${s.n} slots invested. All equally sized subsets are counted, including the rule itself. These are descriptive comparisons.</p>
        ${table(["Entry delay","Hold 1 session","Hold 5","Hold 20"],pulse)}
        <p>Difference from always investing, in percentage points. The primary comparison uses the first eligible open, 20 sessions and 25 bp. Overlapping windows are not a portfolio.</p>
      </section>
      <section class="card stack">
        ${heading("Replay a disclosure",tag(x.group))}
        ${pick("tmEvent","Event · SEC acceptance in Eastern time",id,[...cases,...repeat,...d.rows.filter(t=>t.group==="Original")].map(t=>[t.group+"-"+t.symbol,t.symbol+" · "+t.eastern]))}
        ${lines([["Signal",esc(x.label||(x.excluded?"Unscored":x[rule]?"Skip":"Hold"))],["SEC record",link(x.report.url,x.report.accepted)],["Session",x.phase],["First eligible open",x.first]])}
        ${x.notice?`<p>Earlier ${link(x.notice.exhibit,"earnings exhibit")} · ${esc(x.notice.accepted)}. The 10-K is the decision timestamp. First public availability is unconfirmed.</p>`:""}
        ${x.balances?`<p>Prior → current · USD millions · Cash ${x.balances.map(t=>t==null?"unknown":num(t/1e6,2)).join(" → ")} · Operating flow ${x.flows.map(t=>num(t/1e6,2)).join(" → ")}</p>`:""}
        ${x.excluded?`<p>${esc(x.excluded)}</p>`:`<button id="tmReveal" aria-expanded="${reveal}">${reveal?"Hide":"Reveal"} outcome</button>
          ${reveal?`<p>Previous close to first eligible open · ${pct(x.gap)}. ${v.blocked?"No verified exit in this window.":v.entry+" → "+v.exit+" · Net if invested "+pct(v.net[c])+" · Cash 0%."}</p>
          <p>${link(x.action.url,"Distribution evidence")} · ${x.div?link(x.div[3],"$"+x.div[1]+" ex-date assumption "+x.div[0]):"No distribution identified in window"}. Market History ID ${x.receipt.providerId}.</p>`:""}`}
      </section>
      <section class="card stack">${heading("Issuer contributions")}
        ${table(["Issuer","Filing","Entry","Exit","Rule","Invest","Screen","Without issuer"],list)}
        <p>Last column shows the difference if one issuer is removed. Prices are regular-session open references. Fills, spread and size are unverified.</p>
        <details><summary>Coverage and exclusions</summary><p>All eleven 2023 events lack eligible prices. The 2025 repeat omits prior bankruptcies and American's noncomparable cash. iRobot and Nikola are separate cases. No same-day entry after the opening bell. No taxes or interest.</p>
        <p>Source receipts and scenario results are included in the export. Raw bars stay private. ${link("https://getmarkethistory.com/docs/terms","Data license")}</p></details>
      </section></div>`;
    for(const name of Object.keys(values)) document.getElementById(name).onchange=e=>{
      values[name]=e.target.value;reveal=false;paint();document.getElementById(name).focus({preventScroll:true});
    };
    const toggle=document.getElementById("tmReveal");
    if(toggle) toggle.onclick=()=>{reveal=!reveal;paint();document.getElementById("tmReveal").focus({preventScroll:true});};
  }
  paint();
}
