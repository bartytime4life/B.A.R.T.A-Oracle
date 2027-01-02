const { test } = require("node:test"), a = require("node:assert/strict");
const o = require("../web/odds.js");
const near = (x, y, e = 1e-9) => a.ok(Math.abs(x - y) < e, `${x} is not ${y}`);
const above = (at, p) => ({ strike: ["greater", at, null], p }), range = (low, high, p) => ({ strike: [low === null ? "less" : high === null ? "greater" : "between", low, high], p });
const p = r => r.p;

test("A price needs a bid and an ask close together", () => {
  near(o.oddsMiddle(0.4, 0.5), 0.45);
  near(o.oddsMiddle(null, 0.02), 0.01);
  near(o.oddsMiddle(0.98, null), 0.99);
  a.equal(o.oddsMiddle(0.4, 0.6), null);
  a.equal(o.oddsMiddle(null, null), null);
});
test("Steps become ranges that add up to one, and never go below zero", () => {
  const bins = o.oddsRanges([above(3, 0.2), above(1, 0.9), above(2, 0.5)], p);
  a.deepEqual(bins.map(b => [b.low, b.high]), [[null, 1], [1, 2], [2, 3], [3, null]]);
  [0.1, 0.4, 0.3, 0.2].forEach((v, i) => near(bins[i].p, v));
  near(o.oddsLevel(bins, 0.5), 2);
  const mixed = o.oddsRanges([above(1, 0.5), above(2, 0.6), above(3, 0.1)], p);  // The first two disagree.
  a.ok(mixed.every(b => b.p >= 0));
  near(mixed.reduce((s, b) => s + b.p, 0), 1);
  near(mixed[0].p, 0.45);
  a.equal(o.oddsRanges([above(1, null), above(2, 0.5)], p), null);
});
test("Ranges must meet and add up to about one", () => {
  const good = [range(200, 299.99, 0.5), range(null, 199.99, 0.3), range(300, null, 0.3)], bins = o.oddsRanges(good, p);
  near(bins.reduce((s, b) => s + b.p, 0), 1);
  a.deepEqual(bins.map(b => b.high), [200, 300, null]);
  near(o.oddsBelow(bins, 250), (0.3 + 0.25) / 1.1);
  a.equal(o.oddsLevel(bins, 0.01), null);  // Somewhere in the open end
  a.equal(o.oddsRanges([good[1], good[2]], p), null);
  a.equal(o.oddsRanges([good[0], good[1], range(350, null, 0.3)], p), null);
  a.equal(o.oddsRanges([{ ...good[0], p: null }, good[1], good[2]], p), null);
  a.equal(o.oddsRanges([{ ...good[0], p: 0.1 }, good[1], good[2]], p), null);
});
test("A lean needs two more signs on one side, and three that can be read", () => {
  const d = o.oddsExample(), f = o.oddsLean(d);
  a.deepEqual([f.read, f.down, f.up, f.lean], [4, 3, 0, -1]);
  const few = structuredClone(d);
  few.signals.growth.rows = few.signals.jobs.rows = [];
  a.equal(o.oddsLean(few).lean, null);
  const flat = structuredClone(d);
  for (const s of Object.values(flat.signals)) for (const r of s.rows) r.past[0] = [r.past[0][0], r.bid === null ? null : r.bid / 1e4, r.ask === null ? null : r.ask / 1e4];
  a.equal(o.oddsLean(flat).lean, 0);
  const old = structuredClone(d);
  old.signals.recession.rows[0].past[0][0] -= 8 * 86400;
  a.equal(o.oddsLean(old).signs[0].change, null);
});
test("The bond formula gives the New York Fed's published example", () => {
  near(o.oddsBonds(0.95509), 12.7587, 0.01);
  near(o.oddsBonds(-0.5333 / 0.6330), 50, 1e-5);
  a.ok(o.oddsBonds(-2) > 75);
});
// Invented days where the stock follows the odds by `lag` days.
function invented(lag, n = 150) {
  let seed = 3;
  const random = () => { seed = (seed * 48271) % 2147483647; return seed / 2147483647 - 0.5; };
  const move = Array.from({ length: n + 20 }, random), odds = [], days = [];
  let chance = 0.4, price = 100;
  for (let i = 0; i < n; i++) {
    chance += 0.02 * move[i + 10];
    price *= 1 - 0.02 * move[i + 10 - lag] + 0.004 * random();
    odds.push([i * 86400 + 72000, chance - 0.01, chance + 0.01], [i * 86400 + 80000, 0.01, 0.02]);  // The second is after the close.
    days.push([String(i), price, i * 86400 + 75600]);
  }
  return { odds, days };
}
test("It finds who moved first, and only uses what was known at the close", () => {
  for (const lag of [-2, 0, 1, 3]) {
    const f = o.oddsFirst(invented(lag)), best = f.bars.reduce((x, y) => Math.abs(y.r) > Math.abs(x.r) ? y : x);
    a.equal(best.lag, lag);
    a.ok(best.real && best.r < -0.8 && f.enough);
  }
});
test("Too few days or a missing price never make a link", () => {
  a.equal(o.oddsFirst(invented(0, 40)).enough, false);
  const d = invented(0), n = o.oddsFirst(d).n;
  d.days[50][1] = null;
  a.equal(o.oddsFirst(d).n, n - 2);
  a.equal(o.oddsRank([[1, 1], [1, 2], [1, 3]]), null);
  a.equal(o.oddsFirst({ odds: [], days: d.days }).enough, false);
});
test("The invented example claims no head start", () => {
  const f = o.oddsFirst(o.oddsExample().first);
  a.ok(f.enough && f.bars[5].real && !f.bars.some(b => b.lag && b.real));
});
