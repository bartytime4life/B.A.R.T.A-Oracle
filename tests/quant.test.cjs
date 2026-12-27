"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const Quant = require("../web/quant.js");
const { run, validate, demo, evaluate, robustness } = Quant;
const bars = Object.freeze(demo().map((row) => Object.freeze(row)));
function close(a, b, tolerance = 1e-10) {
  assert.ok(Math.abs(a - b) <= tolerance, a + " ≠ " + b);
}
function fixture(prices, volumes = []) {
  return prices.map((p, i) => {
    const [open, close] = Array.isArray(p) ? p : [p, p];
    return {
      date: bars[i].date,
      open,
      close,
      low: Math.min(open, close),
      high: Math.max(open, close),
      volume: volumes[i] ?? 1000000,
    };
  });
}
const hold = Object.freeze({ strategy: "hold", exposure: 1, initial: 100, bps: 0 });

test("browser classic-script and CommonJS runs match", () => {
  const context = vm.createContext({});
  vm.runInContext(fs.readFileSync(require.resolve("../web/quant.js"), "utf8"), context);
  const browser = context.Quant;
  assert.ok(Object.isFrozen(browser));
  assert.equal(JSON.stringify(browser.run(browser.demo())), JSON.stringify(run(bars)));
});
test("synthetic input is reproducible, seeded and valid", () => {
  assert.equal(bars.length, 900);
  assert.equal(validate(bars), true);
  assert.deepEqual(demo(), bars);
  assert.notDeepEqual(demo(0), bars);
  assert.throws(() => demo(-1));
});
test("invalid bars fail closed without sorting, rounding or coercion", () => {
  for (const x of [null, [], {}, [null], new Array(3), [bars[0], bars[0]], [bars[1], bars[0]]]) {
    assert.throws(() => validate(x));
  }
  for (const change of [
    { date: "0000-01-01" },
    { date: "2024-02-30" },
    { split: 2 },
    { dividend: 1 },
    { date: "2023-02-29" },
    { date: "2024-1-01" },
    { open: "10" },
    { open: 0 },
    { close: NaN },
    { high: Infinity },
    { high: 10000001 },
    { low: 0 },
    { volume: -1 },
    { volume: 1.1 },
    { volume: 2 ** 53 },
    { open: 10.001 },
    { high: 9 },
    { low: 11 },
  ]) {
    assert.throws(() => validate([{ ...fixture([10])[0], ...change }]));
  }
  assert.equal(validate([{ ...fixture([10])[0], date: "2024-02-29" }]), true);
});
test("invalid options are rejected before simulation", () => {
  for (const invalid of [
    null,
    [],
    1,
    { strategy: "short" },
    { strategy: "toString" },
    { fast: 1 },
    { fast: 3, slow: 3 },
    { slow: 2001 },
    { fast: 2.2 },
    { exposure: NaN },
    { exposure: 1.01 },
    { exposure: -1 },
    { bps: 0.001 },
    { bps: Infinity },
    { bps: -1 },
    { bps: 1001 },
    { initial: 0.001 },
    { initial: 1.011 },
    { initial: 1e10 },
    { bs: 5 },
  ]) {
    assert.throws(() => run(bars, invalid));
  }
});
test("holds the original cash on bar zero and fills at the next open", () => {
  const sim = run(fixture([10, [11, 12], 13]), hold);
  assert.deepEqual(
    sim.curve.map((b) => b.equity),
    [100, 109, 118],
  );
  assert.deepEqual(sim.trades, [
    {
      date: bars[1].date,
      signalDate: bars[0].date,
      side: "BUY",
      requested: 10,
      qty: 9,
      price: 11,
      cost: 0,
      cash: 1,
      shares: 9,
    },
  ]);
  close(sim.metrics.total, 0.18);
  close(sim.metrics.beta, 1);
  close(sim.metrics.alpha, 0);
  assert.equal(sim.metrics.winRate, null);
  assert.equal(sim.metrics.closedTrades, 0);
  assert.equal(sim.metrics.excess, 0);
});
test("gap down cannot resize an already committed quantity upwards", () => {
  const sim = run(fixture([10, 5, 5]), hold);
  assert.equal(sim.trades[0].qty, 10);
  assert.equal(sim.curve[2].cash, 50);
});
test("entry budget and half-up cost rounding are exact at half a cent", () => {
  const o = { ...hold, bps: 50, initial: 1.01 };
  const full = run(fixture([1, 1]), o);
  assert.equal(full.trades[0].cost, 0.01);
  assert.equal(full.curve[1].cash, 0);
  assert.equal(run(fixture([1, 1]), { ...o, initial: 1 }).trades.length, 0);
  assert.equal(run(fixture([1, 1]), { ...o, exposure: 0 }).trades.length, 0);
});
test("a gap cannot consume the entry reserve", () => {
  const sim = run(fixture([10, 13, 14]), { ...hold, exposure: 0.5 });
  assert.equal(sim.trades[0].qty, 3);
  assert.equal(sim.curve[1].cash, 61);
});
test("prior volume caps partial fills and a day without prints cannot fill", () => {
  const s = run(fixture([10, 10, 10, 10, 10, 10], [150, 250, 0, 350, 750, 1000]), hold);
  assert.deepEqual(
    s.curve.map((p) => p.shares),
    [0, 1, 1, 1, 4, 10],
  );
  for (const volume of [1, 10000, 9000000]) {
    const trade = run(fixture([10, 10], [200, volume]), hold).trades[0];
    assert.equal(trade.requested, 2);
    assert.equal(trade.qty, Math.min(volume, 2));
  }
});
test("partial sale, flat signal and net closed trade results reconcile round trip", () => {
  const data = fixture([10, 11, 12, [10, 8], 7, 6], [5000, 5000, 5000, 250, 5000, 5000]);
  const s = run(data, { ...hold, strategy: "momentum", fast: 2, slow: 3, bps: 10 });
  assert.deepEqual(
    s.trades.map((x) => [x.side, x.qty, x.price, x.cost]),
    [
      ["BUY", 8, 10, 0.08],
      ["SELL", 2, 7, 0.01],
      ["SELL", 6, 6, 0.04],
    ],
  );
  assert.equal(s.curve.at(-1).cash, 69.87);
  assert.equal(s.metrics.costs, 0.13);
  assert.equal(s.metrics.closedTrades, 1);
  assert.equal(s.metrics.winRate, 0);
  assert.equal(s.metrics.profitFactor, 0);
  close(s.metrics.expectedValue, -30.13);
});
test("drawdown, recovery, empirical tails and annualized ratios match hand calculations", () => {
  const s = run(fixture([10, 10, 8, 9, 10, 12]), hold).metrics;
  close(s.maxDD, -0.2);
  close(s.var95, 0.2);
  close(s.es95, 0.2);
  assert.equal(s.recoveryDate, bars[4].date);
  assert.equal(s.recoverySessions, 2);
  assert.equal(s.underwaterSessions, 3);
  const r = [0, -0.2, 0.125, 1 / 9, 0.2];
  const avg = r.reduce((x, y) => x + y) / r.length;
  const expectedVol = Math.sqrt((r.reduce((v, x) => v + (x - avg) ** 2, 0) / 4) * 252);
  close(s.vol, expectedVol);
  close(s.sharpe, (avg * 252) / expectedVol);
  close(s.downside, Math.sqrt((0.04 / 5) * 252));
  close(s.sortino, (avg * 252) / s.downside);
  const open = run(fixture([10, 10, 8, 9]), hold).metrics;
  assert.equal(open.recoverySessions, null);
  assert.equal(open.recoveryDate, null);
  assert.equal(open.underwaterSessions, 2);
});
test("flat and one-bar histories have undefined ratios, no made-up skill", () => {
  for (const data of [fixture([1]), fixture([1, 1, 1]), bars]) {
    const { metrics: m, trades } = run(data, { strategy: "cash" });
    assert.equal(m.total, 0);
    assert.equal(m.maxDD, 0);
    assert.equal(m.sharpe, null);
    assert.equal(m.profitFactor, null);
    assert.equal(m.brier, null);
    assert.equal(trades.length, 0);
    assert.ok(Object.values(m).every((v) => typeof v !== "number" || Number.isFinite(v)));
  }
});
test("unsafe position valuation fails closed instead of losing cents", () => {
  const x = fixture([0.01, 0.01, 1e7], [9e15, 9e15, 9e15]);
  assert.throws(() => run(x, { ...hold, initial: 1e9 }), /precision/);
});
test("all six strategies are prefix invariant, including learned predictions", () => {
  for (const strategy of Quant.strategies) {
    const full = run(bars, { strategy });
    for (const n of [1, 90, 112, 201, 675]) {
      const early = run(bars.slice(0, n), { strategy });
      const through = bars[n - 1].date;
      assert.deepEqual(early.curve, full.curve.slice(0, n));
      assert.deepEqual(
        early.trades,
        full.trades.filter((e) => e.date <= through),
      );
      assert.deepEqual(
        early.forecasts,
        full.forecasts.filter((e) => e.end <= through),
      );
    }
  }
});
test("long-only accounting identity holds after every fill across seed and cost stress", () => {
  for (const seed of [0, 43, 379]) {
    const sample = demo(seed).map((b, i) => ({ ...b, volume: i % 20 ? 1100 : 0 }));
    for (const strategy of Quant.strategies) {
      const initial = 9999.99;
      const s = run(sample, { strategy, bps: seed / 100, initial });
      let shares = 0,
        cash = Math.round(initial * 100),
        costs = 0;
      const events = new Map(s.trades.map((t) => [t.date, t]));
      for (const [i, day] of s.curve.entries()) {
        const t = events.get(day.date);
        if (t) {
          assert.ok(t.signalDate < t.date);
          assert.ok(t.qty <= sample[i].volume && t.qty <= t.requested);
          assert.ok(t.requested <= Math.floor(sample[i - 1].volume / 100));
          assert.equal(t.price, sample[i].open);
          const delta = t.qty * (t.side === "BUY" ? 1 : -1);
          shares += delta;
          cash -= delta * Math.round(t.price * 100) + Math.round(t.cost * 100);
          costs += Math.round(t.cost * 100);
        }
        assert.ok(cash >= 0 && shares >= 0);
        assert.equal(day.cash, cash / 100);
        assert.equal(day.shares, shares);
        assert.equal(day.equity, (cash + shares * Math.round(sample[i].close * 100)) / 100);
      }
      assert.equal(s.metrics.costs, costs / 100);
    }
  }
});
test("online classifier matures labels in order and is scored against observed opens", () => {
  const s = run(bars, { strategy: "logistic" });
  assert.equal(s.forecasts.length, 788);
  assert.equal(s.forecasts[0].asOf, bars[110].date);
  for (const [k, f] of s.forecasts.entries()) {
    assert.ok(f.asOf < f.start && f.start < f.end);
    assert.ok(f.pUp > 0 && f.pUp < 1);
    assert.equal(f.up, Number(bars[k + 112].open > bars[k + 111].open));
  }
  const modified = bars.slice();
  modified[111] = { ...modified[111], open: 0.01, low: 0.01 };
  modified[112] = { ...modified[112], open: 9000, high: 9000 };
  const first = run(modified, { strategy: "logistic" }).forecasts[0];
  assert.equal(first.pUp, s.forecasts[0].pUp);
  close(s.metrics.brier, s.forecasts.reduce((v, f) => v + (f.pUp - f.up) ** 2, 0) / s.forecasts.length);
});
test("walk-forward folds are contiguous and first execution follows historical warm-up", () => {
  assert.throws(() => evaluate(bars.slice(0, 159)));
  assert.throws(() => evaluate(bars, { slow: 670 }));
  const ev = evaluate(bars, { strategy: "hold" });
  assert.equal(ev.cut, 720);
  assert.equal(ev.holdout.n, 180);
  assert.deepEqual(ev.holdout.ci, [0, 0]);
  for (const [i, fold] of [...ev.folds, ev.holdout].entries()) {
    assert.ok(fold.historyThrough < fold.start && fold.start < fold.end);
    if (i) assert.equal(fold.historyThrough, ev.folds[i - 1].end);
    assert.equal(fold.excess, 0);
  }
});
test("mutating held-out prices does not change development scores or sensitivity", () => {
  const modified = bars.map((b, i) => (i < 720 ? b : { ...b, open: 1, low: 1, close: 1, high: 1 }));
  const cfg = { strategy: "logistic" };
  const hidden = evaluate(bars, cfg, { reveal: false });
  assert.equal(hidden.holdout, null);
  assert.deepEqual(evaluate(modified, cfg).folds, hidden.folds);
  assert.deepEqual(robustness(modified, cfg), robustness(bars, cfg));
  const ev = evaluate(bars, cfg);
  assert.deepEqual(ev, evaluate(bars, cfg));
  assert.ok(ev.holdout.ci[0] < ev.holdout.ci[1]);
  assert.notEqual(ev.holdout.total, evaluate(modified, cfg).holdout.total);
});
test("fixed-family Holm adjustments are monotone and no smaller than raw p-values", () => {
  const r = robustness(bars);
  assert.equal(r.family.length, 5);
  assert.deepEqual(
    r.costs.map((s) => s.bps),
    [0, 10, 25],
  );
  const sorted = r.family.slice().sort((a, b) => a.p - b.p);
  let previous = 0;
  for (const [i, item] of sorted.entries()) {
    assert.ok(item.p >= 0.001 && item.p <= item.pHolm && item.pHolm <= 1);
    close(item.pHolm, Math.min(1, Math.max(previous, item.p * (5 - i))));
    previous = item.pHolm;
  }
  const flat = robustness(
    bars.map((b) => ({ ...b, open: 10, close: 10, low: 10, high: 10 })),
    { bps: 0 },
  );
  assert.ok(flat.family.every((s) => s.p === 1 && s.pHolm === 1));
});

test("reliability bins retain every scored prediction and abstain on empty forecasts", () => {
  const s = run(bars, { strategy: "logistic" });
  const c = s.calibration;
  assert.equal(
    c.bins.reduce((n, b) => n + b.n, 0),
    s.metrics.nForecasts,
  );
  close(c.skillVsHalf, 1 - s.metrics.brier / 0.25);
  close((c.firstBrier + c.lastBrier) / 2, s.metrics.brier);
  assert.ok(c.ece >= 0 && c.ece <= 1);
  for (const bin of c.bins) {
    assert.ok(bin.predicted >= bin.lower && bin.predicted <= bin.lower + 0.1);
    assert.ok(bin.observed >= 0 && bin.observed <= 1);
  }
  assert.deepEqual(run(bars, { strategy: "cash" }).calibration, {
    bins: [],
    ece: null,
    skillVsHalf: null,
    firstBrier: null,
    lastBrier: null,
  });
});
test("seed-42 development and final financial checkpoints agree with the methods note", () => {
  const m = run(bars.slice(0, 720)).metrics;
  close(m.total, 0.029525);
  close(m.benchmark, 0.010941);
  close(m.costs, 54.81);
  const reserved = evaluate(bars).holdout;
  close(reserved.total, 0.231044);
  close(reserved.benchmark, 0.25228);
  const trend = robustness(bars).family.find((x) => x.strategy === "trend");
  close(trend.p, 0.014);
  close(trend.pHolm, 0.07);
});

function actions(data, events) {
  return data.map((b, i) => [b.date, Math.round(b.close * 100), ...(events[i] || [])]);
}
test("Split then dividend preserves NAV and cash timing in strategy and benchmark", () => {
  const data = fixture([100, 100, 50, 49, 49, 49]);
  const rows = actions(data, { 2: [0, null, 2, 1], 3: [100, data[5].date] });
  const cfg = { ...hold, initial: 1000 };
  const { curve } = run(data, cfg, rows);
  assert.deepEqual(
    curve.map((r) => r.shares),
    [0, 10, 20, 20, 20, 20],
  );
  assert.deepEqual(
    curve.map((r) => r.cash),
    [1000, 0, 0, 0, 0, 20],
  );
  assert.deepEqual(
    curve.map((r) => r.receivable),
    [0, 0, 0, 20, 20, 0],
  );
  assert.ok(curve.every((r) => r.equity === 1000));
  close(run(data, { ...cfg, strategy: "cash" }, rows).metrics.benchmark, 0);
  assert.deepEqual(run(data.slice(0, 4), cfg, rows.slice(0, 4)).curve, curve.slice(0, 4));
});
test("Ex-date buyer misses dividend, seller keeps claim until settlement", () => {
  const data = fixture([100, 101, 102, 102, 100, 99, 99]);
  const rows = actions(data, { 1: [100, data[2].date], 5: [100, data[6].date] });
  const cfg = { ...hold, initial: 1020 };
  assert.equal(run(data, cfg, rows).curve[2].paid, 0);
  const { curve } = run(data, { ...cfg, strategy: "momentum", fast: 2, slow: 3 }, rows);
  assert.equal(curve[4].shares, 10);
  assert.equal(curve[5].shares, 0);
  assert.equal(curve[5].receivable, 10);
  assert.equal(curve[6].paid, 10);
  assert.equal(curve[6].cash, 1000);
});
test("Reject fractional holdings, bad payment dates and inconsistent closes", () => {
  const data = fixture([100, 100, 200]);
  for (const fields of [
    [0, null, 1, 2],
    [100, "2023-02-30"],
  ])
    assert.throws(() => run(data, hold, actions(data, { 2: fields })));
  const rows = actions(data, {});
  rows[0][1]++;
  assert.throws(() => run(data, hold, rows));
});
test("Economic momentum survives a split and validation respects the reserved window", () => {
  const data = fixture([100, 101, 102, 52, 53, 54]);
  const cfg = { ...hold, initial: 1020, strategy: "momentum", fast: 2, slow: 3 };
  const r = run(data, cfg, actions(data, { 3: [0, null, 2, 1] }));
  assert.equal(r.curve[4].shares, 19);
  const rows = actions(bars, { 850: [0, null, 2, 1] });
  assert.deepEqual(evaluate(bars, cfg, { rows, reveal: false }), evaluate(bars, cfg, { reveal: false }));
  assert.deepEqual(robustness(bars, cfg, rows), robustness(bars, cfg));
  assert.notDeepEqual(evaluate(bars, cfg, { rows }), evaluate(bars, cfg));
});

const {liquidityScenario,radarFields}=require("../web/radar.js");
const defaults=Object.fromEntries(Object.entries(radarFields).map(([k,v])=>[k,v[4]]));
const liquidityFixture={cash:1000,cfo:-100,capex:200,current:200,long:800,facility:500,revenue:36500,schedule:[800]};
test("Liquidity bridge excludes unavailable sources and handles missing data",()=>{
  const base=liquidityScenario(liquidityFixture,defaults);
  assert.equal(base.months,40);
  assert.equal(base.gap,100);
  assert.equal(base.draw,0);
  assert.equal(liquidityScenario({...liquidityFixture,schedule:[null]},defaults).gap,null);
  assert.equal(liquidityScenario({...liquidityFixture,cash:null},defaults).state,"ABSTAIN");
  assert.equal(liquidityScenario({...liquidityFixture,facility:null},{...defaults,draw:10}).state,"ABSTAIN");
  assert.throws(()=>liquidityScenario(liquidityFixture,{...defaults,roll:110}));
});
test("Simultaneous funding shocks use post-decline collections and signed cash",()=>{
  const x=liquidityScenario(liquidityFixture,{...defaults,roll:50,draw:100,haircut:20,rate:500,delay:10,sales:20,defaults:1,costs:2});
  assert.equal(x.sales,2190);
  assert.equal(x.interest,25);
  assert.equal(x.draw,400);
  assert.equal(x.delay,800);
  assert.equal(x.principal,400);
  assert.equal(x.balance,1000+400-800-300-2190-25-365-730-400);
});
