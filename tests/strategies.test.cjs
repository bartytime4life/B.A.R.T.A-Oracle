const { test } = require("node:test"), a = require("node:assert/strict");
const study = JSON.parse(require("node:fs").readFileSync(require("node:path").join(__dirname, "../evidence/allocation.json")));
const { strategySize, strategySizes, strategyHeld, strategyOrder } = require("../web/strategies.js");

test("A strategy is sized so that its worst fall meets the limit", () => {
  const cash = { cagr: 0.03 };
  const all = strategySize({ cagr: 0.07, drawdown: -0.2 }, cash, 0.3);
  a.deepEqual([all.share, all.growth], [1, 0.07]);
  const part = strategySize({ cagr: 0.09, drawdown: -0.75 }, cash, 0.5);
  a.ok(Math.abs(part.share - 0.5) < 1e-9 && Math.abs(part.fall - 0.5) < 1e-9 && Math.abs(part.growth - 0.06) < 1e-9);
});
test("The estimate is never kinder than the mixes the study measured", () => {
  for (const [period, runs] of Object.entries(study.runs)) for (const share of [0.5, 0.6, 0.8]) {
    const real = runs[`${share * 100}% equity`], fall = 1 - (1 + runs.Equity.drawdown) ** share;
    a.ok(fall >= -real.drawdown - 1e-9, period + share);
    a.ok(runs.Bills.cagr + share * (runs.Equity.cagr - runs.Bills.cagr) <= real.cagr + 1e-9, period + share);
  }
});
test("A higher limit never means less in a strategy, and the fall stays inside it", () => {
  for (const period of ["1928-2015", "1928-1969", "1970-1999", "2000-2015"]) {
    let last = strategySizes(study, period, 0.05);
    for (let limit = 0.1; limit <= 0.6; limit += 0.1) {
      const now = strategySizes(study, period, limit);
      now.forEach((r, i) => a.ok(r.share >= last[i].share && r.fall <= limit + 1e-9 && r.share <= 1));
      last = now;
    }
  }
});
test("The steady mix is compared with itself at zero", () => {
  a.deepEqual(strategyHeld(study, "Steady", 0.3).map(v => v.gap), [0, 0, 0]);
  a.equal(strategyHeld(study, "Trend", 0.3).length, 3);
});
test("An order goes to the share, within cash and limits, and never sells what is not there", () => {
  const s = { equity: 1000000, cash: 900000, limits: { order: 250000, reserve: 50000 }, quotes: { us: { bid: 9990, ask: 10000 } }, positions: [] };
  a.deepEqual(strategyOrder(s, 0.2), { side: "buy", shares: 20, limit: 10000, now: 0, part: false });
  a.deepEqual(strategyOrder(s, 0.9), { side: "buy", shares: 25, limit: 10000, now: 0, part: true });
  a.equal(strategyOrder({ ...s, cash: 60000 }, 0.9).shares, 1);
  const held = { ...s, positions: [{ fund: "us", shares: 30, value: 299700 }] };
  a.deepEqual([strategyOrder(held, 0).side, strategyOrder(held, 0).shares], ["sell", 30]);
  a.equal(strategyOrder(held, 0.3).shares, 0);
  a.equal(strategyOrder({ ...s, quotes: {} }, 0.5), null);
});
