"use strict";
function statement16(){
  const d=globalThis.EquitAI.statement16,s=d.stats,rows=globalThis.EquitAI.ghost.cases;
  const card=(name,body)=>`<section class="card stack" style="min-width:0;overflow-wrap:anywhere">${heading(name,tag("ABSTAIN","gold"))}${body}</section>`;
  const link=(url,label)=>`<a target="_blank" rel="noopener noreferrer" href="${esc(url)}">${esc(label)} ↗</a>`;
  const sel=(id,name,arr,k)=>`<label>${name}<select style="max-width:100%" id="${id}">${choose(arr,k)}</select></label>`;
  const company=(x,i)=>[String(i),x.cik+" · "+x.issuer];
  const facts=rows.filter(x=>d.facts[x.signal]),leads=rows.filter(x=>d.index[x.cik]);
  const modes=[["review","Statement reconstruction"],["events","Corporate discontinuities"],["leads","Filing timeline"],["study","Model comparison"]];
  let mode="review",index="0";
  function review(){
    const q=facts[index],v=d.facts[q.signal],a=v.amounts;
    const names={O:"Operating",I:"Investing",F:"Financing",X:"Currency",D:"Net change",B:"Opening cash",E:"Closing cash"};
    Object.assign(exportData,{signal:q.signal,statement:v});
    const max=Math.max(...Object.values(a).map(Math.abs),1);
    return card("Consolidated Q1 cash bridge",sel("stCompany","Issuer",facts.map(company),index)+
      `<p>Signal ${esc(q.accepted)} · Quarter ended ${v.end} · USD · ${link(v.url,v.acc)} · Accepted ${esc(v.accepted)}</p>`+
      Object.entries(names).filter(([k])=>k in a).map(([k,n])=>
        `<div>${n} · row ${v.review.rows[k]} <strong style="float:right">${num(a[k],0)}</strong>
        <div style="background:#8293ab22;clear:both"><div style="height:6px;background:${a[k]<0?"#e58663":"#21b79c"};width:${100*Math.abs(a[k])/max}%"></div></div></div>`).join("")+
      `<p>Both residuals equal $0. Bar length shows magnitude. Only disclosed components appear. Table ${v.review.table} · scale ×${num(v.review.scale,0)} · SHA-256 ${v.sha256}</p>`);
  }
  function events(){
    exportData.events=Object.entries(d.events).map(([k,v])=>({...d.docs[k],event:v}));
    return card("When the issuer changes",exportData.events.map(x=>`<p>${x.event[0]} · ${link(x.url,x.form)} · Accepted ${esc(x.accepted)}<br>${esc(x.event[1])}</p>`).join("")+"These annotations supply no cash-flow labels or shareholder proceeds.");
  }
  function leadsView(){
    const q=leads[index],entries=d.index[q.cik].slice().sort((a,b)=>a[1].localeCompare(b[1]));
    Object.assign(exportData,{signal:q.signal,entries});
    return card("Extended search · 145 issuers with leads",sel("stCompany","Investigation",leads.map(company),index)+
      `<p>Signal ${esc(q.accepted)} · Index dates only unless acceptance is shown. A form alone cannot establish an exit.</p>`+
      (entries.map(([form,day,key])=>{
        const r=d.docs[key.split("/").pop().slice(0,-4)];
        return `<div>${day} · ${link("https://www.sec.gov/Archives/"+key,form)} · ${r?.accepted?"Accepted "+esc(r.accepted):"Index only"}</div>`;
      }).join("")||"No matching lead in the search window."));
  }
  function study(){
    exportData.study=s;
    return card("Next Q1 positive operating cash flow",`<p>Development only · 632 training issuers. Brier score measures squared probability error. Lower is better.</p>`+
      [["same","Original"],["expanded","Expanded"]].map(([key,name])=>{
        const scores=s[key].scores;
        return `<h3>${name} · ${scores.forward.n} issuers</h3>`+
          Object.entries({frequency:"Training frequency",v12:"Frozen v12",v13:"Frozen v13",forward:"Reconstructed",timing:"With filing lag"}).map(([k,label])=>`<div>${label} <b style="float:right">${scores[k].brier.toFixed(6)}</b></div>`).join("");
      }).join("")+`<p>Lag minus reconstructed · ${s.lagLoss.delta.toFixed(6)} · industry interval [${s.lagLoss.interval.map(x=>x.toFixed(6)).join(", ")}]. Includes zero. No reliable advantage established.</p>`);
  }
  function draw(id){
    exportData={mode,design:d.design,tradeEligible:false,state:d.state};
    main.innerHTML=title("Statement lab","SEC filings · 2009–15 · Retrospective",button("export",ico("download")+" Export view"))+
      `<div id="stLab" class="gridy" style="grid-template-columns:minmax(0,1fr)"><div class="metrics">${metric("Issuers","1,574","Frozen cohort")}${metric("New bridges","28","12 positive · 16 nonpositive")}${metric("Still unknown","405","Excluded from scoring")}${metric("Headers","51","Additional filings")}</div>
      ${sel("stMode","Workspace",modes,mode)}${({review,events,leads:leadsView,study})[mode]()}</div>`;
    $("#stMode").onchange=e=>{mode=e.target.value;index="0";draw("stMode");};
    if($("#stCompany"))$("#stCompany").onchange=e=>{index=e.target.value;draw("stCompany");};
    if(id)$("#"+id).focus();
  }
  draw();
}
