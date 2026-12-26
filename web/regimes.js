"use strict";
// FX reference-rate experiments. No synthetic opens, executable orders or carry estimates.
(function () {
  const rules = ["Hold EUR", "Trend 200", "Momentum 63", "Reversal 20", "Cash"];
  const states = ["Stress", "Rising", "Falling", "Range"];
  const periods = { "Full sample": "1999", Early: "1999", Middle: "2008", Recent: "2020" };
  const limits = { Early: "2008", Middle: "2020" };
  const sum = (x) => x.reduce((a, b) => a + b, 0);
  const mean = (x) => sum(x) / x.length;
  function signals(x, t) {
    const r63 = x[t] / x[t - 63] - 1;
    const returns = x.slice(t - 19, t + 1).map((p, j) => Math.log(p / x[t - 20 + j]));
    const avg = mean(returns);
    const vol = Math.sqrt((sum(returns.map((v) => (v - avg) ** 2)) * 252) / 19);
    return {
      state: vol >= 0.12 ? "Stress" : r63 > 0.03 ? "Rising" : r63 < -0.03 ? "Falling" : "Range",
      flags: [true, x[t] > mean(x.slice(t - 199, t + 1)), r63 > 0, x[t] < x[t - 20], false],
    };
  }
  function observations(panel, code, period = "Full sample") {
    const col = panel.codes.indexOf(code) + 1;
    if (!col || !Object.hasOwn(periods, period)) throw Error("Unknown sample");
    const x = panel.rows.map((r) => Number(r[col]));
    if (x.some((p) => !(p > 0 && Number.isFinite(p)))) throw Error("Invalid FX rate");
    const data = [];
    for (let i = 201; i < x.length; i++) {
      const date = panel.rows[i][0];
      if (date < periods[period] || date >= (limits[period] || "9999")) continue;
      // Decision at i-2, rebalance proxy at i-1, first realized change ends at i.
      data.push({
        ...signals(x, i - 2),
        date,
        decision: panel.rows[i - 2][0],
        entry: panel.rows[i - 1][0],
        move: x[i] / x[i - 1] - 1,
      });
    }
    if (data.length < 2) throw Error("Insufficient history");
    return data;
  }
  function interval(delta) {
    // Bartlett HAC for mean paired daily log-return differences, 21 lags.
    const m = mean(delta),
      z = delta.map((v) => v - m),
      n = z.length;
    let variance = sum(z.map((v) => v * v));
    for (let k = 1; k <= 21; k++) {
      let cross = 0;
      for (let i = k; i < n; i++) cross += z[i] * z[i - k];
      variance += 2 * (1 - k / 22) * cross;
    }
    const half = (1.96 * Math.sqrt(Math.max(0, variance))) / n;
    return [(m - half) * 252, (m + half) * 252];
  }
  function simulate(data, index, bps) {
    if (![0, 5, 20].includes(bps) || !rules[index]) throw Error("Unknown rule or costs");
    let prior = false,
      wealth = 1,
      peak = 1,
      dd = 0,
      sides = 0,
      exposed = 0;
    const log = [],
      curve = [1];
    const groups = Object.fromEntries(states.map((s) => [s, { n: 0, growth: 1 }]));
    for (const [j, r] of data.entries()) {
      const active = r.flags[index];
      const fills = Number(active !== prior) + Number(j === data.length - 1 && active);
      const growth = (active ? 1 + r.move : 1) * (1 - bps / 10000) ** fills;
      prior = active;
      sides += fills;
      exposed += Number(active);
      wealth *= growth;
      peak = Math.max(peak, wealth);
      dd = Math.min(dd, wealth / peak - 1);
      log.push(Math.log(growth));
      curve.push(wealth);
      groups[r.state].n++;
      groups[r.state].growth *= growth;
    }
    const years = (Date.parse(data.at(-1).date) - Date.parse(data[0].entry)) / 31556952000;
    return {
      rule: rules[index],
      total: wealth - 1,
      cagr: wealth ** (1 / years) - 1,
      dd,
      sides,
      exposure: exposed / data.length,
      groups,
      curve,
      log,
    };
  }
  function compare(data, bps = 5) {
    const all = rules.map((_, i) => simulate(data, i, bps));
    for (const row of all) {
      row.hac = interval(row.log.map((v, i) => v - all[0].log[i]));
      row.excess = row.cagr - all[0].cagr;
      for (const g of Object.values(row.groups))
        g.perSession = g.n ? Math.expm1(Math.log(g.growth) / g.n) : null;
    }
    return all;
  }
  const api = { observations, simulate, compare, rules, states, periods };
  if (typeof module !== "undefined") {
    module.exports = api;
    if (require.main === module) {
      require("./ecb.js");
      const panel = globalThis.EcbHistory;
      const results = [];
      for (const code of panel.codes)
        for (const period of Object.keys(periods)) {
          const data = observations(panel, code, period);
          for (const bps of [0, 5, 20])
            for (const { log, curve, ...r } of compare(data, bps)) {
              results.push({
                code,
                period,
                bps,
                start: data[0].entry,
                end: data.at(-1).date,
                n: data.length,
                ...r,
              });
            }
        }
      console.log(
        JSON.stringify(
          {
            source: "ECB statistics",
            url: panel.url,
            sha256: panel.sha256,
            captured: panel.captured,
            results,
          },
          null,
          2,
        ),
      );
    }
  } else globalThis.Regimes = api;
})();
