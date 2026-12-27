const test=require("node:test"),assert=require("node:assert/strict");
const ctx={};
require("node:vm").runInNewContext(require("node:fs").readFileSync(require.resolve("../web/policy.js"),"utf8"),ctx);
test("refinancing preserves partial funding and symmetric cent rounding",()=>{
  assert.equal(ctx.rollover(1111000000,100,100,100).annualDeltaCents,2222000000);
  assert.equal(ctx.rollover(1000000,100,200,50).annualDeltaCents,1500000);
  assert.equal(ctx.rollover(50,-1,0,100).annualDeltaCents,-1);
  assert.equal(ctx.rollover(1000,500,500,0).gapCents,100000);
  assert.throws(()=>ctx.rollover(null,100,200,100));
  assert.throws(()=>ctx.rollover(123,100,200,101));
});
