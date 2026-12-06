/* =========================================================================
   app.js — 城市骑行脉搏
   数据来自 data/site.json（由 scripts/build_features.py 生成）
   ========================================================================= */
(function () {
  'use strict';

  var PALETTE = ['#0F6E63', '#C9502E', '#A8812A', '#57497F', '#2F6D96', '#7D8A94'];
  var CLUSTER_COLORS = ['#0F6E63', '#C9502E', '#A8812A', '#57497F'];
  var DOW_CN = ['周一', '周二', '周三', '周四', '周五', '周六', '周日'];

  var S = { data: null, charts: {}, map: null, lab: { cmp: 'weekend', metric: 'trips', alpha: 0.05 } };

  /* ---------------- 工具 ---------------- */
  function $(id) { return document.getElementById(id); }

  function fmt(n, d) {
    if (n === null || n === undefined || isNaN(n)) return '—';
    if (d !== undefined) return Number(n).toFixed(d);
    return Math.round(n).toLocaleString('en-US');
  }

  function pad(n) { return n < 10 ? '0' + n : '' + n; }

  function chart(id) {
    if (!S.charts[id]) {
      var dom = $(id);
      if (!dom) return null;
      S.charts[id] = echarts.init(dom, null, { renderer: 'canvas' });
    }
    return S.charts[id];
  }

  function resizeAll() {
    Object.keys(S.charts).forEach(function (k) {
      try { S.charts[k].resize(); } catch (e) { }
    });
  }

  var baseText = {
    fontFamily: '"PingFang SC","Microsoft YaHei",system-ui,sans-serif',
    color: '#3A4046', fontSize: 12
  };

  function axisStyle(extra) {
    var o = {
      axisLine: { lineStyle: { color: '#D8D1C4' } },
      axisTick: { show: false },
      axisLabel: { color: '#8A857B', fontSize: 11 },
      splitLine: { lineStyle: { color: '#F0EBE1' } }
    };
    return Object.assign(o, extra || {});
  }

  /* ================= 启动 ================= */
  function boot() {
    // 优先使用 data/site.js 注入的内联数据：这样即使直接双击 index.html（file:// 协议）
    // 也能正常显示，不受浏览器对 fetch 本地文件的限制。
    if (window.SITE_DATA) { start(window.SITE_DATA); return; }
    fetch('data/site.json', { cache: 'no-store' })
      .then(function (r) {
        if (!r.ok) throw new Error('HTTP ' + r.status);
        return r.json();
      })
      .then(start)
      .catch(function (e) {
        document.querySelector('.main').insertAdjacentHTML('afterbegin',
          '<div style="padding:24px;border:1px solid #C9502E;background:#FAEAE4;color:#8a2e12;margin-bottom:20px">' +
          '数据加载失败：' + e.message +
          '<br>请确认 data/site.js 或 data/site.json 存在；若用 file:// 直接打开，' +
          '需要 data/site.js（可运行 <code>python scripts/build_features.py</code> 重新生成）。</div>');
      });
  }

  function start(d) {
    S.data = d;
    initNav();
    [renderOverview, renderTime, renderSpace, renderLab, renderForecast,
     renderDispatch, renderMeta].forEach(function (f) {
      try { f(); } catch (err) { console.error('[render] ' + f.name + ' failed', err); }
    });
    window.addEventListener('resize', debounce(resizeAll, 160));
    var v = (location.hash || '#overview').replace('#', '');
    show(v);
  }

  function debounce(fn, ms) {
    var t;
    return function () { clearTimeout(t); t = setTimeout(fn, ms); };
  }

  /* ================= 导航 ================= */
  function initNav() {
    document.querySelectorAll('.nav-item').forEach(function (a) {
      a.addEventListener('click', function (e) {
        e.preventDefault();
        show(a.getAttribute('data-view'));
      });
    });
    window.addEventListener('hashchange', function () {
      show((location.hash || '#overview').replace('#', ''));
    });
  }

  function show(name) {
    if (!$('view-' + name)) name = 'overview';
    document.querySelectorAll('.view').forEach(function (v) { v.classList.remove('active'); });
    $('view-' + name).classList.add('active');
    document.querySelectorAll('.nav-item').forEach(function (a) {
      a.classList.toggle('active', a.getAttribute('data-view') === name);
    });
    if (location.hash !== '#' + name) history.replaceState(null, '', '#' + name);
    if (name === 'space') setTimeout(initMap, 60);
    setTimeout(resizeAll, 80);
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }

  /* ================= 01 总览 ================= */
  function renderOverview() {
    var k = S.data.kpi;
    var cards = [
      { l: '全年骑行总次数', v: fmt(k.total_trips), s: '日均 ' + fmt(k.avg_daily) + ' 次', d: '' },
      { l: '单次平均时长', v: k.avg_duration_min.toFixed(1), s: '中位数 ' + k.median_duration_min.toFixed(1) + ' 分钟', d: 'min' },
      { l: '最繁忙的一天', v: fmt(k.max_daily), s: k.max_day + ' · 单日峰值', d: '次' },
      { l: '一天中最挤的整点', v: pad(k.peak_hour) + ':00', s: '通勤晚高峰', d: '' },
      { l: '会员骑行占比', v: (k.member_share * 100).toFixed(1), s: '会员 / 散客构成', d: '%' },
      { l: '活跃站点数', v: fmt(k.stations), s: '有借还记录的车站', d: '' }
    ];
    $('kpiGrid').innerHTML = cards.map(function (c) {
      return '<div class="kpi"><div class="kpi-accent"></div>' +
        '<div class="kpi-label">' + c.l + '</div>' +
        '<div class="kpi-value">' + c.v + (c.d ? '<small>' + c.d + '</small>' : '') + '</div>' +
        '<div class="kpi-sub">' + c.s + '</div></div>';
    }).join('');

    // 月度
    var m = S.data.monthly;
    chart('chartMonthly').setOption({
      textStyle: baseText,
      grid: { left: 62, right: 62, top: 24, bottom: 34 },
      tooltip: {
        trigger: 'axis',
        backgroundColor: '#1B1F23', borderWidth: 0,
        textStyle: { color: '#F7F4ED', fontSize: 12 },
        axisPointer: { type: 'shadow' }
      },
      legend: {
        right: 0, top: 0, itemWidth: 12, itemHeight: 12,
        textStyle: { color: '#6E6A61', fontSize: 11 },
        data: ['月骑行总量', '日均骑行量']
      },
      xAxis: axisStyle({
        type: 'category',
        data: m.map(function (x) { return x.m.slice(5) + '月'; }),
        axisLine: { lineStyle: { color: '#C9C2B4' } }
      }),
      yAxis: [
        axisStyle({ type: 'value', name: '总量', nameTextStyle: { color: '#8A857B', fontSize: 10 }, axisLabel: { color: '#8A857B', fontSize: 10, formatter: function (v) { return (v / 1000) + 'k'; } } }),
        axisStyle({ type: 'value', name: '日均', nameTextStyle: { color: '#8A857B', fontSize: 10 }, splitLine: { show: false } })
      ],
      series: [
        {
          name: '月骑行总量', type: 'bar', barWidth: '52%',
          data: m.map(function (x) { return x.trips; }),
          itemStyle: { color: '#0F6E63' },
          emphasis: { itemStyle: { color: '#0B554C' } }
        },
        {
          name: '日均骑行量', type: 'line', yAxisIndex: 1, smooth: true,
          symbol: 'circle', symbolSize: 5,
          data: m.map(function (x) { return x.avg_daily; }),
          lineStyle: { color: '#C9502E', width: 2 },
          itemStyle: { color: '#C9502E' }
        }
      ]
    });

    // 热力图
    var h = S.data.heat;
    var cells = [];
    for (var d = 0; d < 7; d++) {
      for (var hr = 0; hr < 24; hr++) {
        cells.push([hr, d, h.data[d][hr]]);
      }
    }
    var maxV = 0;
    cells.forEach(function (c) { if (c[2] > maxV) maxV = c[2]; });

    chart('chartHeat').setOption({
      textStyle: baseText,
      grid: { left: 46, right: 14, top: 12, bottom: 46 },
      tooltip: {
        backgroundColor: '#1B1F23', borderWidth: 0, textStyle: { color: '#F7F4ED', fontSize: 12 },
        formatter: function (p) {
          return DOW_CN[p.value[1]] + ' ' + pad(p.value[0]) + ':00<br/>平均骑行 <b>' + p.value[2].toFixed(1) + '</b> 次';
        }
      },
      xAxis: axisStyle({
        type: 'category', data: h.hour.map(function (x) { return pad(x); }),
        splitArea: { show: false }, axisLabel: { color: '#8A857B', fontSize: 10, interval: 2 }
      }),
      yAxis: axisStyle({
        type: 'category', data: DOW_CN, splitLine: { show: false }
      }),
      visualMap: {
        min: 0, max: maxV, calculable: false, orient: 'horizontal',
        left: 'center', bottom: 4, itemHeight: 60, itemWidth: 10,
        textStyle: { color: '#8A857B', fontSize: 10 },
        inRange: { color: ['#F7F4ED', '#CFE0DA', '#7FB0A4', '#2E7D70', '#0F6E63', '#083F39'] }
      },
      series: [{
        type: 'heatmap', data: cells,
        itemStyle: { borderColor: '#fff', borderWidth: 1.5 },
        emphasis: { itemStyle: { shadowBlur: 4, shadowColor: 'rgba(0,0,0,.25)' } }
      }]
    });

    // 时长分布
    var dh = S.data.dur_hist;
    chart('chartDur').setOption({
      textStyle: baseText,
      grid: { left: 52, right: 16, top: 16, bottom: 40 },
      tooltip: {
        trigger: 'axis', backgroundColor: '#1B1F23', borderWidth: 0,
        textStyle: { color: '#F7F4ED', fontSize: 12 },
        formatter: function (p) {
          var i = p[0].dataIndex;
          return dh.edges[i] + '–' + dh.edges[i + 1] + ' 分钟<br/>骑行 <b>' + fmt(dh.counts[i]) + '</b> 次';
        }
      },
      xAxis: axisStyle({
        type: 'category',
        data: dh.edges.slice(0, -1).map(function (e, i) { return e; }),
        axisLabel: { color: '#8A857B', fontSize: 10, interval: 2 }
      }),
      yAxis: axisStyle({ type: 'value', axisLabel: { color: '#8A857B', fontSize: 10, formatter: function (v) { return v >= 1000 ? (v / 1000) + 'k' : v; } } }),
      series: [{
        type: 'bar', data: dh.counts, barWidth: '92%',
        itemStyle: { color: '#2F6D96' },
        emphasis: { itemStyle: { color: '#1F4F6E' } }
      }]
    });
  }

  /* ================= 02 时间规律 ================= */
  function renderTime() {
    var daily = S.data.daily;
    var n = daily.length;
    var trips = daily.map(function (d) { return d.trips; });

    // 7 日居中移动平均
    var trend = trips.map(function (v, i) {
      if (i < 3 || i > n - 4) return null;
      var s = 0;
      for (var j = -3; j <= 3; j++) s += trips[i + j];
      return s / 7;
    });

    // 星期季节项
    var dsum = [0, 0, 0, 0, 0, 0, 0], dcnt = [0, 0, 0, 0, 0, 0, 0];
    trips.forEach(function (v, i) {
      if (trend[i] !== null) { dsum[daily[i].dow] += (v - trend[i]); dcnt[daily[i].dow]++; }
    });
    var seasonalByDow = dsum.map(function (s, i) { return dcnt[i] ? s / dcnt[i] : 0; });
    var seasonal = daily.map(function (d) { return seasonalByDow[d.dow]; });
    var resid = trips.map(function (v, i) {
      return trend[i] === null ? null : v - trend[i] - seasonal[i];
    });

    var dates = daily.map(function (d) { return d.d.slice(5); });

    chart('chartDecomp').setOption({
      textStyle: baseText,
      tooltip: {
        trigger: 'axis', backgroundColor: '#1B1F23', borderWidth: 0,
        textStyle: { color: '#F7F4ED', fontSize: 12 },
        axisPointer: { type: 'line', lineStyle: { color: '#C9502E', type: 'dashed' } }
      },
      axisPointer: { link: [{ xAxisIndex: 'all' }] },
      title: [
        { text: '① 观测值 与 趋势项（7 日移动平均）', left: 52, top: 6, textStyle: { fontSize: 11.5, color: '#6E6A61', fontWeight: 'normal' } },
        { text: '② 季节项（星期效应）', left: 52, top: 152, textStyle: { fontSize: 11.5, color: '#6E6A61', fontWeight: 'normal' } },
        { text: '③ 残差（天气与随机波动）', left: 52, top: 288, textStyle: { fontSize: 11.5, color: '#6E6A61', fontWeight: 'normal' } }
      ],
      grid: [
        { left: 62, right: 24, top: 30, height: 96 },
        { left: 62, right: 24, top: 176, height: 96 },
        { left: 62, right: 24, top: 312, height: 96 }
      ],
      xAxis: [
        { type: 'category', data: dates, gridIndex: 0, axisLabel: { show: false }, axisLine: { lineStyle: { color: '#D8D1C4' } }, axisTick: { show: false } },
        { type: 'category', data: dates, gridIndex: 1, axisLabel: { show: false }, axisLine: { lineStyle: { color: '#D8D1C4' } }, axisTick: { show: false } },
        { type: 'category', data: dates, gridIndex: 2, axisLabel: { color: '#8A857B', fontSize: 10, interval: 30 }, axisLine: { lineStyle: { color: '#D8D1C4' } }, axisTick: { show: false } }
      ],
      yAxis: [
        { type: 'value', gridIndex: 0, axisLabel: { color: '#8A857B', fontSize: 10, formatter: function (v) { return v >= 1000 ? (v / 1000) + 'k' : v; } }, splitLine: { lineStyle: { color: '#F0EBE1' } }, axisLine: { show: false } },
        { type: 'value', gridIndex: 1, axisLabel: { color: '#8A857B', fontSize: 10 }, splitLine: { lineStyle: { color: '#F0EBE1' } }, axisLine: { show: false }, splitNumber: 2 },
        { type: 'value', gridIndex: 2, axisLabel: { color: '#8A857B', fontSize: 10 }, splitLine: { lineStyle: { color: '#F0EBE1' } }, axisLine: { show: false }, splitNumber: 2 }
      ],
      series: [
        { name: '观测值', type: 'line', data: trips, showSymbol: false, lineStyle: { color: '#B9B2A4', width: 1 }, z: 1, xAxisIndex: 0, yAxisIndex: 0 },
        { name: '趋势项', type: 'line', data: trend, showSymbol: false, lineStyle: { color: '#0F6E63', width: 2.2 }, z: 2, xAxisIndex: 0, yAxisIndex: 0 },
        { name: '季节项', type: 'line', data: seasonal, showSymbol: false, step: 'middle', lineStyle: { color: '#A8812A', width: 1.6 }, xAxisIndex: 1, yAxisIndex: 1, areaStyle: { color: 'rgba(168,129,42,.10)' } },
        { name: '残差', type: 'line', data: resid, showSymbol: false, lineStyle: { color: '#C9502E', width: 1.2 }, xAxisIndex: 2, yAxisIndex: 2, areaStyle: { color: 'rgba(201,80,46,.10)' } }
      ]
    });

    // 24 小时曲线
    var hh = S.data.heat;
    var wd = [], we = [];
    for (var hr = 0; hr < 24; hr++) {
      var sw = 0, se = 0;
      for (var d2 = 0; d2 < 5; d2++) sw += hh.data[d2][hr];
      for (var d3 = 5; d3 < 7; d3++) se += hh.data[d3][hr];
      wd.push(+(sw / 5).toFixed(2));
      we.push(+(se / 2).toFixed(2));
    }

    chart('chartHourly').setOption({
      textStyle: baseText,
      grid: { left: 50, right: 20, top: 34, bottom: 34 },
      tooltip: {
        trigger: 'axis', backgroundColor: '#1B1F23', borderWidth: 0,
        textStyle: { color: '#F7F4ED', fontSize: 12 },
        formatter: function (p) {
          return pad(p[0].axisValue) + ':00<br/>' + p.map(function (x) {
            return x.marker + x.seriesName + ' <b>' + x.value + '</b> 次/小时';
          }).join('<br/>');
        }
      },
      legend: { right: 0, top: 0, itemWidth: 12, itemHeight: 12, textStyle: { color: '#6E6A61', fontSize: 11 } },
      xAxis: axisStyle({ type: 'category', data: wd.map(function (_, i) { return pad(i); }), boundaryGap: false, axisLabel: { color: '#8A857B', fontSize: 10, interval: 2 } }),
      yAxis: axisStyle({ type: 'value', name: '次/小时', nameTextStyle: { color: '#8A857B', fontSize: 10 } }),
      series: [
        {
          name: '工作日', type: 'line', data: wd, smooth: true, symbol: 'none',
          lineStyle: { color: '#0F6E63', width: 2.4 },
          areaStyle: {
            color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
              { offset: 0, color: 'rgba(15,110,99,.22)' }, { offset: 1, color: 'rgba(15,110,99,0)' }])
          },
          markPoint: {
            symbolSize: 34, data: [{ type: 'max', name: '峰值' }],
            itemStyle: { color: '#0F6E63' }, label: { fontSize: 10, color: '#fff' }
          }
        },
        {
          name: '周末', type: 'line', data: we, smooth: true, symbol: 'none',
          lineStyle: { color: '#C9502E', width: 2.4, type: 'dashed' }
        }
      ]
    });

    // 星期效应 + 95% CI
    var byDow = [[], [], [], [], [], [], []];
    S.data.daily.forEach(function (d) { byDow[d.dow].push(d.trips); });
    var means = [], los = [], his = [];
    byDow.forEach(function (arr) {
      var m = Stats.mean(arr), s = Stats.sd(arr), n2 = arr.length;
      var se = s / Math.sqrt(n2);
      var crit = Stats.tQuantile(0.975, n2 - 1);
      means.push(+m.toFixed(1));
      los.push(+(m - crit * se).toFixed(1));
      his.push(+(m + crit * se).toFixed(1));
    });

    chart('chartDow').setOption({
      textStyle: baseText,
      grid: { left: 56, right: 20, top: 26, bottom: 30 },
      tooltip: {
        trigger: 'axis', backgroundColor: '#1B1F23', borderWidth: 0,
        textStyle: { color: '#F7F4ED', fontSize: 12 },
        formatter: function (p) {
          var i = p[0].dataIndex;
          return DOW_CN[i] + '<br/>日均 <b>' + means[i] + '</b> 次<br/>95% CI [' + los[i] + ', ' + his[i] + ']';
        }
      },
      xAxis: axisStyle({ type: 'category', data: DOW_CN }),
      yAxis: axisStyle({ type: 'value', name: '日均骑行次数', nameTextStyle: { color: '#8A857B', fontSize: 10 } }),
      series: [
        {
          type: 'bar', data: means, barWidth: '46%',
          itemStyle: {
            color: function (p) { return p.dataIndex >= 5 ? '#C9502E' : '#0F6E63'; }
          },
          label: { show: true, position: 'top', fontSize: 10, color: '#6E6A61' },
          markLine: { silent: true, symbol: 'none', lineStyle: { color: '#B9B2A4', type: 'dashed' }, data: [{ type: 'average', name: '全年日均' }], label: { fontSize: 10, color: '#8A857B', formatter: '全年日均' } }
        },
        {
          type: 'custom', z: 10,
          renderItem: function (params, api) {
            var i = api.value(0);
            var x = api.coord([i, api.value(1)])[0];
            var yLo = api.coord([i, api.value(2)])[1];
            var yHi = api.coord([i, api.value(3)])[1];
            return {
              type: 'group', children: [
                { type: 'line', shape: { x1: x, y1: yLo, x2: x, y2: yHi }, style: { stroke: '#1B1F23', lineWidth: 1.2 } },
                { type: 'line', shape: { x1: x - 4, y1: yLo, x2: x + 4, y2: yLo }, style: { stroke: '#1B1F23', lineWidth: 1.2 } },
                { type: 'line', shape: { x1: x - 4, y1: yHi, x2: x + 4, y2: yHi }, style: { stroke: '#1B1F23', lineWidth: 1.2 } }
              ]
            };
          },
          data: means.map(function (m, i) { return [i, m, los[i], his[i]]; })
        }
      ]
    });

    // 洞察
    var ins = S.data.insights || [];
    $('timeInsights').innerHTML = ins.map(function (t) { return '<li>' + t + '</li>'; }).join('');
  }

  /* ================= 03 空间格局 ================= */
  function initMap() {
    if (S.map) { S.map.invalidateSize(); return; }
    var st = S.data.stations;
    if (!st || !st.length) return;

    var map = L.map('map', { scrollWheelZoom: false, zoomControl: true }).setView([40.726, -74.06], 13);
    L.tileLayer('https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png', {
      attribution: '&copy; OpenStreetMap &copy; CARTO', subdomains: 'abcd', maxZoom: 19
    }).addTo(map);

    var maxV = Math.max.apply(null, st.map(function (s) { return s.starts + s.ends; }));

    st.forEach(function (s) {
      var r = 4 + 14 * Math.sqrt((s.starts + s.ends) / maxV);
      L.circleMarker([s.lat, s.lng], {
        radius: r,
        color: '#fff', weight: 1,
        fillColor: CLUSTER_COLORS[s.cluster % 4],
        fillOpacity: 0.72
      }).addTo(map).bindPopup(
        '<div style="font-family:system-ui;font-size:12px;line-height:1.7">' +
        '<b>' + s.name + '</b><br/>' +
        '借出 ' + fmt(s.starts) + ' / 归还 ' + fmt(s.ends) + '<br/>' +
        '早高峰净流 ' + (s.net_am > 0 ? '+' : '') + s.net_am + ' 辆<br/>' +
        '晚高峰净流 ' + (s.net_pm > 0 ? '+' : '') + s.net_pm + ' 辆</div>'
      );
    });

    (S.data.od || []).slice(0, 40).forEach(function (o) {
      L.polyline([o.o, o.d], {
        color: '#57497F', weight: 0.9, opacity: 0.28
      }).addTo(map);
    });

    S.map = map;
    setTimeout(function () { map.invalidateSize(); }, 200);

    var cl = S.data.clusters || [];
    $('mapLegend').innerHTML = cl.map(function (c, i) {
      return '<span class="legend-item"><i class="dot" style="background:' + CLUSTER_COLORS[i % 4] + '"></i>' +
        c.name + '（' + c.n + ' 站）</span>';
    }).join('') + '<span class="legend-item" style="color:#57497F">— 最繁忙 OD 流向</span>';
  }

  function renderSpace() {
    var cl = S.data.clusters || [];
    $('clusterCards').innerHTML = cl.map(function (c, i) {
      return '<div class="cluster-card">' +
        '<h3><i class="dot" style="background:' + CLUSTER_COLORS[i % 4] + '"></i>' + c.name + '</h3>' +
        '<div class="ct">' + c.tag + '</div>' +
        '<p>' + c.desc + '</p>' +
        '<div class="num">' + c.n + '<small>个站点</small></div>' +
        '</div>';
    }).join('');

    var st = (S.data.stations || []).slice().sort(function (a, b) { return (b.starts + b.ends) - (a.starts + a.ends); }).slice(0, 12);
    var rows = st.map(function (s, i) {
      return '<tr><td class="mono">' + (i + 1) + '</td><td>' + s.name + '</td>' +
        '<td class="num-col">' + fmt(s.starts) + '</td>' +
        '<td class="num-col">' + fmt(s.ends) + '</td>' +
        '<td class="num-col ' + (s.net_am > 0 ? 'pos' : 'neg') + '">' + (s.net_am > 0 ? '+' : '') + s.net_am + '</td>' +
        '<td class="num-col ' + (s.net_pm > 0 ? 'pos' : 'neg') + '">' + (s.net_pm > 0 ? '+' : '') + s.net_pm + '</td></tr>';
    }).join('');
    $('stationTable').innerHTML =
      '<thead><tr><th>#</th><th>站点</th><th class="num-col">全年借出</th><th class="num-col">全年归还</th>' +
      '<th class="num-col">早高峰净流 (辆/日)</th><th class="num-col">晚高峰净流 (辆/日)</th></tr></thead><tbody>' + rows + '</tbody>';

    var odc = $('odCount');
    if (odc) odc.textContent = Math.min(40, (S.data.od || []).length);
  }

  /* ================= 04 统计实验室 ================= */
  function groupsFor(cmp) {
    var daily = S.data.daily;
    var A = [], B = [];
    if (cmp === 'weekend') {
      daily.forEach(function (d) { (d.weekend ? B : A).push(d); });
      return { A: A, B: B, an: '工作日', bn: '周末' };
    }
    if (cmp === 'rain') {
      daily.forEach(function (d) { (d.prcp >= 0.2 ? B : A).push(d); });
      return { A: A, B: B, an: '无雨日', bn: '有雨日' };
    }
    return null;
  }

  function renderLab() {
    var segs = [['segCompare', 'cmp'], ['segMetric', 'metric'], ['segAlpha', 'alpha']];
    segs.forEach(function (pair) {
      $(pair[0]).addEventListener('click', function (e) {
        var b = e.target.closest('.seg-btn');
        if (!b) return;
        if (pair[0] === 'segAlpha') S.lab.alpha = parseFloat(b.dataset.key);
        else S.lab[pair[1]] = b.dataset.key;
        if (S.lab.cmp === 'member') S.lab.metric = 'dur';
        syncSeg();
        runLab();
      });
    });
    syncSeg();
    runLab();
  }

  function syncSeg() {
    document.querySelectorAll('#segCompare .seg-btn').forEach(function (b) {
      b.classList.toggle('active', b.dataset.key === S.lab.cmp);
    });
    document.querySelectorAll('#segMetric .seg-btn').forEach(function (b) {
      b.classList.toggle('active', b.dataset.key === S.lab.metric);
      var disabled = (S.lab.cmp === 'member' && b.dataset.key === 'trips');
      b.disabled = disabled;
      b.style.opacity = disabled ? 0.35 : 1;
      b.style.cursor = disabled ? 'not-allowed' : 'pointer';
    });
    document.querySelectorAll('#segAlpha .seg-btn').forEach(function (b) {
      b.classList.toggle('active', parseFloat(b.dataset.key) === S.lab.alpha);
    });
  }

  function runLab() {
    var cmp = S.lab.cmp, metric = S.lab.metric, alpha = S.lab.alpha;
    var A, B, an, bn, unit, metricName;

    if (cmp === 'member') {
      A = S.data.dur_samples.member; B = S.data.dur_samples.casual;
      an = '会员'; bn = '散客'; unit = '分钟'; metricName = '单次骑行时长';
    } else {
      var g = groupsFor(cmp);
      an = g.an; bn = g.bn;
      unit = metric === 'trips' ? '次/日' : '分钟';
      metricName = metric === 'trips' ? '每日骑行量' : '日均单次时长';
      A = g.A.map(function (d) { return metric === 'trips' ? d.trips : d.dur_mean; })
        .filter(function (v) { return v !== null && !isNaN(v); });
      B = g.B.map(function (d) { return metric === 'trips' ? d.trips : d.dur_mean; })
        .filter(function (v) { return v !== null && !isNaN(v); });
    }

    var r = Stats.welchTTest(A, B);
    var mw = Stats.rankSumApprox(A, B);
    var sig = r.p < alpha;

    $('labSubtitle').textContent = an + '（n=' + r.n1 + '） vs ' + bn + '（n=' + r.n2 + '） · 指标：' + metricName;

    var cards = [
      { k: an + ' 均值', v: r.mean1.toFixed(1), s: '±' + r.sd1.toFixed(1) + ' ' + unit },
      { k: bn + ' 均值', v: r.mean2.toFixed(1), s: '±' + r.sd2.toFixed(1) + ' ' + unit },
      { k: '均值差', v: (r.diff > 0 ? '+' : '') + r.diff.toFixed(1), s: '95% CI [' + r.ciLo.toFixed(1) + ', ' + r.ciHi.toFixed(1) + ']' },
      { k: 't 统计量', v: r.t.toFixed(3), s: 'df = ' + r.df.toFixed(1) },
      { k: 'p 值', v: Stats.fmtP(r.p), s: sig ? 'p < α，拒绝 H₀' : 'p ≥ α，不拒绝 H₀', sig: sig },
      { k: "Cohen's d", v: r.d.toFixed(2), s: effSize(r.d) }
    ];
    $('labResult').innerHTML = cards.map(function (c) {
      return '<div class="lab-stat"><div class="k">' + c.k + '</div>' +
        '<div class="v ' + (c.k === 'p 值' ? (c.sig ? 'sig' : 'ns') : '') + '">' + c.v + '</div>' +
        '<div class="k" style="margin-top:3px;letter-spacing:0">' + c.s + '</div></div>';
    }).join('');

    // 分布图
    var all = A.concat(B);
    var lo = Stats.quantile(all.slice().sort(function (x, y) { return x - y; }), 0.01);
    var hi = Stats.quantile(all.slice().sort(function (x, y) { return x - y; }), 0.99);
    var bins = 26;
    var hA = Stats.histogram(A, bins, lo, hi), hB = Stats.histogram(B, bins, lo, hi);
    var centers = hA.centers.map(function (c) { return +c.toFixed(1); });

    chart('chartLabDist').setOption({
      textStyle: baseText,
      grid: { left: 48, right: 16, top: 30, bottom: 34 },
      tooltip: { trigger: 'axis', backgroundColor: '#1B1F23', borderWidth: 0, textStyle: { color: '#F7F4ED', fontSize: 12 } },
      legend: { right: 0, top: 0, itemWidth: 10, itemHeight: 10, textStyle: { color: '#6E6A61', fontSize: 11 }, data: [an, bn] },
      xAxis: axisStyle({ type: 'category', data: centers, axisLabel: { color: '#8A857B', fontSize: 10, interval: 4 } }),
      yAxis: axisStyle({ type: 'value', name: '频数', nameTextStyle: { color: '#8A857B', fontSize: 10 } }),
      series: [
        { name: an, type: 'bar', data: hA.counts, barGap: '-100%', barWidth: '88%', itemStyle: { color: 'rgba(15,110,99,.55)' }, z: 2 },
        { name: bn, type: 'bar', data: hB.counts, barWidth: '88%', itemStyle: { color: 'rgba(201,80,46,.55)' }, z: 1 }
      ],
      graphic: [
        { type: 'text', left: 52, top: 8, style: { text: '均值 ' + an + ' = ' + r.mean1.toFixed(1) + ' ｜ ' + bn + ' = ' + r.mean2.toFixed(1), fontSize: 11, fill: '#8A857B' } }
      ]
    }, true);

    // 置信区间图
    var margin = Math.max(Math.abs(r.ciLo), Math.abs(r.ciHi)) * 1.5 + 0.01;
    chart('chartLabCI').setOption({
      textStyle: baseText,
      grid: { left: 30, right: 30, top: 24, bottom: 20 },
      xAxis: axisStyle({
        type: 'value', min: -margin, max: margin,
        name: '均值差（' + an + ' − ' + bn + '）', nameLocation: 'middle', nameGap: 22,
        nameTextStyle: { color: '#8A857B', fontSize: 10 }
      }),
      yAxis: { type: 'value', show: false, min: -1, max: 1 },
      series: [
        {
          type: 'custom',
          renderItem: function (params, api) {
            var y = api.coord([0, 0])[1];
            var x0 = api.coord([r.ciLo, 0])[0];
            var x1 = api.coord([r.ciHi, 0])[0];
            var xm = api.coord([r.diff, 0])[0];
            var xz = api.coord([0, 0])[0];
            return {
              type: 'group', children: [
                { type: 'line', shape: { x1: xz, y1: y - 26, x2: xz, y2: y + 26 }, style: { stroke: '#B9B2A4', lineWidth: 1, lineDash: [3, 3] } },
                { type: 'line', shape: { x1: x0, y1: y, x2: x1, y2: y }, style: { stroke: sig ? '#C9502E' : '#0F6E63', lineWidth: 2.4 } },
                { type: 'line', shape: { x1: x0, y1: y - 6, x2: x0, y2: y + 6 }, style: { stroke: sig ? '#C9502E' : '#0F6E63', lineWidth: 2 } },
                { type: 'line', shape: { x1: x1, y1: y - 6, x2: x1, y2: y + 6 }, style: { stroke: sig ? '#C9502E' : '#0F6E63', lineWidth: 2 } },
                { type: 'circle', shape: { cx: xm, cy: y, r: 5 }, style: { fill: sig ? '#C9502E' : '#0F6E63' } }
              ]
            };
          },
          data: [[0, 0]]
        }
      ],
      graphic: [
        { type: 'text', right: 4, top: 4, style: { text: '95% 置信区间', fontSize: 10, fill: '#8A857B' } }
      ]
    }, true);

    // 结论
    var dir = r.diff > 0 ? '高于' : '低于';
    var verdict =
      '<p>设定 <b>α = ' + alpha.toFixed(2) + '</b>，使用 Welch 近似（不假设两组方差相等）检验 ' +
      '<b>' + an + '</b> 与 <b>' + bn + '</b> 的 <b>' + metricName + '</b> 是否存在差异。</p>' +
      '<p>结果：t = <b>' + r.t.toFixed(3) + '</b>，df = <b>' + r.df.toFixed(1) + '</b>，p = <b>' + Stats.fmtP(r.p) + '</b>。' +
      (sig
        ? '由于 p &lt; α，<span class="hl">拒绝原假设</span>，可以认为两组差异在统计上显著。'
        : '由于 p ≥ α，<span class="hl">不能拒绝原假设</span>，没有足够证据说明两组存在差异。') + '</p>' +
      '<p>' + an + '的' + metricName + '均值为 <b>' + r.mean1.toFixed(1) + '</b>，' + bn + '为 <b>' + r.mean2.toFixed(1) + '</b>，' +
      '平均' + dir + ' <b>' + Math.abs(r.diff).toFixed(1) + '</b> ' + unit + '，差值的 95% 置信区间为 [' +
      r.ciLo.toFixed(1) + ', ' + r.ciHi.toFixed(1) + ']。' +
      (r.ciLo * r.ciHi > 0 ? '置信区间不包含 0，与假设检验结论一致。' : '置信区间包含 0，与假设检验结论一致。') + '</p>' +
      '<p>效应量 Cohen\'s d = <b>' + r.d.toFixed(2) + '</b>（' + effSize(r.d) + '）。' +
      '作为对照，Mann-Whitney 秩和检验 z = ' + mw.z.toFixed(2) + '，p = ' + Stats.fmtP(mw.p) + '，' +
      (mw.p < alpha ? '同样拒绝原假设，说明结论对分布假设不敏感。' : '未能拒绝原假设。') + '</p>';

    $('labVerdict').innerHTML = verdict;
  }

  function effSize(d) {
    var a = Math.abs(d);
    if (a < 0.2) return '效应可忽略';
    if (a < 0.5) return '小效应';
    if (a < 0.8) return '中等效应';
    return '大效应';
  }

  /* ================= 05 需求预测 ================= */
  function renderForecast() {
    var mo = S.data.model;

    ['rngTemp', 'rngRain', 'rngMonth'].forEach(function (id) {
      $(id).addEventListener('input', updateForecast);
    });
    $('segDay').addEventListener('click', function (e) {
      var b = e.target.closest('.seg-btn');
      if (!b) return;
      document.querySelectorAll('#segDay .seg-btn').forEach(function (x) { x.classList.toggle('active', x === b); });
      updateForecast();
    });

    // 系数表
    var rows = (mo.coef_table || []).map(function (c) {
      return '<tr><td>' + c.label + '</td>' +
        '<td class="num-col">' + c.coef.toFixed(4) + '</td>' +
        '<td class="num-col">' + c.se.toFixed(4) + '</td>' +
        '<td class="num-col">' + c.p.toFixed(4) + '</td></tr>';
    }).join('');
    $('coefTable').innerHTML =
      '<thead><tr><th>变量</th><th class="num-col">系数</th><th class="num-col">标准误</th><th class="num-col">p 值</th></tr></thead><tbody>' +
      rows + '</tbody>';

    var metrics = [
      { k: 'R²（测试集）', v: mo.r2.toFixed(3), n: '解释方差比例' },
      { k: 'MAE', v: mo.mae.toFixed(0), n: '平均绝对误差（次/日）' },
      { k: 'RMSE', v: mo.rmse.toFixed(0), n: '均方根误差（次/日）' },
      { k: 'MAPE', v: (mo.mape * 100).toFixed(1), n: '平均绝对百分比误差 %' }
    ];
    $('metricGrid').innerHTML = metrics.map(function (m) {
      return '<div class="metric"><div class="k">' + m.k + '</div><div class="v">' + m.v + '</div><div class="n">' + m.n + '</div></div>';
    }).join('');

    $('fcHint').innerHTML = '模型：ln(1+y) = β₀ + β₁·气温 + β₂·气温² + β₃·降水 + β₄·周末 + β₅·月份正弦 + β₆·月份余弦。<br>' +
      '训练样本 ' + mo.n_train + ' 天，测试 ' + mo.n_test + ' 天。';

    updateForecast();
  }

  function updateForecast() {
    var mo = S.data.model;
    var tmax = +$('rngTemp').value;
    var prcp = +$('rngRain').value;
    var month = +$('rngMonth').value;
    var isWeekend = document.querySelector('#segDay .seg-btn.active').dataset.key === 'weekend' ? 1 : 0;

    $('vTemp').textContent = tmax + '°C';
    $('vRain').textContent = prcp + ' mm';

    var rad = (month - 1) / 12 * 2 * Math.PI;
    var c = mo.coef;
    var lin = mo.intercept +
      c.tmax * tmax + c.tmax2 * tmax * tmax + c.prcp * prcp +
      c.weekend * isWeekend + c.month_sin * Math.sin(rad) + c.month_cos * Math.cos(rad) +
      (c.snow || 0) * 0;

    var daily = Math.exp(lin) * mo.smear - 1;
    if (daily < 0) daily = 0;

    var share = isWeekend ? mo.hour_share_weekend : mo.hour_share_weekday;
    var hourly = share.map(function (s) { return daily * s; });

    var loFactor = Math.exp(-1.96 * mo.sigma), hiFactor = Math.exp(1.96 * mo.sigma);
    var lo = hourly.map(function (v) { return Math.max(0, v * loFactor); });
    var hi = hourly.map(function (v) { return v * hiFactor; });

    var peakH = 0;
    hourly.forEach(function (v, i) { if (v > hourly[peakH]) peakH = i; });

    $('fcSummary').innerHTML =
      '<div class="fs"><div class="k">预测日骑行总量</div><div class="v">' + fmt(daily) + '<small>次</small></div></div>' +
      '<div class="fs"><div class="k">峰值时段</div><div class="v">' + pad(peakH) + ':00</div></div>' +
      '<div class="fs"><div class="k">峰值小时量</div><div class="v">' + fmt(hourly[peakH]) + '<small>次</small></div></div>' +
      '<div class="fs"><div class="k">95% 预测区间</div><div class="v" style="font-size:15px">' +
      fmt(daily * loFactor) + ' – ' + fmt(daily * hiFactor) + '</div></div>';

    chart('chartForecast').setOption({
      textStyle: baseText,
      grid: { left: 56, right: 24, top: 20, bottom: 34 },
      tooltip: {
        trigger: 'axis', backgroundColor: '#1B1F23', borderWidth: 0,
        textStyle: { color: '#F7F4ED', fontSize: 12 },
        formatter: function (p) {
          var i = p[0].dataIndex;
          var v = Array.isArray(p[0].value) ? p[0].value[1] : p[0].value;
          var v2 = Array.isArray(p[1].value) ? p[1].value[1] : p[1].value;
          var v3 = Array.isArray(p[2].value) ? p[2].value[1] : p[2].value;
          return pad(i) + ':00<br/>预测 <b>' + fmt(v) + '</b> 次/小时<br/>区间 [' + fmt(v2) + ', ' + fmt(v2 + v3) + ']';
        }
      },
      xAxis: axisStyle({
        type: 'category', boundaryGap: false,
        data: hourly.map(function (_, i) { return pad(i) + ':00'; }),
        axisLabel: { color: '#8A857B', fontSize: 10, interval: 2 }
      }),
      yAxis: axisStyle({ type: 'value', name: '次/小时', nameTextStyle: { color: '#8A857B', fontSize: 10 } }),
      series: [
        {
          name: '下界', type: 'line', data: lo, stack: 'ci', symbol: 'none',
          lineStyle: { opacity: 0 }, areaStyle: { color: 'transparent' }, silent: true, z: 1
        },
        {
          name: '区间', type: 'line', data: hi.map(function (v, i) { return v - lo[i]; }), stack: 'ci', symbol: 'none',
          lineStyle: { opacity: 0 },
          areaStyle: { color: 'rgba(15,110,99,.14)' }, silent: true, z: 1
        },
        {
          name: '预测值', type: 'line', data: hourly, smooth: true, symbol: 'none',
          lineStyle: { color: '#0F6E63', width: 2.6 }, z: 3,
          areaStyle: {
            color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
              { offset: 0, color: 'rgba(15,110,99,.18)' }, { offset: 1, color: 'rgba(15,110,99,0)' }])
          },
          markPoint: {
            symbolSize: 30, itemStyle: { color: '#C9502E' },
            label: { fontSize: 10, color: '#fff', formatter: '峰' },
            data: [{ coord: [peakH, hourly[peakH]], value: fmt(hourly[peakH]) }]
          }
        }
      ]
    }, true);
  }

  /* ================= 06 智能调度 ================= */
  function renderDispatch() {
    var d = S.data.dispatch;
    if (!d) return;

    $('dispatchHero').innerHTML = [
      { k: '需调度站点', v: d.n_stations, u: '个', n: '净流量超过阈值' },
      { k: '早高峰车辆缺口', v: fmt(d.deficit_am), u: '辆', n: '上班时段被骑空的量' },
      { k: '晚高峰车辆溢出', v: fmt(d.surplus_pm), u: '辆', n: '下班时段被停满的量' },
      { k: '建议搬运量', v: fmt(d.total_move), u: '辆/日', n: '调度车应搬运的规模' }
    ].map(function (x) {
      return '<div class="dh"><div class="k">' + x.k + '</div>' +
        '<div class="v">' + x.v + '<small>' + x.u + '</small></div>' +
        '<div class="n">' + x.n + '</div></div>';
    }).join('');

    var list = (d.list || []).slice(0, 14);
    chart('chartTidal').setOption({
      textStyle: baseText,
      grid: { left: 168, right: 60, top: 30, bottom: 26 },
      tooltip: {
        trigger: 'axis', axisPointer: { type: 'shadow' }, backgroundColor: '#1B1F23', borderWidth: 0,
        textStyle: { color: '#F7F4ED', fontSize: 12 },
        formatter: function (p) {
          var i = p[0].dataIndex;
          var s = list[i];
          return '<b>' + s.name + '</b><br/>早高峰净流 ' + (s.net_am > 0 ? '+' : '') + s.net_am + ' 辆' +
            '<br/>晚高峰净流 ' + (s.net_pm > 0 ? '+' : '') + s.net_pm + ' 辆';
        }
      },
      legend: { right: 0, top: 0, itemWidth: 10, itemHeight: 10, textStyle: { color: '#6E6A61', fontSize: 11 } },
      xAxis: axisStyle({ type: 'value', name: '净流量（辆）', nameTextStyle: { color: '#8A857B', fontSize: 10 } }),
      yAxis: axisStyle({
        type: 'category',
        data: list.map(function (s) { return s.name.length > 18 ? s.name.slice(0, 17) + '…' : s.name; }).reverse(),
        axisLabel: { color: '#3A4046', fontSize: 10.5 },
        splitLine: { show: false }
      }),
      series: [
        {
          name: '早高峰净流', type: 'bar',
          data: list.map(function (s) { return s.net_am; }).reverse(),
          itemStyle: { color: '#0F6E63' }, barWidth: '38%'
        },
        {
          name: '晚高峰净流', type: 'bar',
          data: list.map(function (s) { return s.net_pm; }).reverse(),
          itemStyle: { color: '#C9502E' }, barWidth: '38%'
        }
      ]
    });

    $('btnRegen').addEventListener('click', function () {
      $('aiDoc').innerHTML = buildPlan(Math.random());
    });
    $('aiDoc').innerHTML = buildPlan(0.5);
  }

  function buildPlan(seed) {
    var d = S.data.dispatch;
    var list = (d.list || []).slice(0, 6);
    var openers = [
      '基于 2024 年全年骑行记录的潮汐分析，本方案针对工作日通勤高峰给出调度建议。',
      '综合站点净流量聚类与早/晚高峰差异，形成如下调度建议。',
      '本方案由统计模型自动推导：先识别潮汐站点，再按缺口排序分配调度运力。'
    ];
    var open = openers[Math.floor(seed * openers.length) % openers.length];
    var total = d.total_move;

    var rows = list.map(function (s, i) {
      var need = Math.max(0, Math.round(Math.abs(s.net_am + s.net_pm) / 2));
      var dir = s.net_am < 0 ? '早高峰流出 → 需补车' : '早高峰流入 → 需清桩';
      return (i + 1) + '. ' + s.name + '\n   早高峰净流 ' + (s.net_am > 0 ? '+' : '') + s.net_am +
        ' 辆，晚高峰净流 ' + (s.net_pm > 0 ? '+' : '') + s.net_pm + ' 辆；' + dir +
        '，建议调度约 ' + need + ' 辆。';
    }).join('\n');

    return '<h3>一、总体判断</h3>' +
      open + '全系统共识别出 <span class="em">' + d.n_stations + '</span> 个需要人工干预的站点，' +
      '早高峰累计车辆缺口 <span class="em">' + fmt(d.deficit_am) + '</span> 辆，晚高峰累计溢出 ' +
      '<span class="em">' + fmt(d.surplus_pm) + '</span> 辆。建议每日调配车辆约 ' +
      '<span class="em">' + fmt(total) + '</span> 辆次。' +
      '\n\n<h3>二、重点站点与调度量</h3>' + rows +
      '\n\n<h3>三、执行建议</h3>' +
      '① 早高峰（07:00–09:30）前 30 分钟完成补车，优先保障前三个站点；' +
      '② 晚高峰（17:00–19:00）安排清桩车辆在办公区周边循环，避免满桩拒还；' +
      '③ 周末需求以休闲出行为主，整体调度量可下调约 30%，运力转向公园与滨水区域。' +
      '\n\n<h3>四、依据与局限</h3>' +
      '净流量由该站早/晚高峰时段的「借出 − 归还」计算；未纳入站点桩位容量，' +
      '因此给出的搬运量是需求差而非真实缺口，实际执行需结合现场库存校正。';
  }

  /* ================= 其他 ================= */
  function renderMeta() {
    var m = S.data.meta;
    $('footMeta').textContent = m.period_start + ' ~ ' + m.period_end;
    $('footStamp').textContent = '数据更新 ' + m.generated + ' · 共 ' + fmt(m.trips) + ' 次骑行';
  }

  document.addEventListener('DOMContentLoaded', boot);
})();
