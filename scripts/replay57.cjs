"use strict";
// Independent replay for the pinned public panels. Does not open a local journal.
const fs=require('node:fs'),zlib=require('node:zlib'),path=require('node:path');
const replay=(raw,cpi)=>{
const sum=x=>x.reduce((s,t)=>s+t,0),avg=x=>sum(x)/x.length,logistic=z=>1/(1+Math.exp(-z)),dot=(x,b)=>sum(x.map((a,i)=>b[i]*a)),sq=x=>x*x;
function fit(rows,inputs){
 const dim=inputs.length; let b=Array(dim).fill(0)
 for(let t=0;t<40;t++){
 let grad=b.map((v,i)=>i?-v:0),M=b.map((_,i)=>b.map((_,j)=>Number(i===j&&j>0)))
 for(const {x,y} of rows){
 let p=logistic(dot(inputs.map((_,i)=>x[i]),b));
 for(let i=0;i<dim;i++){grad[i]+=x[i]*(y-p);for(let j=0;j<dim;j++)M[i][j]+=x[i]*x[j]*p*(1-p)}}
 if(Math.max(...grad.map(Math.abs))<1e-9)return logistic(dot(inputs,b))
 for(let i=0;i<dim;i++){
 let a=M[i][i]; M[i]=M[i].map(x=>x/a);grad[i]/=a;
 for(let k=0;k<dim;k++)if(k!==i){let v=M[k][i];M[k]=M[k].map((x,j)=>x-v*M[i][j]);grad[k]-=v*grad[i]}}
 b=b.map((x,i)=>x+grad[i])}
 throw Error('fit')}
function stat(rows,key,ref){
 const q=rows.map(r=>r[key]), n=rows.length,loss=k=>rows.map(r=>sq(r[k]-r.y)),x=loss(key),delta=x.map((v,i)=>v-sq(rows[i][ref]-rows[i].y)),
 log=k=>rows.map(r=>-Math.log(Math.min(.999999,Math.max(.000001,1-Math.abs(r[k]-r.y))))),
 area=z=>{let c=avg(z),w=Array(12).fill(0).concat(z.map(a=>a-c),Array(12).fill(0));let v=0;for(let i=12;i<w.length;i++)v+=sq(sum(w.slice(i-12,i+1)))/13;
 return {ci:[c-1.96*Math.sqrt(v)/n,c+1.96*Math.sqrt(v)/n],eff:Math.min(n,n*sum(w.map(sq))/v)}},
 ece=sum([0,1,2,3,4].map(i=>Math.abs(sum(rows.filter(r=>Math.min(4,Math.floor(5*r[key]))===i).map(r=>r[key]-r.y)))))/n;
 return {n,brier:avg(x),log:avg(log(key)),ece,misses:rows.filter(r=>(r[key]>=.5)!==!!r.y).length,stability:avg(q.slice(1).map((x,i)=>Math.abs(x-q[i]))),eff:area(x).eff,delta:avg(delta),ci:area(delta).ci,logci:area(log(key).map((x,i)=>x-log(ref)[i])).ci}}
const weather=[],wtest=[];
for(const [day,cut,fs,os] of raw){
 if(!fs.length||!os.length)continue; const [issue,f]=fs.at(-1),[pub,o]=os[0];if(!(day<'2016'&&pub<'2016'&&issue<cut&&Date.parse(cut)-Date.parse(issue)<=14400000&&pub.slice(0,10)===new Date(Date.parse(day)+86400000).toISOString().slice(0,10)))throw Error("vintage")
 const r={day,pub,x:[1,(f-60)/10],y:Number(o>60),raw:+(f>60)}
 if(day>='2015'){let seen=weather.filter(x=>x.pub<cut);let season=seen.filter(x=>x.day.slice(5,7)===day.slice(5,7));r.logistic=fit(seen,r.x);r.month=(sum(season.map(y=>y.y))+1)/(season.length+2);wtest.push(r)}
 weather.push(r)}
const hist=[],panels=[[],[]]
for(let i=1;i<cpi.length;i++){
 let [day,pub,,a]=cpi[i],[prev,prevPub,,u,v]=cpi[i-1];if(new Date(Date.parse(day+"-01")-86400000).toISOString().slice(0,7)!==prev)continue;
 let cut=new Date(Date.parse(pub)-86400000).toISOString();if(!(prevPub<cut&&pub<'2016'))throw Error('timing')
 let r={day,pub,x:[1,u[6]/10,v[6]/10],y:+(a[6]>2)}
 if(day>='2002'){let rows=hist.filter(x=>x.pub<cut);r.headline=fit(rows,r.x.slice(0,2));r.core=fit(rows,r.x);panels[+(day>='2008')].push(r)}
 hist.push(r)}
if(weather.length!==724||wtest.length!==361||panels[0].length!==72||panels[1].length!==95)
 throw Error("Public evidence coverage changed");
return {pairs:weather.length,rawMiss:wtest.filter(r=>r.raw!==r.y).length,weather:stat(wtest,'logistic','month'),season:stat(wtest,'month','month'),cpi:panels.map(p=>[stat(p,'headline','headline'),stat(p,'core','headline')])}
};
function check(data){
 const result=replay(data.weather,data.cpi);
 const rounded=(x,value)=>Math.abs(x-value)<0.00000051;
 if(result.rawMiss!==19||result.weather.misses!==16||
    !rounded(result.weather.brier,.028341)||!rounded(result.season.brier,.088680)||
    !rounded(result.cpi[0][0].brier,.254544)||!rounded(result.cpi[0][1].brier,.255408)||
    !rounded(result.cpi[1][0].brier,.217263)||!rounded(result.cpi[1][1].brier,.217080)||
    result.cpi.some(panel=>panel[1].ci[0]>=0||panel[1].ci[1]<=0))
   throw Error("Historical replay mismatch");
 return result;
}
module.exports={check};
if(require.main===module){
 const read=name=>JSON.parse(fs.readFileSync(path.resolve(__dirname,'..','evidence',name),'utf8'));
 const weather=read('event54-weather.json').rows;
 const macro=JSON.parse(zlib.inflateSync(Buffer.from(read('macro.json').payload,'base64')));
 if(macro.tradeEligible!==false)throw Error('Unexpected evidence');
 console.log(JSON.stringify({classification:'Historical only',verdict:'ABSTAIN',...check({weather,cpi:macro.cpi})},null,2));
}
