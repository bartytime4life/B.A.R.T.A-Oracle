const {test} = require("node:test");
const assert = require("node:assert/strict");
const calc = require("../web/contract_math.js");
const received = "2030-01-01T00:00:00Z", now = Date.parse(received);
const m = {ticker:"TEST", bid:4500, ask:5000, close:"2030-01-03T00:00:00Z", received, primary:"Synthetic"};
const book = {ticker:"TEST", received, yes:[[4500,"20"]], no:[[5000,"2.00"],[4000,"4.50"]]};
const options = {count:1, side:"yes", yes:70, error:5, multiplier:100};
const run = (opt={}, data={}, contract={}) => calc.evaluate({...m,...contract},{...book,...data},{...options,...opt},now);

test("midpoint, spread and direct-member taker fee at 50 cents", () => {
  assert.deepEqual(calc.quote(m), {midpoint:0.475,spread:0.05});
  const result = run();
  assert.equal(result.fees,.0175);
  assert.equal(result.loss,.5175);
  assert.equal(result.breakEven,.5175);
  assert.ok(Math.abs(result.expected[1]-.1825)<1e-10);
  assert.equal(run({multiplier:200}).fees,.035);
});
test("depth, slippage and No complement", () => {
  const result = run({count:4});
  assert.equal(result.slippage,.2);
  assert.equal(result.loss,2.2686);
  assert.equal(result.fees,.0686);
  assert.equal(result.fills,2);
  const no = run({side:"no",yes:99,error:6});
  assert.equal(no.average,.55);
  assert.equal(no.range[0],0);
  assert.equal(no.fees,.0174);
});
test("fractional liquidity, microdollar rounding and accumulated rebate", () => {
  const result = run({}, {yes:[[3000,"2"]],no:[[6667,"0.50"],[6666,"0.50"]]});
  assert.equal(result.average,.33335);
  assert.equal(result.loss,.349);
  assert.equal(result.fees,.01565);
  assert.ok(run({}, {yes:[[3000,"2"]],no:[[6667,"0.99"]]}).reason);
});
test("abstain on invalid, stale, expired, unknown or incomplete inputs", () => {
  for (const args of [[{count:7}], [{count:1.1}], [{yes:NaN}], [{multiplier:null}],
      [{}, {yes:[]}], [{},{ticker:"OTHER"}], [{},{yes:[[5000,"3"]]}],
      [{},{received:"2029-12-31T23:58:00Z"}], [{},{},{received:"2030-01-01T00:01:00Z"}],
      [{},{},{close:received}], [{},{},{ask:null}], [{},{},{primary:""}]]) {
    const result = run(...args);
    assert.ok(result.reason);
    assert.equal(result.expected,undefined);
  }
});
