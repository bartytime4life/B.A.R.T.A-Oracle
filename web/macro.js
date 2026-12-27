"use strict";
function macro() {
  const d=globalThis.EquitAI.macro, curves=d.curves, issues=d.cpi;
  const labels=["Headline","Core"], ten=d.tenors;
  const rate=x=>x==null?"—":(x/100).toFixed(2)+"%";
  const pc=x=>x==null?"—":(x/10).toFixed(1)+"%";
  const gap=(a,b)=>a==null||b==null?null:a-b;
  const bp=v=>v==null?"—":(v>0?"+":"")+v+" bp";
  const cite=(k,text)=>`<a href="${esc(d.sources[k].url)}" target="_blank" rel="noopener noreferrer">${esc(text)} ↗</a>`;
  const control=(key,title,values,value)=>`<label>${title}<select id="${key}">${choose(values,value)}</select></label>`;
  const shift=(p,n)=>new Date(Date.UTC(+p.slice(0,4),+p.slice(5)-1+n,1)).toISOString().slice(0,7);
  let mode="known", i=issues.length-1, index=curves.length-1, base=curves.findIndex(r=>r[0]==="2007-06-29");
  let start="1990-01",end="2015-12",amount=1000;
  function chart(series,ticks,divisor) {
    const values=series.flatMap(s=>s[1]).filter(n=>n!=null);
    const lo=Math.min(...values,0), hi=Math.max(...values,1);
    const x=j=>54+550*j/(ticks.length-1),y=v=>20+166*(hi-v)/(hi-lo);
    const grid=[hi,(hi+lo)/2,lo].map(v=>`<path d="M52 ${y(v)} H616" stroke="var(--muted)" opacity=".28"/><text x="0" y="${y(v)+4}">${(v/divisor).toFixed(2)}%</text>`).join("");
    return `<svg viewBox="0 0 630 222" role="img" aria-label="Selected rates in percent. Values in table." width="100%" fill="var(--muted)" font-size="11">${grid}
    ${ticks.map((t,j)=>`<text x="${x(j)}" y="211" text-anchor="middle">${t}</text>`).join("")}
    ${series.map(([label,list],k)=>list.map((v,j)=>v==null?"":`<g stroke="var(--${["accent","blue","red"][k]})">${j&&list[j-1]!=null?`<line x1="${x(j-1)}" y1="${y(list[j-1])}" x2="${x(j)}" y2="${y(v)}" stroke-width="2.7"/>`:""}<circle cx="${x(j)}" cy="${y(v)}" r="3.3" fill="var(--${["accent","blue","red"][k]})"><title>${label} · ${ticks[j]} · ${(v/divisor).toFixed(2)}%</title></circle></g>`).join("")).join("")}</svg>
    <div class="row">${series.map(([l],k)=>`<span style="color:var(--${["accent","blue","red"][k]})">● ${l}</span>`).join("")}</div>`;
  }
  function inflation() {
    const [m,t,key,h,c]=issues[i],src=d.sources[key],seen=issues.slice(0,i+1);
    const months=Array.from({length:7},(_,n)=>shift(m,n-6));
    const history=months.map((p,j)=>{
      const first=seen.find(r=>r[0]===p);
      return [p,first?.[3][6],first?.[4][6],h[j],c[j],first?.[2]];
    });
    const data=history.map(r=>mode==="known"?[r[0],r[3],r[4]]:r.slice(0,3));
    exportData={mode,asOf:t,tradeEligible:false,unit:"tenths of a percentage point",monthlySA:data,annualNSA:[h[7],c[7]],
      sources:Object.fromEntries(seen.filter(r=>months.includes(r[0])).map(r=>[r[2],d.sources[r[2]]]))};
    return `<section class="card stack"><div class="row"><button id="mcEarlier" ${!i?"disabled":""}>← Earlier</button>
    ${control("mcRelease","BLS release · UTC",issues.map(([p,s],j)=>[j,s.slice(0,16).replace("T"," ")+" · "+p]),i)}
    <button id="mcLater" ${i===issues.length-1?"disabled":""}>Later →</button></div>
    <div class="metrics" aria-live="polite">${metric("Headline · monthly",pc(h[6]),m+" · adjusted")}${metric("Core · monthly",pc(c[6]),"Excludes food and energy")}${metric("Headline · 12 months",pc(h[7]),"Unadjusted")}${metric("Core · 12 months",pc(c[7]),"Unadjusted")}</div>
    <div class="columns equal"><div><h2>Monthly inflation · ${m}</h2>
    ${chart(labels.map((l,k)=>[l,data.map(r=>r[1+k])]),months.map(p=>p.slice(2)),10)}</div>
    <div>${table(["Period","Headline","Core","Release"],data.map(([p,x,y],j)=>[p,pc(x),pc(y),mode==="known"?cite(key,t.slice(0,10)):history[j][5]?cite(history[j][5],"Original"):"—"]))}</div></div>
    <p>${cite(key,"BLS CPI-U · Table A")} · ${mode==="known"?"Values printed together in this release.":"Each month uses its own first report."} Earlier changes can be revised. Gaps have no eligible first report. ${esc(src.note||"")}</p>
    <details><summary>Source receipt</summary><p style="overflow-wrap:anywhere">${src.fetched} · SHA-256 ${src.sha256}</p></details></section>`;
  }
  function yields() {
    const [day,...r]=curves[index],[past,...p]=curves[base], m=day.slice(0,7);
    const real=ten.map(t=>r[11+d.real.indexOf("DFII"+t.slice(0,-1))]);
    ten.forEach((t,j)=>{if(!d.real.includes("DFII"+t.slice(0,-1))||!t.endsWith("Y"))real[j]=null;});
    const spread=gap(r[8],r[4]);
    exportData={mode,day,past,tradeEligible:false,unit:"basis points",tenors:ten,nominal:r.slice(0,11),overlay:p.slice(0,11),real,
      averageEffectiveFunds:d.FEDFUNDS[m],sources:Object.fromEntries(["us","FEDFUNDS",...d.real].map(k=>[k,d.sources[k]]))};
    return `<section class="card stack"><div class="row">${[[day,"mcDay","Curve"],[past,"mcBase","Compare"]].map(([v,id,l])=>`<label>${l}<input id="${id}" type="date" value="${v}" min="1990-01-02" max="2015-12-31"></label>`).join("")}
    <button id="mcEarlier" ${!index?"disabled":""}>← Previous</button><button id="mcLater" ${index===curves.length-1?"disabled":""}>Next →</button></div>
    <small>Dates snap back to the latest observation on or before the selection. Observation dates only. No verified publication clocks.</small>
    <div class="metrics">${metric("10Y − 2Y",bp(spread),spread==null?"Unavailable":spread<0?"Inverted":"Not inverted")}${metric("10Y − 3M",bp(gap(r[8],r[1])),day)}${metric("10Y nominal − real",bp(gap(r[8],real[8])),"Yield difference")}${metric("Effective funds",rate(d.FEDFUNDS[m]),m+" · full month average")}</div>
    <div class="columns equal"><div><h2>Treasury curves · ${day}</h2>
    ${chart([[day,r.slice(0,11)],[past,p.slice(0,11)],["Real · "+day,real]],ten,100)}
    <p>Tenors are equally spaced. Missing quotes break the line. Yields do not measure realized investment returns. The nominal–real difference includes risk and liquidity effects.</p></div>
    ${table(["Term","Nominal","Compare","Real","Δ nominal"],ten.map((v,j)=>[v,rate(r[j]),rate(p[j]),rate(real[j]),bp(gap(r[j],p[j]))]))}</div>
    <small>${cite("us","US Treasury")} · Federal Reserve Board via FRED · ${["FEDFUNDS",...d.real].map(k=>cite(k,k)).join(" · ")} · Historical, retrospective only.</small></section>`;
  }
  function power() {
    const options=Object.keys(d.CPIAUCNS).map(k=>[k,k]);
    const a=d.CPIAUCNS[start],b=d.CPIAUCNS[end];
    exportData={mode,start,end,amount,indexThousandths:[a,b],source:d.sources.CPIAUCNS,tradeEligible:false};
    return `<section class="card stack"><div class="row">${control("mcStart","Base month",options,start)}${control("mcEnd","Comparison month",options,end)}
    <label>Hypothetical USD<input type="number" min="0" max="100000000" step="0.01" id="mcAmount" value="${amount}"></label></div>
    <div class="metrics">${metric("Equivalent cost",usd(amount*b/a,2),end)}${metric("Price change",pct(b/a-1),start+" to "+end)}${metric("Unchanged cash buys",usd(amount*a/b,2),"In "+start+" dollars")}</div>
    <p>${cite("CPIAUCNS","BLS CPI-U via FRED")} · Unadjusted monthly index, 1982–84 = 100. Multiply the amount by the index ratio ${b/1000} / ${a/1000}. Hypothetical national basket, zero interest, retrospective.</p></section>`;
  }
  function draw(focus) {
    main.innerHTML=title("Inflation & rates","Financial weather · historical evidence",button("export",ico("download")+" Export view"))+
      `<div class="gridy" id="macroLab"><div class="split">${control("mcMode","Research view",[["known","CPI · as published together"],["original","CPI · first estimates"],["rates","Yield curves · retrospective"],["power","Purchasing power · retrospective"]],mode)}${tag("Trading · ABSTAIN","gold")}</div>
      ${mode==="rates"?yields():mode==="power"?power():inflation()}</div>`;
    const handlers={mcMode:v=>mode=v,mcRelease:v=>i=+v,mcStart:v=>start=v,mcEnd:v=>end=v,mcAmount:v=>amount=+v,
      mcDay:v=>index=curves.findLastIndex(r=>r[0]<=v),mcBase:v=>base=curves.findLastIndex(r=>r[0]<=v)};
    for(const [id,fn] of Object.entries(handlers)){
      const el=$("#"+id);
      if(el)el.onchange=()=>{if(el.value&&el.reportValidity())fn(el.value);draw(id);};
    }
    for(const [id,n] of [["mcEarlier",-1],["mcLater",1]]){
      const el=$("#"+id);
      if(el)el.onclick=()=>{if(mode==="rates")index+=n;else i+=n;draw(id);};
    }
    if(focus)$("#"+focus)?.focus();
  }
  draw();
}
