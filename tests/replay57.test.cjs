"use strict";
const {test} = require("node:test");
const assert = require("node:assert/strict");
const {readPanels, check} = require("../scripts/replay57.cjs");

test("Fixed public development panels reproduce paired results", () => {
    const {weather, disagreements, cpi} = check(readPanels());
    const close = (actual, expected) => assert.ok(Math.abs(actual - expected) < 1e-6);
    assert.equal(disagreements, 17);
    close(weather.log, .094654);
    close(weather.ece, .020947);
    close(weather.eff, 147.401744);
    close(weather.drift, -.060561);
    close(weather.stability, .097894);
    close(weather.ci[0], -.092552);
    close(weather.ci[1], -.028125);
    close(weather.logci[0], -.270660);
    close(weather.logci[1], -.103835);
    assert.deepEqual(Object.values(weather.seasons).map(([n]) => n), [88,92,90,91]);
    for (const [, core] of cpi) {
        assert.ok(core.logci[0] < 0 && core.logci[1] > 0);
        assert.ok(core.eff > 0 && core.eff <= core.n);
    }
});

test("Replay rejects duplicate days, reversed months and late forecasts", () => {
    const panels = readPanels();
    const {weather, cpi} = panels;
    assert.throws(() => check({...panels, weather:[weather[0], ...weather]}), /chronological/);
    assert.throws(() => check({...panels, cpi:cpi.slice().reverse()}), /chronological/);
    const row = weather.find(r => r[2].length && r[3].length);
    row[2].at(-1)[0] = row[1];
    assert.throws(() => check(panels), /vintage/);
});
