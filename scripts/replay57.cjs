"use strict";
// Independent replay for the pinned public panels. Does not open a local journal.
const fs = require('node:fs'), zlib = require('node:zlib'), path = require('node:path');
const replay = (raw, cpi) => {
    const sum = x => x.reduce((s, t) => s + t, 0);
    const avg = x => sum(x) / x.length;
    const logistic = z => 1 / (1 + Math.exp(-z));
    const dot = (x, b) => sum(x.map((a, i) => b[i] * a)), sq = x => x * x;
    // Newton updates with an unpenalized intercept and unit ridge on the slopes.
    function fit(rows, inputs) {
        const dim = inputs.length;
        let b = Array(dim).fill(0);
        for (let t = 0; t < 40; t++) {
            let grad = b.map((v, i) => i ? -v : 0), M = b.map((_, i) => b.map((_, j) => Number(i === j && j > 0)));
            for (const { x, y } of rows) {
                let p = logistic(dot(inputs.map((_, i) => x[i]), b));
                for (let i = 0; i < dim; i++) {
                    grad[i] += x[i] * (y - p);
                    for (let j = 0; j < dim; j++)
                        M[i][j] += x[i] * x[j] * p * (1 - p);
                }
            }
            if (Math.max(...grad.map(Math.abs)) < 1e-9)
                return logistic(dot(inputs, b));
            for (let i = 0; i < dim; i++) {
                let a = M[i][i];
                if (!(a > 0))
                    throw Error('Degenerate design');
                M[i] = M[i].map(x => x / a);
                grad[i] /= a;
                for (let k = 0; k < dim; k++)
                    if (k !== i) {
                        let v = M[k][i];
                        M[k] = M[k].map((x, j) => x - v * M[i][j]);
                        grad[k] -= v * grad[i];
                    }
            }
            b = b.map((x, i) => x + grad[i]);
        }
        throw Error('fit');
    }
    // Sum overlapping blocks with zero-padded ends. This independently gives
    // the triangular lag weights used by the registered 12-lag interval.
    function area(z) {
        const n = z.length, c = avg(z), padding = Array(12).fill(0);
        const w = padding.concat(z.map(a => a - c), padding);
        let v = 0;
        for (let i = 12; i < w.length; i++)
            v += sq(sum(w.slice(i - 12, i + 1))) / 13;
        const energy = sum(w.map(sq));
        const radius = 1.96 * Math.sqrt(v) / n;
        return {
            ci: n >= 26 ? [c - radius, c + radius] : null,
            eff: energy === 0 ? null : Math.min(n, n * energy / v)
        };
    }
    function stat(rows, key, ref) {
        const q = rows.map(r => r[key]), n = rows.length;
        const x = rows.map(r => sq(r[key] - r.y));
        const delta = x.map((v, i) => v - sq(rows[i][ref] - rows[i].y));
        const log = (r, k) => -Math.log(Math.min(.999999, Math.max(.000001, 1 - Math.abs(r[k] - r.y))));
        const residuals = [0, 0, 0, 0, 0], groups = {};
        for (const [i, r] of rows.entries()) {
            const month = Number(r.day.slice(5, 7));
            const season = ['Winter', 'Winter', 'Spring', 'Spring', 'Spring', 'Summer', 'Summer', 'Summer', 'Fall', 'Fall', 'Fall', 'Winter'][month - 1];
            (groups[season] ??= []).push(x[i]);
            residuals[Math.min(4, Math.floor(5 * r[key]))] += r[key] - r.y;
        }
        return {
            n, brier: avg(x), log: avg(rows.map(r => log(r, key))), ece: sum(residuals.map(Math.abs)) / n,
            misses: rows.filter(r => (r[key] >= .5) !== !!r.y).length,
            stability: avg(q.slice(1).map((x, i) => Math.abs(x - q[i]))),
            drift: avg(x.slice(-30)) - avg(x.slice(-60, -30)),
            seasons: Object.fromEntries(Object.entries(groups).map(([k, v]) => [k, [v.length, avg(v)]])),
            eff: area(x).eff, delta: avg(delta), ci: area(delta).ci,
            logci: area(rows.map(r => log(r, key) - log(r, ref))).ci
        };
    }
    function ordered(rows) {
        if (rows.some(([day], i) => i && day <= rows[i - 1][0]))
            throw Error('Dates must be unique and chronological');
    }
    ordered(raw);
    ordered(cpi);
    const weather = [], wtest = [];
    for (const [day, cut, fs, os] of raw) {
        if (!fs.length || !os.length)
            continue;
        const [issue, f] = fs.at(-1), [pub, o] = os[0];
        if (!(day < '2016' && pub < '2016' && issue < cut
            && Date.parse(cut) - Date.parse(issue) <= 14400000
            && pub.slice(0, 10) === new Date(Date.parse(day) + 86400000).toISOString().slice(0, 10)))
            throw Error("vintage");
        const r = { day, pub, x: [1, (f - 60) / 10], y: Number(o > 60), raw: +(f > 60) };
        if (day >= '2015') {
            let seen = weather.filter(x => x.pub < cut);
            let season = seen.filter(x => x.day.slice(5, 7) === day.slice(5, 7));
            r.logistic = fit(seen, r.x);
            r.month = (sum(season.map(y => y.y)) + 1) / (season.length + 2);
            wtest.push(r);
        }
        weather.push(r);
    }
    const hist = [], panels = [[], []];
    for (let i = 1; i < cpi.length; i++) {
        let [day, pub, , a] = cpi[i], [prev, prevPub, , u, v] = cpi[i - 1];
        if (new Date(Date.parse(day + "-01") - 86400000).toISOString().slice(0, 7) !== prev)
            continue;
        let cut = new Date(Date.parse(pub) - 86400000).toISOString();
        if (!(prevPub < cut && pub < '2016'))
            throw Error('timing');
        let r = { day, pub, x: [1, u[6] / 10, v[6] / 10], y: +(a[6] > 2) };
        if (day >= '2002') {
            let rows = hist.filter(x => x.pub < cut);
            if (rows.length < 60)
                throw Error('Insufficient earlier editions');
            r.headline = fit(rows, r.x.slice(0, 2));
            r.core = fit(rows, r.x);
            panels[+(day >= '2008')].push(r);
        }
        hist.push(r);
    }
    if (weather.length !== 724 || wtest.length !== 361 || panels[0].length !== 72 || panels[1].length !== 95)
        throw Error("Public evidence coverage changed");
    return {
        pairs: weather.length,
        disagreements: wtest.filter(r => (r.logistic >= .5) !== !!r.raw).length,
        rawMiss: wtest.filter(r => r.raw !== r.y).length,
        weather: stat(wtest, 'logistic', 'month'),
        season: stat(wtest, 'month', 'month'),
        cpi: panels.map(p => [stat(p, 'headline', 'headline'), stat(p, 'core', 'headline')])
    };
};
function check(data) {
    const result = replay(data.weather, data.cpi);
    const rounded = (x, value) => Math.abs(x - value) < 0.00000051;
    if (result.rawMiss !== 19 || result.weather.misses !== 16 ||
        !rounded(result.weather.brier, .028341) || !rounded(result.season.brier, .088680) ||
        !rounded(result.cpi[0][0].brier, .254544) || !rounded(result.cpi[0][1].brier, .255408) ||
        !rounded(result.cpi[1][0].brier, .217263) || !rounded(result.cpi[1][1].brier, .217080) ||
        result.cpi.some(panel => panel[1].ci[0] >= 0 || panel[1].ci[1] <= 0))
        throw Error("Historical replay mismatch");
    return result;
}
function readPanels() {
    const pins = {
        'event54-weather.json': 'cebfcc69baff0fe8a2b52b0319438276fbefa2f59b7dbb3db87a16337bd64811',
        'macro.json': 'c9563df55759fd764d92578297640e688e71633adffe2a040aa63d62f191391d'
    };
    function read(name) {
        const bytes = fs.readFileSync(path.resolve(__dirname, '..', 'evidence', name));
        if (require('node:crypto').createHash('sha256').update(bytes).digest('hex') !== pins[name])
            throw Error('Historical evidence changed. Review required.');
        return JSON.parse(bytes.toString('utf8'));
    }
    const weather = read('event54-weather.json').rows;
    const macro = JSON.parse(zlib.inflateSync(Buffer.from(read('macro.json').payload, 'base64')));
    if (macro.tradeEligible !== false)
        throw Error('Unexpected evidence');
    return { weather, cpi: macro.cpi };
}
module.exports = { check, readPanels };
if (require.main === module) {
    console.log(JSON.stringify({ classification: 'Historical only', verdict: 'ABSTAIN', ...check(readPanels()) }, null, 2));
}
