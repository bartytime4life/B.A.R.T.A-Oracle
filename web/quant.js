/* Oracle quantitative laboratory v1. No I/O, wall clock, model service or broker. */
(function (root, build) {
  "use strict";
  const api = Object.freeze(build());
  if (typeof module === "object" && module.exports) module.exports = api;
  else root.Quant = api;
})(globalThis, function () {
  "use strict";
  const defaults = Object.freeze({
    strategy: "trend",
    fast: 20,
    slow: 90,
    bps: 10,
    initial: 10000,
    exposure: 0.9,
  });
  const strategies = Object.freeze(["trend", "hold", "momentum", "reversion", "cash", "logistic"]);
  const DEN = 1000000n; // One hundredth of a basis point.
  const barKeys = new Set(["date", "open", "high", "low", "close", "volume"]);
  const perYear = 252;
  const finite = (n) => (Number.isFinite(n) ? n : null);
  const ratio = (a, b) => (b === 0 ? null : finite(a / b));
  const day = (d) => Date.parse(d + "T00:00:00Z") / 86400000;
  const sum = (a) => a.reduce((x, y) => x + y, 0);
  const mean = (a) => sum(a) / a.length;
  function integer(value) {
    if (!Number.isSafeInteger(value)) throw new RangeError("Accounting exceeds safe integer precision.");
    return value;
  }
  function scaled(value, factor) {
    return Number.isFinite(value) && Math.round(value * factor) / factor === value;
  }
  function validate(bars) {
    if (!Array.isArray(bars) || bars.length < 1 || bars.length > 100000) {
      throw new RangeError("Provide 1 to 100,000 daily bars.");
    }
    let prev = "";
    for (let i = 0; i < bars.length; i++) {
      const b = bars[i];
      const bad = (why) => {
        throw new RangeError("Bar " + (i + 1) + ": " + why);
      };
      if (
        !b ||
        typeof b.date !== "string" ||
        !/^\d{4}-\d\d-\d\d$/.test(b.date) ||
        b.date.startsWith("0000-") ||
        !Number.isFinite(day(b.date)) ||
        new Date(b.date + "T00:00:00Z").toISOString().slice(0, 10) !== b.date
      ) {
        bad("invalid calendar date.");
      }
      if (Object.keys(b).some((key) => !barKeys.has(key))) {
        bad("use OHLCV only. Corporate actions require a separate adjustment ledger.");
      }
      if (b.date <= prev) bad("dates must be unique and increasing.");
      prev = b.date;
      for (const field of ["open", "high", "low", "close"]) {
        if (!(scaled(b[field], 100) && b[field] > 0 && b[field] <= 10000000)) {
          bad(field + " must be positive and cent-precise, at most $10 million.");
        }
      }
      if (b.low > Math.min(b.open, b.close) || b.high < Math.max(b.open, b.close))
        bad("inconsistent OHLC.");
      if (!Number.isSafeInteger(b.volume) || b.volume < 0) bad("volume must be a nonnegative integer.");
    }
    return true;
  }
  function config(input) {
    if (input !== undefined && (!input || typeof input !== "object" || Array.isArray(input))) {
      throw new TypeError("Strategy options must be an object.");
    }
    for (const key of Object.keys(input || {})) {
      if (!Object.hasOwn(defaults, key)) throw new RangeError("Unknown strategy option: " + key);
    }
    const cfg = { ...defaults, ...input };
    const { strategy, fast, slow, initial, bps, exposure } = cfg;
    if (!strategies.includes(strategy)) throw new RangeError("Unknown strategy.");
    if (!Number.isInteger(fast) || !Number.isInteger(slow) || fast < 2 || fast >= slow || slow > 2000) {
      throw new RangeError("Require integer windows 2 ≤ fast < slow ≤ 2,000.");
    }
    if (!scaled(initial, 100) || initial < 0.01 || initial > 1e9) {
      throw new RangeError("Starting cash must be $0.01 to $1 billion, in cents.");
    }
    if (!scaled(bps, 100) || bps < 0 || bps > 1000)
      throw new RangeError("Use 0 to 1,000 bps with up to two decimals.");
    if (!scaled(exposure, 1e6) || exposure < 0 || exposure > 1)
      throw new RangeError("Use 0 to 1 exposure with up to six decimals.");
    return cfg;
  }
  function random(seed) {
    if (!Number.isInteger(seed) || seed < 0 || seed > 0xffffffff)
      throw new RangeError("Use a uint32 seed.");
    let x = seed;
    return () => {
      x = (Math.imul(x, 1664525) + 1013904223) >>> 0;
      return x / 4294967296;
    };
  }
  function demo(seed = 42) {
    // Entirely fictitious. Weekday labels include holidays. No issuer or exchange.
    const rng = random(seed);
    const noise = () => {
      let z = -6;
      for (let i = 0; i < 12; i++) z += rng();
      return z;
    };
    const result = [];
    const regimes = [
      [0.001, 0.01],
      [-0.0016, 0.019],
      [0.0013, 0.011],
      [0.0002, 0.008],
      [-0.0007, 0.014],
      [0.0011, 0.011],
    ];
    const t = new Date("2022-01-03T00:00:00Z");
    let prev = 10000;
    while (result.length < 900) {
      if (t.getUTCDay() % 6 !== 0) {
        const [drift, vol] = regimes[Math.floor(result.length / 150)];
        const o = Math.max(1, Math.round(prev * (1 + noise() * vol * 0.35)));
        const c = Math.max(1, Math.round(o * (1 + drift + noise() * vol)));
        const h = Math.ceil(Math.max(o, c) * (1 + rng() * vol));
        const l = Math.max(1, Math.floor(Math.min(o, c) * (1 - rng() * vol)));
        result.push({
          date: t.toISOString().slice(0, 10),
          open: o / 100,
          high: h / 100,
          low: l / 100,
          close: c / 100,
          volume: Math.floor(100000 + 900000 * rng()),
        });
        prev = c;
      }
      t.setUTCDate(t.getUTCDate() + 1);
    }
    return result;
  }

  // The separate action rows must match the unadjusted daily tape exactly.
  function attach(bars, rows) {
    if (rows == null) return bars;
    if (!Array.isArray(rows) || rows.length !== bars.length) throw Error("Action history length mismatch.");
    const days = new Set(bars.map((b) => b.date));
    return bars.map((b, i) => {
      const r = rows[i];
      if (!Array.isArray(r) || ![2, 4, 6].includes(r.length)) throw Error("Invalid action row.");
      const [date, close, div = 0, pay = null, n = 1, d = 1] = r;
      if (
        date !== b.date ||
        close !== Math.round(b.close * 100) ||
        typeof div !== "number" ||
        ![n, d, div * 2].every(Number.isSafeInteger) ||
        n <= 0 ||
        d <= 0 ||
        div < 0 ||
        (div
          ? n !== d ||
            typeof pay !== "string" ||
            pay < date ||
            (!days.has(pay) && pay <= bars.at(-1).date) ||
            !/^\d{4}-\d\d-\d\d$/.test(pay) ||
            !Number.isFinite(Date.parse(pay)) ||
            !new Date(pay).toISOString().startsWith(pay)
          : pay !== null)
      )
        throw Error("Mismatched price or invalid corporate action.");
      return { ...b, div, pay, n, d };
    });
  }
  function signals(bars, cfg) {
    // Forward chain. An action changes only the current and future signal levels.
    const levels = [],
      openUp = [];
    for (const [i, b] of bars.entries()) {
      const prior = i ? bars[i - 1] : null;
      const adjusted = prior && (b.div || b.n !== b.d || levels[i - 1] !== Math.round(prior.close * 100));
      const factor = (b.n ?? 1) / (b.d ?? 1);
      const level = (x) =>
        adjusted
          ? (levels[i - 1] * (Math.round(x * 100) * factor + b.div)) / Math.round(prior.close * 100)
          : Math.round(x * 100);
      levels.push(level(b.close));
      openUp.push(
        i > 0 &&
          2n * BigInt(Math.round(b.open * 100)) * BigInt(b.n ?? 1) +
            BigInt(2 * (b.div ?? 0)) * BigInt(b.d ?? 1) >
            2n * BigInt(Math.round(prior.open * 100)) * BigInt(b.d ?? 1),
      );
      if (!Number.isFinite(levels[i]) || levels[i] <= 0) throw Error("Unrepresentable adjusted price.");
    }
    // Position intent at close t. It first affects the open at t + 1.
    const { strategy, fast, slow } = cfg;
    const desired = [],
      probability = [];
    const weights = [0, 0, 0, 0],
      history = [];
    let fastSum = 0,
      slowSum = 0,
      active = false,
      seen = 0;
    const clip = (v) => Math.min(3, Math.max(-3, v));
    const cents = (i) => levels[i];
    for (let i = 0; i < bars.length; i++) {
      const price = cents(i);
      fastSum += price - (i < fast ? 0 : cents(i - fast));
      slowSum += price - (i < slow ? 0 : cents(i - slow));
      if (strategy === "hold") active = true;
      if (i >= slow - 1) {
        const fastMA = fastSum / fast,
          slowMA = slowSum / slow;
        const slowMove = price / cents(i - slow + 1) - 1;
        switch (strategy) {
          case "trend":
            active = fastMA > slowMA;
            break;
          case "momentum":
            active = slowMove > 0;
            break;
          case "reversion":
            if (fastMA < slowMA * 0.98) active = true;
            if (fastMA >= slowMA) active = false;
            break;
          case "logistic": {
            // Forecast next-open to following-open direction. A prediction
            // made two closes ago has just become scoreable at today's open.
            const old = history[i - 2];
            if (old) {
              const error = Number(openUp[i]) - old.p;
              const rate = 0.06 / Math.sqrt(1 + seen / 100);
              for (let k = 0; k < weights.length; k++) {
                weights[k] += rate * (error * old.x[k] - 0.002 * weights[k]);
              }
              seen++;
            }
            const x = [
              1,
              clip((price / cents(i - 1) - 1) * 50),
              clip((price / cents(i - fast + 1) - 1) * 10),
              clip(slowMove * 5),
            ];
            const p = 1 / (1 + Math.exp(-sum(x.map((v, k) => v * weights[k]))));
            history[i] = { x, p };
            if (seen >= 20) {
              probability[i] = p;
              active = p > 0.52;
            }
            break;
          }
        }
      }
      desired.push(active);
    }
    return { desired, probability, openUp };
  }

  // Monetary state is kept as integer cents. Use exact products and round
  // the single all-in slippage/spread/fee charge half-up on each fill.
  function affordable(budget, price, rate) {
    if (budget <= 0) return 0;
    return Number((BigInt(budget) * DEN + DEN / 2n - 1n) / (BigInt(price) * (DEN + rate)));
  }
  function simulate(bars, cfg, intent, start, end) {
    const rate = BigInt(Math.round(cfg.bps * 100));
    const allocation = BigInt(Math.round(cfg.exposure * 1e6));
    const initial = Math.round(cfg.initial * 100);
    const curve = [],
      trades = [],
      returns = [],
      closed = [],
      forecasts = [];
    let cash = initial,
      peak = initial,
      last = initial,
      shares = 0,
      target = 0;
    let cashAtEntry = initial,
      reserve = initial,
      costs = 0,
      notional = 0;
    let opening = false,
      due = 0,
      distributions = 0;
    const pending = new Map();
    for (let i = start; i < end; i++) {
      const b = bars[i];
      const n = b.n ?? 1,
        d = b.d ?? 1;
      if (n !== d) {
        shares = integer(integer(shares * n) / d);
        if (opening) target = Math.floor(integer(target * n) / d);
      }
      const entitled = integer(Number((BigInt(shares) * BigInt(2 * (b.div || 0)) + 1n) / 2n));
      if (entitled) {
        pending.set(b.pay, integer((pending.get(b.pay) || 0) + entitled));
        due = integer(due + entitled);
        distributions = integer(distributions + entitled);
      }
      const paid = pending.get(b.date) || 0;
      cash = integer(cash + paid);
      due -= paid;
      if (i > 0) {
        const prior = bars[i - 1];
        const want = intent.desired[i - 1];
        const px = Math.round(b.open * 100);
        // Size entirely from the previous session. A separate ex-post fill
        // bound below rules out quantities exceeding all observed prints.
        const cap = integer(Number((BigInt(prior.volume) * BigInt(n)) / (100n * BigInt(d))));
        if (want && shares === 0 && !opening) {
          const budget = Number((BigInt(cash) * allocation) / DEN);
          cashAtEntry = integer(cash + due);
          reserve = cash - budget;
          target = Math.floor(integer(affordable(budget, Math.round(prior.close * 100), rate) * n) / d);
          opening = target > 0;
        }
        // A re-entry signal cancels the unfilled remainder of an exit. We
        // leave the residual position alone until the next full exit.
        if (!want) {
          target = 0;
          opening = false;
        }
        const requested = Math.min(cap, !want ? shares : opening ? target - shares : 0);
        const available = Math.min(requested, b.volume);
        let delta = -available;
        if (want) {
          delta = Math.min(available, affordable(cash - reserve, px, rate));
          // A gap up may shrink a fill, never borrow or breach the budget.
          if (delta < available) opening = false;
        }
        if (delta !== 0) {
          const gross = integer(Math.abs(delta) * px);
          const charge = Number((BigInt(gross) * rate + DEN / 2n) / DEN);
          cash = integer(cash - Math.sign(delta) * gross - charge);
          shares = integer(shares + delta);
          if (cash < 0 || shares < 0) throw new Error("Cash-only invariant failed.");
          if (shares === target) opening = false;
          notional = integer(notional + gross);
          costs = integer(costs + charge);
          if (shares === 0) closed.push((cash + due - cashAtEntry) / 100);
          trades.push({
            date: b.date,
            signalDate: prior.date,
            side: delta > 0 ? "BUY" : "SELL",
            requested,
            qty: Math.abs(delta),
            price: px / 100,
            cost: charge / 100,
            cash: cash / 100,
            shares,
          });
        }
        if (i >= start + 1 && intent.probability[i - 2] != null) {
          forecasts.push({
            asOf: bars[i - 2].date,
            start: prior.date,
            end: b.date,
            pUp: intent.probability[i - 2],
            up: Number(intent.openUp[i]),
          });
        }
      }
      const equity = integer(cash + due + integer(shares * Math.round(b.close * 100)));
      peak = Math.max(peak, equity);
      curve.push({
        date: b.date,
        equity: equity / 100,
        ...(b.n
          ? {
              receivable: due / 100,
              paid: paid / 100,
              earned: entitled / 100,
              dividends: distributions / 100,
              split: [n, d],
            }
          : {}),
        cash: cash / 100,
        shares,
        drawdown: equity / peak - 1,
      });
      if (i > 0) returns.push(equity / last - 1);
      last = equity;
    }
    return { curve, trades, forecasts, returns, closed, costs: costs / 100, notional: notional / 100 };
  }

  function metrics(sim, cfg, bench) {
    const { curve, returns: r, closed, forecasts } = sim;
    const last = curve[curve.length - 1];
    const total = last.equity / cfg.initial - 1;
    const elapsed = day(last.date) - day(curve[0].date);
    const cagr = elapsed > 0 ? finite(Math.pow(1 + total, 365.2425 / elapsed) - 1) : null;
    const avg = mean(r);
    const ss = sum(r.map((v) => (v - avg) ** 2));
    const vol = r.length > 1 ? Math.sqrt((perYear * ss) / (r.length - 1)) : null;
    const downside = r.length ? Math.sqrt(perYear * mean(r.map((v) => Math.min(v, 0) ** 2))) : null;
    let worst = 0,
      peak = 0,
      trough = 0,
      recovery = null;
    for (let i = 0; i < curve.length; i++) {
      if (curve[i].drawdown < worst) {
        worst = curve[i].drawdown;
        trough = i;
      }
    }
    if (worst < 0) {
      for (let i = trough - 1; i >= 0; i--)
        if (curve[i].drawdown === 0) {
          peak = i;
          break;
        }
      for (let i = trough + 1; i < curve.length; i++)
        if (curve[i].drawdown === 0) {
          recovery = i;
          break;
        }
    }
    const gains = closed.filter((x) => x > 0),
      losses = closed.filter((x) => x < 0);
    const ordered = [...r].sort((a, b) => a - b);
    const tail = ordered.slice(0, Math.ceil(ordered.length * 0.05));
    const b = bench.returns,
      bm = mean(b);
    const beta = ratio(sum(b.map((x, i) => (x - bm) * (r[i] - avg))), sum(b.map((x) => (x - bm) ** 2)));
    const benchmark = bench.curve[bench.curve.length - 1].equity / cfg.initial - 1;
    return {
      total,
      cagr,
      vol,
      downside,
      maxDD: worst,
      costs: sim.costs,
      sharpe: vol ? ratio(avg * perYear, vol) : null,
      sortino: downside ? ratio(avg * perYear, downside) : null,
      calmar: cagr === null ? null : ratio(cagr, -worst),
      peakDate: worst < 0 ? curve[peak].date : null,
      troughDate: worst < 0 ? curve[trough].date : null,
      recoveryDate: recovery === null ? null : curve[recovery].date,
      recoverySessions: worst === 0 ? 0 : recovery === null ? null : recovery - trough,
      underwaterSessions: worst === 0 ? 0 : (recovery === null ? curve.length - 1 : recovery) - peak,
      turnover: sim.notional / mean(curve.map((p) => p.equity)),
      closedTrades: closed.length,
      winRate: ratio(gains.length, closed.length),
      profitFactor: ratio(sum(gains), -sum(losses)),
      expectedValue: finite(mean(closed)),
      var95: tail.length ? -tail[tail.length - 1] : null,
      es95: tail.length ? -mean(tail) : null,
      beta,
      alpha: beta === null ? null : (avg - beta * bm) * perYear,
      benchmark,
      excess: total - benchmark,
      accuracy: finite(mean(forecasts.map((f) => Number(f.pUp >= 0.5 === !!f.up)))),
      brier: finite(mean(forecasts.map((f) => (f.pUp - f.up) ** 2))),
      nForecasts: forecasts.length,
    };
  }

  function run(bars, options, rows = null) {
    validate(bars);
    bars = attach(bars, rows);
    const cfg = config(options);
    const sim = simulate(bars, cfg, signals(bars, cfg), 0, bars.length);
    const hold = { ...cfg, strategy: "hold" };
    const bench = cfg.strategy === "hold" ? sim : simulate(bars, hold, signals(bars, hold), 0, bars.length);
    return {
      curve: sim.curve,
      trades: sim.trades,
      forecasts: sim.forecasts,
      metrics: metrics(sim, cfg, bench),
      calibration: calibration(sim.forecasts),
      options: cfg,
    };
  }

  // Calibration uses only matured predictions. The fixed 50% reference is
  // chance on a balanced binary task and makes no base-rate correction.
  function calibration(forecasts) {
    const cells = Array.from({ length: 10 }, (_, index) => ({ lower: index / 10, n: 0, prob: 0, hits: 0 }));
    for (const f of forecasts) {
      const c = cells[Math.min(9, Math.floor(f.pUp * 10))];
      c.n++;
      c.prob += f.pUp;
      c.hits += f.up;
    }
    const bins = cells
      .filter((c) => c.n)
      .map((c) => ({
        lower: c.lower,
        n: c.n,
        predicted: c.prob / c.n,
        observed: c.hits / c.n,
      }));
    const ece = ratio(sum(bins.map((b) => Math.abs(b.predicted - b.observed) * b.n)), forecasts.length);
    const brier = (rows) => finite(mean(rows.map((f) => (f.pUp - f.up) ** 2)));
    const half = Math.floor(forecasts.length / 2);
    const score = brier(forecasts);
    return {
      bins,
      ece,
      skillVsHalf: score === null ? null : 1 - score / 0.25,
      firstBrier: brier(forecasts.slice(0, half)),
      lastBrier: brier(forecasts.slice(half)),
    };
  }

  // Shared block indices retain contemporaneous benchmark dependence.
  function interval(a, b) {
    const n = a.length,
      block = Math.round(Math.sqrt(n)),
      count = 1000;
    const rand = random(202611),
      draws = [];
    for (let j = 0; j < count; j++) {
      let left = 1,
        right = 1;
      for (let i = 0; i < n; i += block) {
        const start = Math.floor(rand() * (n - block + 1));
        for (let k = start; k < start + Math.min(n - i, block); k++) {
          left *= 1 + a[k];
          right *= 1 + b[k];
        }
      }
      draws.push(left - right);
    }
    if (!draws.every(Number.isFinite)) throw new RangeError("Resampled wealth outside numerical range.");
    draws.sort((x, y) => x - y);
    return { ci: [draws[24], draws[974]], block, replicates: count };
  }
  function evaluate(bars, options, { reveal = true, rows = null } = {}) {
    validate(bars);
    bars = attach(bars, rows);
    const cfg = config(options);
    const cut = Math.floor(bars.length * 0.8);
    if (bars.length < 160 || cut < cfg.slow + 60) {
      throw new RangeError("Need ≥160 bars with at least slow + 60 bars before the final 20%.");
    }
    const sample = reveal ? bars : bars.slice(0, cut);
    const intent = signals(sample, cfg);
    const hold = { ...cfg, strategy: "hold" },
      passive = signals(sample, hold);
    const first = Math.max(cfg.slow, Math.floor(bars.length * 0.35));
    function fold(start, end, bootstrap) {
      const s = simulate(sample, cfg, intent, start, end);
      const b = simulate(sample, hold, passive, start, end);
      const m = metrics(s, cfg, b);
      return {
        historyThrough: sample[start - 1].date,
        start: sample[start].date,
        end: sample[end - 1].date,
        n: end - start,
        total: m.total,
        benchmark: m.benchmark,
        excess: m.excess,
        maxDD: m.maxDD,
        costs: m.costs,
        brier: m.brier,
        accuracy: m.accuracy,
        nForecasts: m.nForecasts,
        ...(bootstrap ? interval(s.returns, b.returns) : {}),
      };
    }
    const at = (k) => first + Math.floor(((cut - first) * k) / 3);
    return {
      folds: [0, 1, 2].map((k) => fold(at(k), at(k + 1), false)),
      holdout: reveal ? fold(cut, bars.length, true) : null,
      cut,
      options: cfg,
    };
  }

  function nullTest(returns, benchmark) {
    // One-sided superiority, using a centered circular block bootstrap.
    // All candidates use the same resampled dates.
    const active = returns.map((v, i) => Math.log1p(v) - Math.log1p(benchmark[i]));
    const observed = mean(active),
      n = active.length;
    const centered = active.map((v) => v - observed);
    const block = Math.round(Math.sqrt(n)),
      rng = random(101);
    let extreme = 0;
    if (centered.every((x) => Math.abs(x) < 1e-12)) return 1;
    for (let j = 0; j < 999; j++) {
      let total = 0;
      for (let i = 0; i < n; i += block) {
        const first = Math.floor(rng() * n);
        for (let k = 0; k < Math.min(n - i, block); k++) total += centered[(first + k) % n];
      }
      if (total / n >= observed) extreme++;
    }
    return (extreme + 1) / 1000;
  }

  function robustness(bars, options, rows = null) {
    const report = evaluate(bars, options, { reveal: false, rows });
    bars = attach(bars, rows);
    const { options: cfg, cut } = report;
    const sample = bars.slice(0, cut);
    const { start, end, n } = report.folds[2];
    const score = (c) => simulate(sample, c, signals(sample, c), cut - n, cut);
    const total = (s) => s.curve[n - 1].equity / cfg.initial - 1;
    const base = score({ ...cfg, strategy: "hold" });
    const family = strategies
      .filter((key) => key !== "hold")
      .map((strategy) => {
        const trial = score({ ...cfg, strategy });
        return { strategy, excess: total(trial) - total(base), p: nullTest(trial.returns, base.returns) };
      });
    let previous = 0;
    [...family]
      .sort((a, b) => a.p - b.p)
      .forEach((item, i) => {
        previous = Math.min(1, Math.max(previous, (family.length - i) * item.p));
        item.pHolm = previous;
      });
    const levels = [...new Set([0, cfg.bps, Math.min(1000, Math.max(25, cfg.bps * 2))])].sort(
      (a, b) => a - b,
    );
    const costs = levels.map((bps) => {
      const trial = total(score({ ...cfg, bps }));
      const benchmark = total(score({ ...cfg, bps, strategy: "hold" }));
      return { bps, total: trial, benchmark, excess: trial - benchmark };
    });
    return { start, end, n, family, costs };
  }

  return { version: "1.2.0", strategies, defaults, demo, validate, run, evaluate, robustness };
});
