"use strict";
function quarterly(){
  const d=globalThis.EquitAI.quarterly;
  const names={YELL:"Yellow",SAVE:"Spirit Airlines",PTRA:"Proterra",JBHT:"J.B. Hunt"};
  const money=v=>v==null?"—":usd(v/1e6,1)+"m";
  const delta=v=>v==null?"No comparison":(v>0?"+":"")+money(v)+" vs prior";
  const link=r=>`<a href="${esc(r.url)}" target="_blank" rel="noopener noreferrer">${r.filed} ↗</a>`;
  const pick=(id,label,list,v)=>`<label>${label}<select id="${id}">${choose(list,v)}</select></label>`;
  let symbol="YELL",at="2023-05-03";
  function render(){
    const list=d.frames.filter(x=>x.symbol===symbol);
    const visible=list.filter(x=>x.asOf<=at);
    const f=visible.at(-1),r=f.item,records=visible.map(x=>x.item);
    const balances=records.filter(x=>x.metric!=null||x.unused!=null);
    const b=balances.at(-1),isYellow=symbol==="YELL",amended=records.some(x=>x.liquidityFloor!=null);
    const changed=amended||f.closed;
    const q=records.filter(x=>x.metric!=null);
    const last=q.at(-1);
    const spark=(label,key,color)=>{
      const rows=balances.filter(x=>x[key]!=null);
      if(!rows.length)return "";
      const peak=Math.max(1,...rows.map(x=>Math.abs(x[key])));
      return `<div class="qwSeries"><b>${label}</b>${rows.map(x=>`<div><span>${x.report.period}</span><div><i style="width:${100*Math.abs(x[key])/peak}%;background:var(--${x[key]<0?"red":color})"></i></div><strong>${money(x[key])}</strong></div>`).join("")}</div>`;
    };
    const deadlines=f.deadlines.map(x=>[esc(x.label),x.due,x.days<0?"Elapsed · verify":x.days+" days",x.band?"≤ "+x.band+"d":x.days>365?"Beyond 1y":"Review",link(x.report)]);
    const history=records.slice().reverse().map(x=>[link(x.report),x.form,x.report.period,esc(x.note||"Quarterly measurement"),esc(x.report.accession)]);
    const limits=records.findLast(x=>x.liquidityFloor!=null);
    exportData={researchOnly:true,tradeEligible:false,release:d.sha256,review:f,history:records};
    main.innerHTML=title("Quarterly watch","Historical disclosures · USD millions · as of filing day · no live feed",button("export",ico("download")+" Export review"))+
    `<div id="qw" class="gridy"><section class="card stack">
      <div class="split"><div class="row">${pick("qwName","Borrower",Object.entries(names),symbol)}
      ${pick("qwDay","Review through",list.map(x=>[x.asOf,x.asOf+" · "+x.item.form]),at)}</div>
      <div>${tag(f.state,"gold")} · ${visible.length} reviewed filings</div></div>
      <p>${esc(f.closed?"Petition disclosed. Earlier terms are archived. Later measurements are retrospective only.":r.note||"Reported trailing adjusted EBITDA less the agreement minimum. A narrower margin merits investigation.")}</p>
      ${!f.closed&&f.alerts.length?'<div class="row">'+f.alerts.map(x=>tag(esc(x),"gold")).join("")+'</div>':""}
      ${source("SEC · "+link(r.report)+" · accepted "+esc(r.report.accepted))}
    </section>
    ${isYellow?`<div class="metrics">
      ${metric("EBITDA headroom",changed?"—":money(last.margin),changed?"Test basis changed":delta(last.marginChange))}
      ${metric("Net capacity proxy",money(last.netBaseProxy),delta(last.netBaseProxyChange))}
      ${metric("ABL availability",money(last.availability),delta(last.availabilityChange))}
      ${metric("Managed access",money(last.managed),delta(last.managedChange))}
    </div>${source("Last measured quarter · "+last.report.period+" · "+link(last.report)+" · historical balances")}
    <div class="columns equal"><section class="card stack">${heading("Covenant cushion",tag(changed?"Historical":"Measured"))}
    ${spark("Adjusted EBITDA less minimum","margin","accent")}
    <p>Signed difference in USD millions. Red shows a shortfall against the original floor. A waived test cannot establish breach.</p></section>
    <section class="card stack">${heading("Borrowing capacity",tag("Proxy","gold"))}
    ${spark("Availability plus outstanding letters of credit","netBaseProxy","blue")}
    <p>This proxy helps separate changes in outstanding letters from changes in availability. It does not measure the gross borrowing base or drawable cash.</p></section></div>
    <section class="card stack">${heading("Agreement reconciliation")}
    ${table(["10-Q / 10-K","TTM EBITDA","Floor","Difference","Test","Letters","Available","Managed"],q.map(x=>[link(x.report),money(x.metric),money(x.floor),money(x.margin),x.test,money(x.letters),money(x.availability),money(x.managed)]))}
    </section>`:b?`<section class="card stack">${heading("Revolving credit",tag("Last reported"))}
    ${spark(symbol==="JBHT"?"Nominal unused commitment":"Reported undrawn amount","unused","blue")}
    ${source("SEC · last balance "+link(b.report)+" · numeric covenant headroom unavailable")}
    </section>`:""}
    ${limits?`<section class="card stack">${heading("Liquidity minimum",tag(money(limits.liquidityFloor)))}
    <p>Agreement-defined balance unavailable. No headroom estimate. ${link(limits.report)}</p></section>`:""}
    <section class="card stack">${heading("Deadline calendar",tag(at))}
    ${deadlines.length?table(["Obligation or condition","Date","Time left","Window","Source"],deadlines):'<p>'+(f.closed?"No prepetition countdown.":"No exact dates reviewed yet.")+'</p>'}
    <p>Intervals start on the selected review day. Conditional dates can change. An elapsed date requires verification.</p>
    </section>
    <section class="card stack">${heading("Disclosure history")}
    ${table(["Filed","Form","Report date","Evidence note","Accession"],history)}
    <small>Selected filings only. The archive cannot establish continuous compliance. New filings require separate review. The quarterly monitor cannot authorize trades.</small></section></div>`;
    document.getElementById("qwName").onchange=e=>{
      symbol=e.target.value;at=d.frames.filter(x=>x.symbol===symbol&&!x.closed).at(-1).asOf;
      render();document.getElementById("qwName").focus({preventScroll:true});
    };
    document.getElementById("qwDay").onchange=e=>{
      at=e.target.value;render();document.getElementById("qwDay").focus({preventScroll:true});
    };
  }
  render();
}
