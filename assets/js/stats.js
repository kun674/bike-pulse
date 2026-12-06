/* =========================================================================
   stats.js — 轻量统计引擎（纯前端，无依赖）
   提供：描述统计、Welch t 检验、Cohen's d、置信区间、Pearson 相关、p 值计算
   ========================================================================= */
(function (global) {
  'use strict';

  function mean(a) {
    var s = 0;
    for (var i = 0; i < a.length; i++) s += a[i];
    return s / a.length;
  }

  function variance(a) {
    var m = mean(a), s = 0;
    for (var i = 0; i < a.length; i++) s += (a[i] - m) * (a[i] - m);
    return a.length > 1 ? s / (a.length - 1) : 0;
  }

  function sd(a) { return Math.sqrt(variance(a)); }

  function quantile(sorted, q) {
    var pos = (sorted.length - 1) * q;
    var base = Math.floor(pos), rest = pos - base;
    if (sorted[base + 1] !== undefined) {
      return sorted[base] + rest * (sorted[base + 1] - sorted[base]);
    }
    return sorted[base];
  }

  /* ---- 不完全 Beta 函数（Numerical Recipes）---- */
  function logGamma(x) {
    var cof = [76.18009172947146, -86.50532032941677, 24.01409824083091,
      -1.231739572450155, 0.1208650973866179e-2, -0.5395239384953e-5];
    var y = x, tmp = x + 5.5;
    tmp -= (x + 0.5) * Math.log(tmp);
    var ser = 1.000000000190015;
    for (var j = 0; j < 6; j++) ser += cof[j] / ++y;
    return -tmp + Math.log(2.5066282746310005 * ser / x);
  }

  function betacf(a, b, x) {
    var MAXIT = 200, EPS = 3e-12, FPMIN = 1e-300;
    var qab = a + b, qap = a + 1, qam = a - 1;
    var c = 1, d = 1 - qab * x / qap;
    if (Math.abs(d) < FPMIN) d = FPMIN;
    d = 1 / d;
    var h = d;
    for (var m = 1; m <= MAXIT; m++) {
      var m2 = 2 * m;
      var aa = m * (b - m) * x / ((qam + m2) * (a + m2));
      d = 1 + aa * d;
      if (Math.abs(d) < FPMIN) d = FPMIN;
      c = 1 + aa / c;
      if (Math.abs(c) < FPMIN) c = FPMIN;
      d = 1 / d;
      h *= d * c;
      aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2));
      d = 1 + aa * d;
      if (Math.abs(d) < FPMIN) d = FPMIN;
      c = 1 + aa / c;
      if (Math.abs(c) < FPMIN) c = FPMIN;
      d = 1 / d;
      var del = d * c;
      h *= del;
      if (Math.abs(del - 1) < EPS) break;
    }
    return h;
  }

  function betai(a, b, x) {
    if (x <= 0) return 0;
    if (x >= 1) return 1;
    var bt = Math.exp(logGamma(a + b) - logGamma(a) - logGamma(b) +
      a * Math.log(x) + b * Math.log(1 - x));
    if (x < (a + 1) / (a + b + 2)) return bt * betacf(a, b, x) / a;
    return 1 - bt * betacf(b, a, 1 - x) / b;
  }

  /* Student t 分布双侧 p 值 */
  function tTestP(t, df) {
    var x = df / (df + t * t);
    return betai(df / 2, 0.5, x);
  }

  /* t 分布分位数（用于置信区间），用二分法反解 */
  function tQuantile(p, df) {
    var lo = 0, hi = 200;
    for (var i = 0; i < 200; i++) {
      var mid = (lo + hi) / 2;
      var cdf = 1 - tTestP(mid, df) / 2;
      if (cdf < p) lo = mid; else hi = mid;
    }
    return (lo + hi) / 2;
  }

  /* Welch 独立样本 t 检验 */
  function welchTTest(a, b) {
    var n1 = a.length, n2 = b.length;
    var m1 = mean(a), m2 = mean(b);
    var v1 = variance(a), v2 = variance(b);
    var se = Math.sqrt(v1 / n1 + v2 / n2);
    var t = (m1 - m2) / se;
    var df = Math.pow(v1 / n1 + v2 / n2, 2) /
      (Math.pow(v1 / n1, 2) / (n1 - 1) + Math.pow(v2 / n2, 2) / (n2 - 1));
    var p = tTestP(Math.abs(t), df);
    var crit = tQuantile(0.975, df);
    var diff = m1 - m2;
    var pooled = Math.sqrt(((n1 - 1) * v1 + (n2 - 1) * v2) / (n1 + n2 - 2));
    var d = pooled > 0 ? diff / pooled : 0;
    return {
      n1: n1, n2: n2, mean1: m1, mean2: m2, sd1: Math.sqrt(v1), sd2: Math.sqrt(v2),
      diff: diff, se: se, t: t, df: df, p: p, d: d,
      ciLo: diff - crit * se, ciHi: diff + crit * se, crit: crit
    };
  }

  /* Wilcoxon 秩和检验的近似版本（大样本正态近似） */
  function rankSumApprox(a, b) {
    var all = [], i;
    for (i = 0; i < a.length; i++) all.push({ v: a[i], g: 0 });
    for (i = 0; i < b.length; i++) all.push({ v: b[i], g: 1 });
    all.sort(function (x, y) { return x.v - y.v; });
    var n = all.length, i2 = 0, rankSum = 0;
    while (i2 < n) {
      var j = i2;
      while (j + 1 < n && all[j + 1].v === all[i2].v) j++;
      var avgRank = (i2 + j) / 2 + 1;
      for (var k = i2; k <= j; k++) if (all[k].g === 0) rankSum += avgRank;
      i2 = j + 1;
    }
    var n1 = a.length, n2 = b.length;
    var mu = n1 * (n + 1) / 2;
    var sigma = Math.sqrt(n1 * n2 * (n + 1) / 12);
    var z = (rankSum - mu) / sigma;
    // 正态近似 p
    var p = 2 * (1 - normCdf(Math.abs(z)));
    return { z: z, p: p, u: rankSum - n1 * (n1 + 1) / 2 };
  }

  function normCdf(x) {
    var t = 1 / (1 + 0.2316419 * Math.abs(x));
    var d = 0.3989423 * Math.exp(-x * x / 2);
    var p = d * t * (0.3193815 + t * (-0.3565638 + t * (1.781478 + t * (-1.821256 + t * 1.330274))));
    return x > 0 ? 1 - p : p;
  }

  function pearson(x, y) {
    var n = Math.min(x.length, y.length);
    var mx = mean(x.slice(0, n)), my = mean(y.slice(0, n));
    var sxy = 0, sxx = 0, syy = 0;
    for (var i = 0; i < n; i++) {
      var dx = x[i] - mx, dy = y[i] - my;
      sxy += dx * dy; sxx += dx * dx; syy += dy * dy;
    }
    var r = sxy / Math.sqrt(sxx * syy);
    var t = r * Math.sqrt((n - 2) / (1 - r * r));
    return { r: r, n: n, t: t, p: tTestP(Math.abs(t), n - 2) };
  }

  function histogram(values, bins, lo, hi) {
    if (lo === undefined) lo = Math.min.apply(null, values);
    if (hi === undefined) hi = Math.max.apply(null, values);
    var w = (hi - lo) / bins;
    var counts = new Array(bins).fill(0);
    for (var i = 0; i < values.length; i++) {
      var idx = Math.floor((values[i] - lo) / w);
      if (idx < 0) idx = 0;
      if (idx >= bins) idx = bins - 1;
      counts[idx]++;
    }
    var centers = [];
    for (var b = 0; b < bins; b++) centers.push(lo + w * (b + 0.5));
    return { counts: counts, centers: centers, width: w, lo: lo, hi: hi };
  }

  function fmtP(p) {
    if (p < 0.0001) return p.toExponential(2);
    return p.toFixed(4);
  }

  global.Stats = {
    mean: mean, variance: variance, sd: sd, quantile: quantile,
    welchTTest: welchTTest, rankSumApprox: rankSumApprox, tTestP: tTestP,
    tQuantile: tQuantile, pearson: pearson, histogram: histogram,
    normCdf: normCdf, fmtP: fmtP, betai: betai, logGamma: logGamma
  };
})(window);
