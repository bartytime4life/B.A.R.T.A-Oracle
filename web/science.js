/* All rates on input to this module are decimal fractions. */
(function (root) {
  "use strict";
  function random(seed) {
    let x = seed >>> 0;
    return function () {
      x = (Math.imul(1664525, x) + 1013904223) >>> 0;
      return (x + 0.5) / 4294967296;
    };
  }
  function scenario(p) {
    const bounds = {
      initial: [0, 1e8],
      reserve: [0, p.initial],
      monthly: [0, 1e6],
      withdraw: [0, 1e6],
      years: [1, 60],
      mean: [-0.5, 0.5],
      vol: [0, 1],
      fee: [0, 0.25],
      inflation: [-0.05, 0.25],
      drag: [0, 0.25],
      goal: [0, 1e10],
    };
    for (const [k, [lo, hi]] of Object.entries(bounds)) {
      if (!Number.isFinite(p[k]) || p[k] < lo || p[k] > hi)
        throw Error("Check " + k + " and make sure the reserve does not exceed starting cash.");
    }
    if (!Number.isInteger(p.years)) throw Error("Use whole years.");
    const N = 3000,
      seed = 1217,
      rng = random(seed),
      months = p.years * 12;
    const paths = Array.from({ length: p.years + 1 }, () => []),
      net = p.monthly - p.withdraw,
      principal = p.initial - p.reserve;
    const discount = (1 + p.inflation) ** p.years,
      mu = (Math.log1p(p.mean) - p.vol ** 2 / 2) / 12;
    const sigma = p.vol / Math.sqrt(12),
      fee = (1 - p.fee) ** (1 / 12),
      tax = (1 - p.drag) ** (1 / 12);
    let hits = 0,
      losses = 0,
      short = 0,
      ddSum = 0,
      longestSum = 0,
      fees = 0,
      firstShock = 0,
      lastShock = 0;
    for (let i = 0; i < N; i++) {
      let v = principal,
        a = v,
        b = v,
        noFee = v,
        unit = 1,
        peak = 1,
        worst = 0,
        under = 0,
        maxUnder = 0,
        unfunded = 0,
        miss = false;
      paths[0].push(p.initial);
      for (let m = 1; m <= months; m++) {
        const z = Math.sqrt(-2 * Math.log(rng())) * Math.cos(2 * Math.PI * rng());
        const gross = Math.exp(mu + sigma * z),
          r = gross * fee * tax;
        const end = v * r + net;
        if (end < 0) {
          miss = true;
          unfunded += -end;
        }
        v = Math.max(0, end);
        noFee = Math.max(0, noFee * gross * tax + net);
        a = Math.max(0, a * r * (m === 1 ? 0.7 : 1) + net);
        b = Math.max(0, b * r * (m === months ? 0.7 : 1) + net);
        unit *= r;
        peak = Math.max(peak, unit);
        worst = Math.min(worst, unit / peak - 1);
        under = unit < peak ? under + 1 : 0;
        maxUnder = Math.max(maxUnder, under);
        if (m % 12 === 0) paths[m / 12].push((v + p.reserve) / (1 + p.inflation) ** (m / 12));
      }
      const real = (v + p.reserve) / discount;
      if (real >= p.goal) hits++;
      if (v + p.reserve < p.initial + months * net + unfunded - 1e-6) losses++;
      if (miss) short++;
      ddSum += worst;
      longestSum += maxUnder;
      fees += (noFee - v) / discount;
      firstShock += (a + p.reserve) / discount;
      lastShock += (b + p.reserve) / discount;
    }
    const curve = paths.map((values, year) => {
      values.sort((a, b) => a - b);
      const q = (f) => {
        const t = f * (N - 1),
          j = Math.floor(t);
        return values[j] + (values[j + 1] - values[j]) * (t - j);
      };
      return { year, lo: q(0.1), mid: q(0.5), hi: q(0.9) };
    });
    return {
      N,
      seed,
      curve,
      ...curve.at(-1),
      hit: hits / N,
      loss: losses / N,
      shortfall: short / N,
      drawdown: ddSum / N,
      underwater: longestSum / N,
      feeImpact: fees / N,
      early: firstShock / N,
      late: lastShock / N,
      paid: p.initial + months * p.monthly,
      withdrawals: p.withdraw * months,
      nominal: curve.at(-1).mid * discount,
    };
  }
  // Fictitious transaction. The later entry is always strictly AFTER first visibility.
  function latency(bars, index, delay, horizon, bps) {
    if (
      ![index, delay, horizon].every(Number.isSafeInteger) ||
      index < 0 ||
      delay < 0 ||
      horizon < 1 ||
      !Number.isFinite(bps) ||
      bps < 0 ||
      bps > 1000 ||
      index + delay + horizon >= bars.length
    )
      throw Error("No complete observation window.");
    const event = bars[index],
      release = bars[index + delay],
      entry = bars[index + delay + 1],
      end = bars[index + delay + horizon],
      k = bps / 10000;
    const copy = (end.close * (1 - k)) / (entry.open * (1 + k)) - 1,
      hindsight = (end.close * (1 - k)) / (event.close * (1 + k)) - 1;
    return {
      event: event.date,
      release: release.date,
      entry: entry.date,
      end: end.date,
      copy,
      hindsight,
      gap: copy - hindsight,
    };
  }
  function grade(probability, observed) {
    if (
      !Number.isFinite(probability) ||
      probability < 0 ||
      probability > 1 ||
      typeof observed !== "boolean"
    )
      throw Error("Invalid forecast");
    return (probability - Number(observed)) ** 2;
  }

  // An expanding, two-state Markov estimate with a uniform beta prior.
  // Last observed movement selects the row, future transitions never train that row.
  function rateAudit(rows, column = 11) {
    if (!Array.isArray(rows) || !Number.isInteger(column) || column < 0 || rows.length < 2)
      throw Error("Missing curve history.");
    const counts = [
        [1, 1],
        [1, 1],
      ],
      predictions = [];
    let last = null,
      prior = 0,
      direction = null,
      score = 0,
      baseline = 0,
      correct = 0;
    for (let i = 0; i < rows.length; i++) {
      const r = rows[i],
        v = r.values[column];
      if (!Number.isFinite(v) || (i && r.date <= rows[i - 1].date))
        throw Error("Expected ordered daily observations.");
      if (i === 0) {
        last = v;
        continue;
      }
      const current = v > last ? 1 : 0;
      if (direction !== null) {
        const [a, b] = counts[direction];
        if (i >= 12) {
          const probability = b / (a + b),
            base = (prior + 1) / (i + 1),
            observed = Boolean(current);
          score += grade(probability, observed);
          baseline += grade(base, observed);
          correct += Number(probability > 0.5 === observed);
          predictions.push({ asOf: rows[i - 1].date, date: r.date, probability, base, observed });
        }
        counts[direction][current]++;
      }
      direction = current;
      prior += current;
      last = v;
    }
    const n = predictions.length,
      [a, b] = counts[direction];
    return {
      predictions,
      n,
      brier: n ? score / n : null,
      baseline: n ? baseline / n : null,
      accuracy: n ? correct / n : null,
      probability: rows.length >= 12 ? b / (a + b) : null,
      contextCount: a + b - 2,
      counts,
    };
  }

  const apple = {
    symbol: "AAPL",
    basis: "raw USD cents",
    source:
      "Apple Investor Relations · StatMuse unadjusted closes · Yahoo Finance ex-date · checked 2026-12-26",
    rows: [
      ["2020-08-03", 43575],
      ["2020-08-06", 45561],
      ["2020-08-07", 44445, 82, "2020-08-13"],
      ["2020-08-13", 46004],
      ["2020-08-24", 50343],
      ["2020-08-28", 49923],
      ["2020-08-31", 12904, 0, null, 4, 1],
    ],
  };
  function equity(data, start = 0, qty = 1) {
    const check = (b, msg) => {
      if (!b) throw Error(msg);
    };
    const integer = (v) => Number.isSafeInteger(v) && v > 0;
    const day = (s) =>
      typeof s === "string" &&
      /^\d{4}-\d\d-\d\d$/.test(s) &&
      Number.isFinite(Date.parse(s)) &&
      new Date(s).toISOString().startsWith(s);
    check(
      data &&
        typeof data.symbol === "string" &&
        /^[A-Z][A-Z0-9.-]{0,11}$/.test(data.symbol) &&
        data.basis === "raw USD cents" &&
        typeof data.source === "string" &&
        data.source.trim() &&
        data.source.length <= 500,
      "Supply a symbol, source and raw USD cents.",
    );
    const rows = data.rows;
    check(
      Array.isArray(rows) &&
        rows.length >= 2 &&
        rows.length <= 25000 &&
        integer(qty) &&
        qty <= 1000000 &&
        Number.isInteger(start) &&
        start >= 0 &&
        start < rows.length,
      "Check row count, start and quantity.",
    );
    let shares = qty,
      cash = 0,
      due = 0,
      pending = new Map(),
      initial = 0,
      prev = "",
      result = [];
    const days = new Set(rows.map((r) => r?.[0]));
    for (const [i, row] of rows.entries()) {
      check(Array.isArray(row) && [2, 4, 6].includes(row.length), "Invalid price row.");
      const [date, close, div = 0, pay = null, n = 1, d = 1] = row;
      check(
        day(date) &&
          date > prev &&
          integer(close) &&
          integer(n) &&
          integer(d) &&
          date <= new Date().toISOString().slice(0, 10),
        "Invalid date, order, price or ratio.",
      );
      check(
        (div === 0 && pay === null) ||
          (typeof div === "number" &&
            integer(div * 2) &&
            day(pay) &&
            pay >= date &&
            days.has(pay) &&
            n === d),
        "Require a payment row and separate split and ex dates.",
      );
      prev = date;
      if (i < start) continue;
      if (i === start) initial = shares * close;
      else {
        check(
          Number.isSafeInteger(shares * n) && integer((shares * n) / d),
          "Fractional or excessive position. Cash-in-lieu terms required.",
        );
        shares = (shares * n) / d;
        if (div) {
          const amount = Number((BigInt(shares) * BigInt(2 * div) + 1n) / 2n);
          due += amount;
          pending.set(pay, (pending.get(pay) || 0) + amount);
        }
      }
      const paid = pending.get(date) || 0;
      cash += paid;
      due -= paid;
      const value = shares * close + cash + due;
      check(integer(value), "Position exceeds exact cent limits.");
      result.push({
        date,
        close,
        shares,
        cash,
        due,
        paid,
        value,
        change: value / initial - 1,
        event: [n !== d ? `${n}:${d} split` : "", div ? "Ex-dividend" : "", paid ? "Paid" : ""]
          .filter(Boolean)
          .join(" · "),
      });
    }
    if (data.exit !== undefined) {
      const exit = data.exit;
      const last = result.at(-1);
      check(
        exit &&
          typeof data.issue === "string" &&
          data.issue.trim() &&
          data.issue === exit.id &&
          data.symbol === exit.symbol &&
          exit.lastSession === last.date &&
          validDate(exit.end) &&
          exit.end > last.date &&
          exit.end <= new Date().toISOString().slice(0, 10),
        "Check issue identity and final trading session.",
      );
      const outcome = claim(exit, exit.end, shares);
      check(
        outcome.claim !== null,
        "ABSTAIN · missing or late terminal recovery evidence. No terminal return.",
      );
      const value = cash + due + outcome.claim;
      check(Number.isSafeInteger(value), "Terminal value exceeds exact cents.");
      result.push({
        date: exit.end,
        close: null,
        shares: 0,
        cash,
        due: due + outcome.claim,
        paid: 0,
        value,
        change: value / initial - 1,
        event: "Exit claim · uncollected",
      });
    }
    return result;
  }

  const nvidia = {
    symbol: "NVDA",
    basis: "raw USD cents",
    source: "NVIDIA Investor Relations · Yahoo Finance · checked 2026-12-26",
    rows: [
      ["2024-06-05", 122440],
      ["2024-06-07", 120888],
      ["2024-06-10", 12179, 0, null, 10, 1],
      ["2024-06-11", 12091, 1, "2024-06-28"],
      ["2024-06-28", 12354],
    ],
  };
  // Historical removal is not a sale. A cash claim is never buying power.
  const twitter = Object.freeze({
    symbol: "TWTR",
    id: "0001418091-common",
    start: "2013-11-07",
    lastSession: "2022-10-27",
    end: "2022-10-28",
    removal: "2022-11-08",
    known: "2022-10-28",
    recovery: 5420,
    source: "https://www.sec.gov/Archives/edgar/data/876661/000087666122000890/ruleprovisionnotice.htm",
  });
  const validDate = (s) =>
    typeof s === "string" &&
    /^\d{4}-\d\d-\d\d$/.test(s) &&
    Number.isFinite(Date.parse(s)) &&
    new Date(s).toISOString().slice(0, 10) === s;
  function claim(issue, asOf, qty) {
    if (!validDate(asOf) || !validDate(issue.end) || !Number.isSafeInteger(qty) || qty <= 0)
      throw Error("Invalid exit query");
    if (asOf < issue.end) return { state: "BEFORE EXIT", claim: null };
    if (
      !validDate(issue.known) ||
      asOf < issue.known ||
      typeof issue.source !== "string" ||
      !issue.source.trim() ||
      !Number.isSafeInteger(issue.recovery) ||
      issue.recovery < 0
    )
      return { state: "ABSTAIN", claim: null };
    const amount = issue.recovery * qty;
    if (!Number.isSafeInteger(amount)) throw Error("Unsafe amount");
    return { state: "GROSS CLAIM", claim: amount };
  }
  function auditDead(records, asOf) {
    if (!validDate(asOf) || asOf > "2014-07-10" || !Array.isArray(records) || !records.length)
      throw Error("Check archive date.");
    const ids = new Set(),
      overlap = [],
      removed = [];
    for (const r of records) {
      if (
        !r ||
        typeof r.id !== "string" ||
        !r.id ||
        ids.has(r.id) ||
        typeof r.symbol !== "string" ||
        !validDate(r.start) ||
        !validDate(r.end) ||
        r.end < r.start ||
        r.end > "2014-07-10" ||
        r.recovery !== null
      )
        throw Error("Invalid or duplicate historical listing.");
      ids.add(r.id);
      if (r.start <= asOf) (asOf < r.end ? overlap : removed).push({ id: r.id, symbol: r.symbol });
    }
    return { overlap, removed, ranking: "DENY" };
  }
  function validatePack(data, quant) {
    const names = ["AAPL", "MSFT", "AMZN", "TSLA"];
    if (
      data.scope !== "survivor-examples" ||
      data.stocks?.length !== 4 ||
      data.delisted?.length !== 428 ||
      !validDate(data.through) ||
      !data.sha256 ||
      Object.keys(data.sha256).length !== 13 ||
      Object.values(data.sha256).some((x) => typeof x !== "string" || !/^[a-f0-9]{64}$/.test(x))
    )
      throw Error("Incomplete private research pack.");
    auditDead(data.delisted, "2014-07-10");
    for (const [i, s] of data.stocks.entries()) {
      equity(s);
      quant.validate(s.bars);
      if (
        s.symbol !== names[i] ||
        s.issue !== ["0000320193-common","0000789019-common","0001018724-common","0001318605-common"][i] ||
        s.rows[0][0] !== "2015-01-02" ||
        s.rows.at(-1)[0] !== data.through ||
        s.bars.length !== s.rows.length ||
        s.rows.length !== data.stocks[0].rows.length ||
        s.rows.some(
          (r, j) =>
            r[0] !== data.stocks[0].rows[j][0] ||
            s.bars[j].date !== r[0] ||
            Math.round(100 * s.bars[j].close) !== r[1],
        )
      )
        throw Error("Mismatched equity calendar or raw price.");
    }
  }

  // Only Twitter has separately reviewed session boundaries in this release.
  function reviewImport(data, registry) {
    if (["JOAN","JOANQ","EXPR","EXPRQ","TCS","TCSG","TCSGQ","ENDP","ENDPQ","SRNE","SRNEQ","YELL","YELLQ","AUD","AUDAQ","GOL","GOLLQ","BIG","BIGGQ","SICP","SICPQ","REV","REVRQ","PRTY","PRTYQ","PTRA","PTRAQ","WE","WEWKQ","RAD","RADCQ","CORZ","CORZQ","CORZW","CORZZ","SAVE", "SAVEQ", "FRCB", "SIVBQ", "IRBT", "IRBTQ", "NKLA", "NKLAQ", "X", "HES", "WCG", "WL", "CSC", "CLVS", "CLVSQ", "SIVB", "SBNY", "FRC", "BBBYQ", "JCPNQ", "CHKAQ"].includes(data.symbol))
      throw Error("Unresolved exit or alternate symbol. Identity review required.");
    const names = registry.outcomes.filter(x => registry.issues[x.issue].symbol === data.symbol);
    const known = registry.outcomes.find(x => x.issue === data.issue);
    if (!known && !names.length && data.exit === undefined) return;
    if (!known || known.issue !== twitter.id || data.symbol !== twitter.symbol ||
        !data.exit || data.rows?.[0]?.[0] < twitter.start ||
        Object.entries(twitter).some(([k, v]) => k !== "start" && data.exit[k] !== v) ||
        data.exit.recovery !== known.cents || data.exit.source !== known.source)
      throw Error("Exit or reused ticker needs verified identity, session boundaries and proceeds.");
  }


  const api = {
    reviewImport,
    twitter,
    claim,
    auditDead,
    validatePack,
    nvidia,
    apple,
    equity,
    scenario,
    latency,
    grade,
    rateAudit,
  };
  if (typeof module !== "undefined") module.exports = api;
  else root.Science = api;
})(globalThis);
