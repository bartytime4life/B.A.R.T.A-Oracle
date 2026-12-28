"use strict";

// USD prices use 1/10,000 units. Book quantities use hundredths.
// Only the calculator's final display converts microdollars to floating point.
const ContractMath = (() => {
  const valid = Number.isSafeInteger;
  function quote(row) {
    if (!valid(row.bid) || !valid(row.ask) || row.bid <= 0 ||
        row.bid >= row.ask || row.ask >= 10000) return null;
    return {midpoint: (row.bid + row.ask) / 20000, spread: (row.ask - row.bid) / 10000};
  }

  function freshness(received, close, now) {
    const age = now - Date.parse(received), left = Date.parse(close) - now;
    if (!Number.isFinite(age) || !Number.isFinite(left) || age < -5000) return "Check snapshot timestamps";
    if (left <= 0) return "Scheduled close reached";
    if (age >= 120000) return "Snapshot is at least two minutes old";
    return "";
  }

  // General direct-member taker model. Each visible price level is one assumed fill.
  function sweep(levels, count, multiplier) {
    let remaining = count * 100, paid = 0, cost = 0, pool = 0, previous = 0, first, fills = 0;
    for (const [opposite, size] of levels) {
      const price = 10000 - opposite;
      if (!(valid(price) && price > previous && price < 10000 && typeof size === "string" &&
          /^[0-9]{1,20}(?:\.[0-9]{1,2})?$/.test(size))) return null;
      const [whole, fraction = ""] = size.split(".");
      const units = BigInt(whole) * 100n + BigInt(fraction.padEnd(2, "0"));
      const n = units > BigInt(remaining) ? remaining : Number(units);
      if (!n) return null;
      previous = price;
      first ??= price;
      const amount = price * n;
      const raw = 7n * BigInt(multiplier) * BigInt(n) * BigInt(price) * BigInt(10000 - price);
      const fee = Number((raw + 99999999n) / 100000000n);
      const extra = (100 - (amount + fee) % 100) % 100;
      pool += extra;
      const rebate = Math.floor(Math.min(pool, fee + extra) / 100) * 100;
      pool -= rebate;
      cost += amount;
      paid += amount + fee + extra - rebate;
      remaining -= n;
      fills++;
      if (!remaining) break;
    }
    if (remaining) return null;
    return {fills, fees: (paid - cost) / 1e6, loss: paid / 1e6,
      gain: count - paid / 1e6, slippage: (cost - first * count * 100) / 1e6,
      average: cost / 1e6 / count, breakEven: paid / 1e6 / count};
  }

  function evaluate(m, book, input, now = Date.now()) {
    const {side, count, yes, error, multiplier} = input;
    const stale = freshness(m.received, m.close, now);
    if (stale) return {reason: stale + ". Refresh markets."};
    if (!quote(m)) return {reason: "A two-sided listing is required."};
    if (!m.primary?.trim()) return {reason: "Missing settlement rules."};
    if (!book || book.ticker !== m.ticker || !book.yes?.length || !book.no?.length)
      return {reason: "Load a two-sided book for this contract."};
    const oldBook = freshness(book.received, m.close, now);
    if (oldBook) return {reason: oldBook + ". Refresh bids."};
    if (book.yes[0][0] + book.no[0][0] >= 10000) return {reason: "Locked or crossed book."};
    if (!["yes", "no"].includes(side) || !valid(count) || count < 1 || count > 10000 ||
        !Number.isFinite(yes) || yes < 0 || yes > 100 || !Number.isFinite(error) || error < 0 || error > 100)
      return {reason: "Check size, probability and error range."};
    if (!valid(multiplier) || multiplier < 0 || multiplier > 1000)
      return {reason: "Confirm the general taker schedule and applicable multiplier."};
    const result = sweep(side === "yes" ? book.no : book.yes, count, multiplier);
    if (!result) return {reason: "Insufficient visible depth. No fill extrapolation."};
    const p = side === "yes" ? yes / 100 : 1 - yes / 100;
    const range = [Math.max(0, p - error / 100), p, Math.min(1, p + error / 100)];
    return {...result, range, expected: range.map(x => count * x - result.loss)};
  }
  return {quote, freshness, evaluate};
})();
if (typeof module !== "undefined") module.exports = ContractMath;
