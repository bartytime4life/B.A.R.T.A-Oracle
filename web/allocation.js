"use strict";
function allocation(){
  const d=globalThis.EquitAI.allocation;
  const periods=["1928-2015","1928-1969","1970-1999","2000-2015"];
  const dynamic=["Trend","Momentum","Volatility","Blend"];
  const policy={
    Trend:"Invest when the market is above its ten-month moving average.",
    Momentum:"Invest when the market beats bills over the trailing twelve months.",
    Volatility:"Scale exposure toward 10% annualized volatility using twelve months of returns.",
    Blend:"Average the trend and volatility allocations."
  };
  const settings={alRule:"Trend",alEra:periods[0],alCost:"10"};
  const sel=(k,label,opts)=>`<label>${label}<select id="${k}">${choose(opts.map(x=>[x,x]),settings[k])}</select></label>`;
  const pp=v=>(v>0?"+":"")+num(v*100,2)+" pp";
  const year=v=>v.slice(0,4)+"–"+v.slice(-4);
  const dateLabel=m=>String(m).slice(0,4)+"-"+String(m).slice(4);
  const primary=d.runs["1928-2015-10"].Trend;
  function paint(){
    const {alRule:k,alEra:e,alCost:b}=settings;
    const rows=d.runs[e+"-"+b],x=rows[k],y=x.matched;
    const compare=periods.slice(1).map(p=>[p,d.runs[p+"-"+b][k]]);
    const limit=Math.max(.01,...compare.map(([,m])=>Math.abs(m.edge)));
    const chartRows=compare.map(([p,m])=>{
      const width=Math.abs(m.edge)/limit*48;
      return `<div class="alBar"><span>${year(p)}</span><svg viewBox="0 0 100 9" preserveAspectRatio="none" aria-hidden="true">
      <line x1="50" x2="50" y1="0" y2="9" stroke="var(--muted)" stroke-width=".6"/>
      <rect x="${m.edge<0?50-width:50}" y="2" width="${width}" height="5" fill="var(--${m.edge<0?"red":"accent"})"/></svg>
      <b>${pp(m.edge)}</b></div>`;
    }).join("");
    const names={factors:"US equity & bills",old:"July 2015 archive",cpi:"CPI-U · NSA",unemp:"Unemployment · NSA",bill:"3-month bill discount rate",dgs:"10-year Treasury yield"};
    exportData={...d,selection:{...settings}};
    main.innerHTML=title("Allocation lab","US equity and Treasury bills · historical research only",button("export",ico("download")+" Export statistics"))+
    `<div class="gridy" id="alLab">
    <section class="card stack">
      <div class="split"><div class="row">${sel("alRule","Strategy",dynamic)}${sel("alEra","Study period",periods)}${sel("alCost","Cost · bp per trade",["0","10","25","50"])}</div>${tag("ABSTAIN","gold")}</div>
      <p>${policy[k]} One full month separates the last signal observation and the return month. Exposure cannot exceed 100%.</p>
      <div class="metrics" aria-live="polite">${metric("Annual growth",pct(x.cagr),pct(x.real)+" after inflation")}${metric("Matched growth",pct(y.cagr),"Constant equity target")}${metric("Timing difference",pp(x.edge),"Annualized",tone(x.edge))}${metric("Worst drawdown",pct(x.drawdown),pct(y.drawdown)+" matched")}</div>
      <div class="columns equal">
        <div class="alBlock"><h2>Average allocation</h2>
          <div class="alMix">
            <svg viewBox="0 0 120 120" role="img" aria-label="${pct(x.exposure)} in stocks">
            <circle cx="60" cy="60" r="50" stroke="var(--blue)" fill="none" stroke-width="10"/>
            <circle cx="60" cy="60" r="50" stroke="var(--accent)" fill="none" stroke-width="10" transform="rotate(-90 60 60)" pathLength="100" stroke-dasharray="${100*x.exposure} 100"/>
            <text x="60" y="59" text-anchor="middle" fill="var(--ink)" font-size="18" font-weight="700">${pct(x.exposure,1)}</text>
            <text x="60" y="75" text-anchor="middle" fill="var(--muted)" font-size="10">US equity</text></svg>
            <div>${lines([["Bills",pct(1-x.exposure,1)],["Volatility",pct(x.volatility,1)],["Turnover / yr",pct(x.turnover,0)]])}</div>
          </div>
          <small>${year(e)} · The matched control uses hindsight to hold this average equity weight.</small>
        </div>
        <div class="alBlock"><h2>Timing difference by era</h2>
          ${chartRows}<small>Each era restarts separately. Left of zero means the fixed allocation earned more.</small>
        </div>
      </div>
      ${source("Fama/French US factors · October 2026 cut · BLS CPI-U via FRED · 1928–2015 · monthly research returns")}
    </section>
    <section class="card stack">${heading("Strategy comparison",tag(year(e)))}
    ${table(["Strategy","Growth / yr","Real / yr","Drawdown","Volatility","Equity","Underwater¹","$1,000 ends at"],Object.entries(rows).sort((a,b)=>b[1].cagr-a[1].cagr).map(([name,m])=>[name===k?tag(esc(name),"accent"):esc(name),pct(m.cagr),pct(m.real),pct(m.drawdown),pct(m.volatility),pct(m.exposure,1),m.underwater+" mo",usd(m.multiple*1000,0)]))}
    <small>¹ Longest consecutive month-ends below the previous peak. Hypothetical nominal ending values, no taxes or deposits. Fixed portfolios hold bills for the balance.</small>
    ${x.risk?lines([["Fixed weight matching volatility",pct(x.risk.exposure)],["Difference vs volatility control",pp(x.cagr-x.risk.cagr)]]):""}
    </section>
    <section class="card stack">${heading("Can we rely on the trend result?",tag("Fixed primary test"))}
    <p>1928–2015 · Trend · 10 bp. These checks stay fixed when you explore other scenarios.</p>
    ${lines([["Annual difference vs matched weight",pp(primary.edge)],["95% block bootstrap interval",primary.interval.map(pp).join(" to ")],["Shifted schedules at least as good",primary.asGood+" of "+primary.shifts],["1928–2014 · earlier data cut",pp(d.vintage.old.edge)],["1928–2014 · later data cut",pp(d.vintage.factors.edge)]])}
    <p>The interval includes zero and the trend rule lagged its control in 1970–1999. No strategy qualifies for promotion. January 2016 onward remains unscored.</p></section>
    <section class="card stack">${heading("Economic context",tag("Descriptive"))}
    ${table(["Period","3-month bill¹","10-year yield¹","Unemployment¹"],periods.slice(1).map(p=>[year(p),...["bill","dgs","unemp"].map(t=>{const a=d.eras[p.slice(0,4)][t];return num(a.mean)+"% · "+a.n+" mo";})]))}
    <small>¹ Monthly averages of available observations. Coverage varies by series. Federal Reserve Board and BLS via FRED. Revised data do not drive signals.</small>
    <details><summary>Archive receipts and data gaps</summary>
    ${table(["Source","Range","Missing"],Object.entries(names).map(([id,name])=>{const r=d.sources[id];return [name,dateLabel(r.start)+" – "+dateLabel(r.end),r.missing.map(dateLabel).join(", ")||"None"];}))}
    <p>October 2025 CPI and unemployment observations are missing. Neither is filled. Source addresses and SHA-256 receipts are in the export.</p>
    <a href="https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html" target="_blank" rel="noopener noreferrer">French Data Library · use terms ↗</a></details></section></div>`;
    for(const id of Object.keys(settings))document.getElementById(id).onchange=event=>{
      settings[id]=event.target.value;paint();document.getElementById(id).focus({preventScroll:true});
    };
  }
  paint();
}
