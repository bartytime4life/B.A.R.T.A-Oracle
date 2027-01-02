const { test } = require("node:test"), a = require("node:assert/strict");
const { measureMoves, movesExample } = require("../web/moves.js");

// 101 quiet days that swing by a tenth of a percent, a market that stands still, and news on top.
const day = i => new Date(Date.UTC(2026, 0, 1 + i)).toISOString().slice(0, 10);
function world(jumps, n = 101) {
  const days = [[day(0), 100]], base = [[day(0), 50]];
  for (let i = 1; i < n; i++) {
    days.push([day(i), days[i - 1][1] * (1 + (jumps[i] ?? (i % 2 ? 0.1 : -0.1)) / 100)]);
    base.push([day(i), 50]);
  }
  return { days, base, events: Object.keys(jumps).map(i => ({ day: day(Number(i)), at: 0, title: "News " + i, kind: "Earnings results" })) };
}
const near = (x, y) => a.ok(Math.abs(x - y) < 1e-9, `${x} is not ${y}`);

test("A news day is compared with the days without news", () => {
  const f = measureMoves(world({ 20: 5, 40: -4, 60: 0.05 }));
  a.deepEqual(f.rows.map(r => r.big), [1, -1, 0]);
  near(f.rows[0].beyond, 5);
  near(f.normal[0], -0.1);
  near(f.normal[1], 0.1);
  a.equal(f.big, 2);
  near(f.chance, 0.3);
});
test("The market's own move is taken out", () => {
  const d = world({ 20: 5 });
  for (let i = 20; i < d.base.length; i++) d.base[i][1] = 50 * 1.05;
  const [r] = measureMoves(d).rows;
  near(r.own, 5);
  near(r.all, 5);
  near(r.beyond, 0);
  a.equal(r.big, 0);
});
test("Five trading days start at the close before the news", () => {
  const d = world({ 20: 5, 98: 2 }), f = measureMoves(d);
  near(f.rows[0].week.own, 100 * (d.days[24][1] / d.days[19][1] - 1));
  a.equal(f.rows[1].week, null);
});
test("News without a closing price waits, and news on one day is one move", () => {
  const d = world({ 20: 5 });
  d.events.push({ day: day(20), kind: "Other event", title: "Second" }, { day: day(300), kind: "Other event", title: "Later" }, { day: day(0), kind: "Other event", title: "No day before" });
  const f = measureMoves(d);
  a.equal(f.rows.length, 1);
  a.equal(f.rows[0].events.length, 2);
  a.equal(f.waiting, 1);
  a.deepEqual(f.kinds.map(k => k.n), [1, 1]);
});
test("Too few days say nothing about what is normal", () => {
  const f = measureMoves(world({ 20: 5 }, 40));
  a.equal(f.normal, null);
  a.equal(f.big, 0);
});
test("A shorter period keeps the same idea of normal", () => {
  const d = world({ 20: 5, 80: 5 }), f = measureMoves(d, day(50));
  a.equal(f.rows.length, 1);
  a.deepEqual(f.normal, measureMoves(d).normal);
});
test("A day missing from the market is left out of both", () => {
  const d = world({ 20: 5 });
  d.base.splice(30, 1);
  const f = measureMoves(d);
  a.equal(f.days.length, 100);
  a.equal(f.base.length, 100);
});
test("A change across a missing session is not one day's move", () => {
  const d = world({ 20: 5, 27: 3, 60: 5 });
  d.base.splice(19, 1);  // The day before the first news
  d.base.splice(d.base.findIndex(([x]) => x === day(31)), 1);  // Five days after the second
  const f = measureMoves(d);
  a.deepEqual(f.rows.map(r => r.day), [day(27), day(60)]);
  a.equal(f.missing, 1);
  a.equal(f.rows[0].week, null);
  a.equal(f.rows[0].late, false);
  near(f.rows[1].week.own, 100 * (d.days[64][1] / d.days[59][1] - 1));
  near(f.normal[1], 0.1);
});
test("The market by itself has nothing to compare with", () => {
  const f = measureMoves({ ...world({ 20: 5 }), base: null });
  near(f.rows[0].beyond, 5);
  a.equal(f.base, null);
});
test("The example is the same each time and shows both kinds of day", () => {
  const f = measureMoves(movesExample());
  a.deepEqual(movesExample(), movesExample());
  a.ok(f.big > 2 && f.big < f.rows.length);
});
