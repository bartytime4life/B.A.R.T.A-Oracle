const { test } = require("node:test"),
  a = require("node:assert/strict");
const { scenario, grade, latency } = require("../web/science.js");
const cfg = {
  initial: 1000,
  reserve: 100,
  monthly: 100,
  withdraw: 0,
  years: 2,
  mean: 0,
  vol: 0,
  fee: 0,
  drag: 0,
  inflation: 0,
  goal: 3400,
};
test("No returns preserves cash flows and exposes sequence risk", () => {
  const s = scenario(cfg);
  a.equal(s.mid, 3400);
  a.equal(s.lo, 3400);
  a.equal(s.hit, 1);
  a.equal(s.loss, 0);
  a.equal(s.drawdown, 0);
  a.ok(s.early > s.late);
  a.equal(s.feeImpact, 0);
});
test("Geometric return, fee, cash reserve, tax drag, inflation", () => {
  const s = scenario({ ...cfg, monthly: 0, mean: 0.1, fee: 0.01, drag: 0.02, inflation: 0.03 });
  a.ok(Math.abs(s.mid - (100 + 900 * (1.1 * 0.99 * 0.98) ** 2) / 1.03 ** 2) < 1e-7);
  a.ok(s.feeImpact > 0);
});
test("Reproducibility, dispersion, correct denominator", () => {
  const p = { ...cfg, mean: 0.07, vol: 0.22 },
    s = scenario(p);
  a.deepEqual(s, scenario(p));
  a.ok(s.lo < s.mid && s.mid < s.hi);
  a.equal(s.N, 3000);
  a.ok(s.loss > 0 && s.loss < 1);
});
test("Exhaustion accounts only for fulfilled withdrawals", () => {
  const s = scenario({ ...cfg, years: 1, monthly: 0, withdraw: 125, mean: -0.1, reserve: 0 });
  a.equal(s.loss, 1);
  a.equal(s.shortfall, 1);
  a.equal(s.mid, 0);
});
test("Bad inputs rejected", () => {
  for (const x of [
    { years: 1.5 },
    { mean: NaN },
    { reserve: 1001 },
    { inflation: Infinity },
    { monthly: -1 },
  ])
    a.throws(() => scenario({ ...cfg, ...x }));
});
test("Timing uses the next open and the same exit date", () => {
  const d = [
    { date: 1, close: 50 },
    { date: 2, open: 100, close: 150 },
    { date: 3, open: 200, close: 300 },
  ];
  const r = latency(d, 0, 1, 1, 0);
  a.equal(r.entry, 3);
  a.equal(r.hindsight, 5);
  a.equal(r.copy, 0.5);
  a.ok(latency(d, 0, 1, 1, 10).copy < 0.5);
  a.throws(() => latency(d, 0, 1, 2, 0));
});
test("Brier endpoints and validation", () => {
  a.equal(grade(0.5, false), 0.25);
  a.equal(grade(1, false), 1);
  a.equal(grade(0, false), 0);
  a.throws(() => grade(-0.01, true));
  a.throws(() => grade(0.1, 0));
});

const { rateAudit } = require("../web/science.js");
require("../web/treasury.js");
test("Rate estimates are immutable under future extensions", () => {
  const hist = Treasury.rows.slice(0, 246),
    all = rateAudit(hist);
  for (let cut = 13; cut <= 246; cut++) {
    const before = rateAudit(hist.slice(0, cut - 1)),
      point = all.predictions[cut - 13];
    a.equal(point.probability, before.probability);
    a.equal(point.asOf, hist[cut - 2].date);
    a.equal(point.observed, hist[cut - 1].values[11] > hist[cut - 2].values[11]);
    a.equal(
      point.base,
      (1 + hist.slice(1, cut - 1).filter((r, j) => r.values[11] > hist[j].values[11]).length) / cut,
    );
  }
});
test("Initial audit matches the 58-date checkpoint", () => {
  const x = rateAudit(Treasury.rows.slice(188, 246));
  a.equal(x.n, 46);
  a.ok(Math.abs(x.brier - 0.25940376573648144) < 1e-10);
  a.ok(Math.abs(x.baseline - 0.25103678611714647) < 1e-10);
  a.ok(x.brier > x.baseline);
  a.throws(() => rateAudit(Treasury.rows.slice().reverse()));
});

test("Annual audit agrees with independent frequency counts", () => {
  const x = rateAudit(Treasury.rows.slice(0, 246));
  a.equal(x.n, 234);
  a.ok(Math.abs(x.brier - 0.2569873928869162) < 1e-10);
  a.ok(Math.abs(x.baseline - 0.2532249353218769) < 1e-10);
});

const { apple, equity } = require("../web/science.js");
test("Apple entitlement, payment and split reconcile", () => {
  const path = equity(apple);
  a.equal(path[2].due, 82);
  a.equal(path[2].cash, 0);
  a.equal(path[3].cash, 82);
  a.equal(path[3].due, 0);
  a.equal(path.at(-1).shares, 4);
  a.equal(path.at(-1).value, 51698);
  a.equal(equity(apple, 2).at(-1).cash, 0);
  a.equal(equity(apple, 6).at(-1).shares, 1);
  a.equal(equity(apple, 1, 10).at(-1).value, 516980);
});
test("Reject adjusted, malformed and incomplete histories", () => {
  a.throws(() => equity({ ...apple, basis: "adjusted" }));
  for (const rows of [
    apple.rows.slice().reverse(),
    apple.rows.slice(0, 3),
    [apple.rows[0], ["2020-08-04", 100, 0, null, 1, 3]],
    [apple.rows[0], ["2020-08-04", 10.5]],
  ])
    a.throws(() => equity({ ...apple, rows }));
});
test("Split conserves value and pending cash survives a split", () => {
  const rows = [
    ["2020-01-02", 10000],
    ["2020-01-03", 9900, 100, "2020-01-07"],
    ["2020-01-06", 4950, 0, null, 2, 1],
    ["2020-01-07", 4950],
  ];
  a.deepEqual(
    equity({ ...apple, rows }).map((x) => x.value),
    [10000, 10000, 10000, 10000],
  );
});

test("NVIDIA post-split dividend uses the new share count", () => {
  const { nvidia } = require("../web/science.js");
  const path = equity(nvidia);
  a.equal(path[2].shares, 10);
  a.equal(path[3].due, 10);
  a.equal(path[4].cash, 10);
  a.equal(path[4].value, 123550);
  a.equal(equity(nvidia, 3).at(-1).cash, 0);
});

require("../web/ecb.js");
const fx = require("../web/regimes.js");
const sample = { ...globalThis.EcbHistory, rows: globalThis.EcbHistory.rows.slice(0, 7165) };
test("ECB regimes account for every interval and charge both conversions", () => {
  for (const code of sample.codes) {
    const data = fx.observations(sample, code);
    const all = fx.compare(data, 5);
    const col = sample.codes.indexOf(code) + 1;
    const expected = (+sample.rows.at(-1)[col] / sample.rows[200][col]) * (1 - 0.0005) ** 2;
    a.ok(Math.abs(all[0].total + 1 - expected) < 1e-11);
    a.equal(all[0].sides, 2);
    a.equal(all[4].total, 0);
    a.equal(data.length, 6964);
    for (const r of all) {
      const groups = Object.values(r.groups);
      a.ok(groups.every((g) => g.n > 0));
      a.equal(
        groups.reduce((s, g) => s + g.n, 0),
        data.length,
      );
      a.ok(Math.abs(groups.reduce((s, g) => s * g.growth, 1) - 1 - r.total) < 1e-10);
    }
    const windows = ["Early", "Middle", "Recent"].flatMap((p) => fx.observations(sample, code, p));
    a.deepEqual(windows, data);
  }
});
test("FX decision and regime precede proxy conversion and return", () => {
  const prefix = sample.rows.slice(0, 203);
  const altered = prefix.map((r, i) => (i < 200 ? r : [r[0], "99", ...r.slice(2)]));
  const first = (rows) => fx.observations({ ...sample, rows }, "USD")[0];
  const before = first(prefix),
    after = first(altered);
  a.deepEqual(before.flags, after.flags);
  a.equal(before.state, after.state);
  a.notEqual(before.move, after.move);
  a.ok(before.decision < before.entry && before.entry < before.date);
  a.throws(() => fx.observations(sample, "AUD"));
});
test("Trading friction and quiet cash intervals reconcile", () => {
  const events = [true, false, true].map((v, i) => ({
    flags: [v],
    move: 0.1,
    state: "Range",
    entry: "2000-01-01",
    date: "2000-01-0" + (2 + i),
  }));
  const trial = fx.simulate(events, 0, 20);
  a.equal(trial.sides, 4);
  a.ok(Math.abs(trial.total + 1 - 1.1 ** 2 * 0.998 ** 4) < 1e-12);
  a.throws(() => fx.simulate(events, 0, -5));
});

const life = require("../web/science.js");
test("Suspension, filing knowledge, unknown recovery and total loss are distinct", () => {
  const t = life.twitter;
  a.equal(life.claim(t, "2022-10-27", 3).claim, null);
  a.equal(life.claim(t, "2022-10-28", 3).claim, 16260);
  for (const r of [{ known: "2022-10-29" }, { source: null }, { recovery: null }])
    a.equal(life.claim({ ...t, ...r }, "2022-10-28", 3).state, "ABSTAIN");
  a.equal(life.claim({ ...t, recovery: 0 }, "2022-10-28", 3).claim, 0);
});
test("As-of listing intervals separate reused symbols and deny ranking", () => {
  const old = { symbol: "ABC", id: "old", start: "2010-01-01", end: "2012-01-01", recovery: null };
  const fresh = { ...old, id: "new", start: "2012-01-01", end: "2013-01-01" };
  const r = life.auditDead([old, fresh], "2012-01-01");
  a.deepEqual(r.overlap, [{ id: "new", symbol: "ABC" }]);
  a.equal(r.removed.length, 1);
  a.equal(r.ranking, "DENY");
  a.throws(() => life.auditDead([old, old], "2011-01-01"));
  a.throws(() => life.auditDead([old], "2015-01-01"));
});
test("Half cents round once after multiplication in the holding and strategy ledgers", () => {
  const rows = [
    ["2020-01-02", 1000],
    ["2020-01-03", 1000],
    ["2020-01-06", 1000, 20.5, "2020-01-07"],
    ["2020-01-07", 1000],
  ];
  const bars = rows.map(([date]) => ({ date, open: 10, low: 10, high: 10, close: 10, volume: 10000 }));
  for (const [shares, cents] of [
    [1, 21],
    [2, 41],
    [3, 62],
  ]) {
    a.equal(life.equity({ ...life.apple, rows }, 0, shares).at(-1).cash, cents);
    const r = require("../web/quant.js").run(
      bars,
      { strategy: "hold", initial: 10 * shares, exposure: 1, bps: 0 },
      rows,
    );
    a.equal(r.curve.at(-1).paid, cents / 100);
  }
});

test("Terminal cash consideration replaces the shares and does not become cash", () => {
  const tape = {
    ...life.apple,
    symbol: "TWTR",
    issue: life.twitter.id,
    exit: life.twitter,
    rows: [
      ["2022-10-26", 1000],
      ["2022-10-27", 1200],
    ],
    source: "Artificial price fixture",
  };
  const last = life.equity(tape, 0, 2).at(-1);
  a.deepEqual([last.shares, last.cash, last.due, last.value, last.close], [0, 0, 10840, 10840, null]);
  for (const bad of [
    { id: "other" },
    { known: "2022-10-30" },
    { recovery: null },
    { lastSession: "2022-10-26" },
  ])
    a.throws(() => life.equity({ ...tape, exit: { ...life.twitter, ...bad } }));
  const loss = life.equity({ ...tape, exit: { ...life.twitter, recovery: 0 } }).at(-1);
  a.equal(loss.change, -1);
});

test("Reject silent survivor imports, reused symbols and invented terminal payments", () => {
  const registry = require("../evidence/vintages.json");
  const check = data => life.reviewImport(data, registry);
  check({symbol:"TWTR",issue:life.twitter.id,exit:life.twitter,rows:[["2022-10-27",1200]]});
  check({symbol:"AAPL"});
  for (const symbol of ["JOAN","JOANQ","EXPR","EXPRQ","TCS","TCSG","TCSGQ","ENDP","ENDPQ","SRNE","SRNEQ","YELL","YELLQ","AUD","AUDAQ","GOL","GOLLQ","BIG","BIGGQ","SICP","SICPQ","REV","REVRQ","PRTY","PRTYQ","PTRA","PTRAQ","WE","WEWKQ","RAD","RADCQ","CORZ","CORZQ","CORZW","CORZZ","SAVE","SAVEQ","FRCB","SIVBQ","IRBT","IRBTQ","NKLA","NKLAQ","X","HES","SIVB","SBNY","FRC","BBBYQ","JCP","CHK","ATVI","TWTR","CERN","TIF"])
    a.throws(() => check({symbol,issue:"another"}));
  for (const patch of [{recovery:0},{known:"2022-01-01"},{source:"unverified"}])
    a.throws(() => check({symbol:"TWTR",issue:life.twitter.id,exit:{...life.twitter,...patch}}));
  a.throws(() => check({symbol:"OTHER",issue:life.twitter.id}));
});

test("Physical economy restricts predictors to preceding annual observations", () => {
  const {freightExperiment} = require("../web/physical.js");
  const {companies,trade} = require("../evidence/physical.json");
  for (const {rows} of Object.values(companies)) {
    const run = freightExperiment(rows,trade,"Canada");
    a.equal(run.verdict,"ABSTAIN");
    a.equal(run.periods.length,6);
    a.equal(run.periods[0].estimates.fleet,
      ((rows[1].revenue/rows[0].revenue-1)+(rows[1].units/rows[0].units-1))/2);
    a.equal(freightExperiment(rows.slice(0,2),trade,"Canada").errors.fleet,null);
    const changed = structuredClone(rows);
    changed.at(-1).revenue *= 2;
    a.deepEqual(freightExperiment(changed,trade,"Canada").periods.at(-1).estimates,
                run.periods.at(-1).estimates);
    a.throws(()=>freightExperiment(rows.slice().reverse(),trade,"China"));
    a.throws(()=>freightExperiment(rows,{},"Canada"));
  }
});
