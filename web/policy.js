"use strict";
function rollover(usd, benchmark, spread, percent) {
  if (![usd,benchmark,spread,percent].every(Number.isSafeInteger) || usd<0 || usd>900000000000 ||
      percent<0 || percent>100 || Math.max(Math.abs(benchmark),Math.abs(spread))>1000)
    throw new RangeError("Invalid refinancing inputs");
  const fundedCents=usd*percent, n=BigInt(fundedCents)*BigInt(benchmark+spread);
  return {fundedCents,gapCents:usd*100-fundedCents,
    annualDeltaCents:Number((n+(n<0n?-5000n:5000n))/10000n)};
}
function policy(){
  const d=globalThis.EquitAI.policy;
  const select=(id,label,choices,value)=>`<label>${label}<select id="${id}">${choose(choices,value)}</select></label>`;
  const link=(url,label)=>`<a href="${esc(url)}" target="_blank" rel="noopener noreferrer">${esc(label)} ↗</a>`;
  const levels=([,lo,hi])=>[...new Set([lo,hi])].map(x=>(x/100).toFixed(2)).join("–")+"%";
  const dollars=c=>usd(c/100,2);
  const shock=[-500,-300,-200,-100,0,100,200,300,500].map(n=>[n,(n>0?"+":"")+n+" bp"]);
  let at="2015-12-31",mode="board",key="",base=100,spread=100,fraction=100;
  function board(){
    const events=d.events.filter(r=>r[0]<=at).map(([day,name,s,url,m])=>
      [day,name,s<=at?s:null,s<=at?url:null,m<=at?m:null]);
    const actions=d.targets.filter(r=>r[0]<=at);
    const current=actions.at(-1), year=at.slice(0,4);
    const calendar=d.calendar+year+".htm";
    exportData={...exportData,events,actions,calendar,tables:d.tables,unit:"target bounds in basis points",
      fields:["meeting end","label","statement","source","minutes"],targetFields:["Board date","low","high"]};
    const x=day=>10+860*(Date.parse(day)-Date.parse("1994-01-01"))/(Date.parse("2016-01-01")-Date.parse("1994-01-01"));
    const stair=i=>actions.map((r,j)=>j?`H${x(r[0])}V${170-r[i]*.22}`:`M${x(r[0])},${170-r[i]*.22}`).join("")+"H"+x(at);
    const thisYear=events.filter(r=>r[0].startsWith(year)).reverse();
    return `<section class="card stack">
      ${heading("Federal funds target",link(calendar,year+" calendar"))}
      <div class="metrics">${metric("Last Board level",current?levels(current):"—",current?.[0]||"No action in window")}
      ${metric("Target changes",actions.length,"Since January 1994")}
      ${metric("Calendar entries",events.length,"Retrospective archive")}
      ${metric("Linked releases",events.filter(r=>r[2]).length,"Date precision only")}</div>
      ${current?`<svg viewBox="0 0 880 200" width="100%" role="img" aria-label="Board target bounds from 1994 through ${at}, from zero to seven percent">
      ${[0,2,4,6].map(v=>`<path d="M10 ${170-v*22}h860" stroke="currentColor" opacity=".14"/><text x="10" y="${166-v*22}" fill="currentColor">${v}%</text>`).join("")}
      ${[1994,1998,2002,2006,2010,2014].map(y=>`<text x="${x(y+"-01-01")}" y="194" fill="currentColor">${y}</text>`).join("")}
      ${[1,2].map(i=>`<path d="${stair(i)}" fill="none" stroke="${i===1?"#d49939":"#16ad9b"}" stroke-width="3"/>`).join("")}</svg>`:""}
      <p>Upper bound in teal, lower in amber. Board of Governors · ${d.tables.map((t,i)=>link(t,i?"2003–15":"1994–2002")).join(" · ")} · reviewed ${d.reviewed}. Target levels are not effective funds transactions or corporate rates.</p>
      ${at>="2015-12-16"?`<p>${link(d.note,"December 16 implementation note")} · announced December 16, effective December 17. The chart steps on implementation.</p>`:""}
      ${heading(year+" meeting archive")}
      <p>Meeting dates come from later archives. Missing links or minutes may reflect the cutoff or absent evidence. No intraday eligibility.</p>
      ${table(["Meeting or call","Statement","Minutes released"],thisYear.map(([,name,s,url,m])=>[esc(name),s?link(url,s):"—",m||"—"]))}
      <details><summary>All target changes through ${at}</summary>${table(["Board date","Target","Statement"],actions.slice().reverse().map(r=>{
        const day=r[0]==="2015-12-17"?"2015-12-16":r[0],e=events.find(t=>t[2]===day);
        return [r[0],levels(r),e?link(e[3],day):"—"];
      }))}</details></section>`;
  }
  function debt(){
    const rows=d.schedules.filter(r=>r.accepted.slice(0,10)<=at && r.filed<=at).reverse();
    const r=rows.find(x=>x.accession===key)||rows[0];
    if(!r)return '<section class="card">ABSTAIN · No qualifying filing by this date. Try December 2015.</section>';
    key=r.accession;
    const amounts=r.usd, y=+r.end.slice(0,4), total=amounts.reduce((a,b)=>a+b,0);
    const calc=x=>rollover(x.usd[0],base,spread,fraction);
    const result=calc(r), peers=rows.filter(x=>x.end===r.end);
    exportData={...exportData,filing:r,benchmarkBp:base,spreadBp:spread,rolloverPercent:fraction,result,
      comparison:peers.map(x=>({filing:x,result:calc(x)})),tags:d.tags,assumption:"Annualized change on replaced first-year principal only"};
    return `<section class="card stack">
      ${heading("Principal coming due",link(r.url,"Original 10-K"))}
      <div class="row">${select("pfCompany","Company and fiscal year",rows.map(x=>[x.accession,x.name+" · "+x.end.slice(0,4)]),key)}</div>
      <p>${esc(r.scope)} · as of ${r.end} · SEC acceptance ${r.accepted} · ${r.accession}</p>
      ${amounts.map((v,i)=>`<div class="split"><b>${i===5?"After "+(y+5):y+i+1}</b><meter aria-label="Principal bucket ${i+1}" min="0" max="${Math.max(...amounts)}" value="${v}"></meter><span>${usd(v,0)}</span></div>`).join("")}
      <p>First year holds ${pct(amounts[0]/total)} of the reported schedule. These are year-end amounts. Some payments may precede filing.</p>
      ${heading("Replacement financing",tag("Hypothetical","gold"))}
      <div class="row">${select("pfBase","Benchmark change",shock,base)}${select("pfSpread","Credit spread change",shock,spread)}
      ${select("pfFraction","Refinanced", [0,25,50,75,100].map(n=>[n,n+"%"]),fraction)}</div>
      ${lines([["Replaced principal",dollars(result.fundedCents)],["Other funding needed",dollars(result.gapCents)],["Annual interest change",dollars(result.annualDeltaCents)]])}
      <p>Replaced principal × (${base} + ${spread}) ÷ 10,000. Annualized against retiring terms. Other funding needed is before cash or facilities. Zero rollover leaves the full amount to fund. No coupon, hedge, fee, exact maturity or default assumptions.</p>
      ${heading(y+" filings available by cutoff")}
      ${table(["Issuer","Year one","Other funding","Annual Δ"],peers.map(x=>[link(x.url,x.name),usd(x.usd[0],0),dollars(calc(x).gapCents),dollars(calc(x).annualDeltaCents)]))}
      <p>Different debt definitions. Selected transportation archive only. Inclusion requires six unambiguous buckets and a filing match.</p></section>`;
  }
  function draw(focus){
    exportData={mode,asOf:at,tradeEligible:false,protocol:d.protocol,reviewed:d.reviewed};
    main.innerHTML=title("Fed & refinancing","Historical research · calendar-day cutoffs",button("export",ico("download")+" Export view"))+
      `<div class="gridy" id="policyLab"><div class="row">${select("pfMode","View",[["board","Federal Reserve"],["debt","Corporate refinancing"]],mode)}
      <label>Through date <input id="pfDay" type="date" min="1994-01-01" max="2015-12-31" value="${at}"></label>
      ${tag("Trading · ABSTAIN","gold")}</div>${mode==="board"?board():debt()}</div>`;
    for(const [id,set] of Object.entries({pfMode:v=>mode=v,pfDay:v=>at=v,pfCompany:v=>key=v,
      pfBase:v=>base=+v,pfSpread:v=>spread=+v,pfFraction:v=>fraction=+v})){
      const el=$("#"+id);
      if(el)el.onchange=()=>{if(el.value&&el.reportValidity())set(el.value);draw(id);};
    }
    if(focus)$("#"+focus)?.focus();
  }
  draw();
}
