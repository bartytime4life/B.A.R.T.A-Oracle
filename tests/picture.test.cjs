const { test } = require("node:test"), a = require("node:assert/strict");
const { moneyStory, rightBands, rightLuck, pictureExample } = require("../web/picture.js");

const at = iso => Date.parse(iso) / 1000;
const compare = { days: ["2027-01-04", "2027-01-05", "2027-01-07"], rows: { account: { line: [100000, 101000, 99000] }, mix: { line: [100000, 100500, 99500] } } };

test("The story lines up decisions with the days of the prices", () => {
  const f = moneyStory(compare, [{ id: 1, state: "filled", approved: at("2027-01-05T15:00:00Z") }, { id: 2, state: "rejected", written: at("2027-01-07T01:00:00Z") },
    { id: 3, state: "expired", written: at("2027-01-05T15:00:00Z") }, { id: 4, state: "filled", approved: at("2026-12-01T15:00:00Z") }], 1000);
  a.deepEqual(f.gap, [0, 500, -500]);
  a.equal(f.result, -1000);
  a.equal(f.index, null);
  a.deepEqual(f.marks.map(m => [m.i, m.orders.map(o => o.id), m.done]), [[1, [1, 2], true]]);  // 8 PM on January 6 in New York is before the prices of January 7.
});
test("A missing comparison leaves the account", () => {
  const f = moneyStory({ days: compare.days, rows: { account: compare.rows.account } }, [], 1000);
  a.equal(f.gap, null);
  a.deepEqual(f.marks, []);
});
test("Chances are grouped and compared with luck", () => {
  const many = (said, won, n) => Array.from({ length: n }, (_, i) => ({ said, won: i < won }));
  const [low, high] = rightBands([...many(10, 1, 10), ...many(80, 40, 100)]);
  a.deepEqual([low.n, low.said, low.won, low.off], [10, 10, 10, false]);
  a.deepEqual([high.n, high.won, high.off], [100, 40, true]);
  a.ok(high.low > 71 && high.high < 89);
  a.equal(rightLuck({ said: 50, won: 100, n: 1 }).off, false);
  a.deepEqual(rightBands([]), []);
});
test("The example is the same each time and has both answers", () => {
  a.deepEqual(pictureExample(), pictureExample());
  const e = pictureExample(), f = moneyStory(e.compare, e.history, e.dollars);
  a.ok(f.marks.some(m => m.done) && f.marks.some(m => !m.done) && e.arena.map(rightLuck).some(b => b.off));
});
