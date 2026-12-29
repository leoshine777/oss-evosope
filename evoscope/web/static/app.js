/* OSS-EvoScope dashboard charts (ECharts 5). */
(function () {
  'use strict';

  const FONT = '"Microsoft YaHei", "PingFang SC", "Noto Sans CJK SC", sans-serif';
  const COLORS = ['#2563eb', '#0d9488', '#f59e0b', '#ef4444', '#8b5cf6', '#14b8a6', '#f97316', '#64748b'];
  const CATEGORY_NAMES = {
    feat: '新功能', fix: '缺陷修复', docs: '文档', test: '测试', refactor: '重构',
    perf: '性能', build: '构建', ci: '持续集成', chore: '杂务', style: '格式',
    revert: '回滚', other: '其他'
  };
  const GRADE_COLORS = { A: '#16a34a', B: '#2563eb', C: '#d97706', D: '#dc2626' };
  const charts = [];

  function init(id) {
    const el = document.getElementById(id);
    if (!el || !window.echarts) return null;
    const chart = window.echarts.init(el, null, { renderer: 'canvas' });
    charts.push(chart);
    return chart;
  }

  function baseGrid(extra) {
    return Object.assign({ left: 14, right: 18, top: 42, bottom: 12, containLabel: true }, extra || {});
  }

  function textStyle(size) {
    return { fontFamily: FONT, fontSize: size || 12, color: '#475569' };
  }

  function axisLabel(extra) {
    return Object.assign({ color: '#64748b', fontFamily: FONT, fontSize: 11 }, extra || {});
  }

  function tooltip(extra) {
    return Object.assign({
      backgroundColor: 'rgba(15,23,42,.94)',
      borderWidth: 0,
      textStyle: { color: '#e2e8f0', fontFamily: FONT, fontSize: 12 },
      extraCssText: 'border-radius:10px;padding:10px 12px;'
    }, extra || {});
  }

  function kfmt(value) {
    if (value >= 10000) return (value / 10000).toFixed(1) + '万';
    if (value >= 1000) return (value / 1000).toFixed(1) + 'k';
    return String(value);
  }

  function shortPath(path) {
    const parts = String(path).split('/');
    return parts.length > 2 ? '…/' + parts.slice(-2).join('/') : path;
  }

  function movingAverage(values, windowSize) {
    return values.map(function (_, index) {
      const start = Math.max(0, index - windowSize + 1);
      const slice = values.slice(start, index + 1);
      return +(slice.reduce(function (a, b) { return a + b; }, 0) / slice.length).toFixed(2);
    });
  }

  function renderOverview(id, cards) {
    const chart = init(id);
    if (!chart) return;
    const sorted = cards.slice().sort(function (a, b) { return a.health - b.health; });
    chart.setOption({
      animationDuration: 700,
      tooltip: tooltip({
        trigger: 'axis',
        axisPointer: { type: 'shadow' },
        formatter: function (params) {
          const item = sorted[params[0].dataIndex];
          return '<b>' + item.name + '</b><br/>健康度 ' + item.health + '（' + item.grade + ' 级）' +
            '<br/>提交 ' + item.commits + ' · 贡献者 ' + item.authors;
        }
      }),
      grid: baseGrid({ left: 10, right: 44, top: 20, bottom: 10 }),
      xAxis: {
        type: 'value', max: 100, splitLine: { lineStyle: { color: '#eef2f7' } },
        axisLabel: axisLabel()
      },
      yAxis: {
        type: 'category',
        data: sorted.map(function (c) { return c.name; }),
        axisLine: { show: false }, axisTick: { show: false },
        axisLabel: axisLabel({ color: '#334155', fontSize: 12 })
      },
      series: [{
        type: 'bar',
        data: sorted.map(function (c) {
          return { value: c.health, itemStyle: { color: GRADE_COLORS[c.grade] || '#2563eb', borderRadius: [0, 6, 6, 0] } };
        }),
        barWidth: 16,
        showBackground: true,
        backgroundStyle: { color: '#f1f5f9', borderRadius: 6 },
        label: {
          show: true, position: 'right', formatter: '{c}', color: '#334155',
          fontFamily: FONT, fontWeight: 700
        }
      }]
    });
  }

  function renderRepository(name) {
    fetch('/api/repo/' + encodeURIComponent(name))
      .then(function (response) {
        if (!response.ok) throw new Error('HTTP ' + response.status);
        return response.json();
      })
      .then(renderRepositoryData)
      .catch(function (error) {
        const target = document.getElementById('chart-activity');
        if (target) target.innerHTML = '<p style="padding:24px;color:#dc2626">数据加载失败：' + error.message + '</p>';
      });
  }

  function renderRepositoryData(repo) {
    renderActivity(repo);
    renderTypes(repo);
    renderLorenz(repo);
    renderHotspots(repo);
    renderRadar(repo);
    renderLanguage(repo);
  }

  function renderActivity(repo) {
    const chart = init('chart-activity');
    if (!chart) return;
    const monthly = repo.monthly || [];
    const months = monthly.map(function (m) { return m.month; });
    const commits = monthly.map(function (m) { return m.commits; });
    const fixRatio = monthly.map(function (m) {
      return m.commits ? +((m.fix_commits / m.commits) * 100).toFixed(1) : 0;
    });
    chart.setOption({
      animationDuration: 800,
      tooltip: tooltip({
        trigger: 'axis',
        formatter: function (params) {
          const index = params[0].dataIndex;
          const m = monthly[index];
          return '<b>' + m.month + '</b><br/>提交 ' + m.commits + ' 次<br/>贡献者 ' +
            m.authors + ' 人<br/>新增 ' + kfmt(m.insertions) + ' 行 / 删除 ' +
            kfmt(m.deletions) + ' 行<br/>修复占比 ' + fixRatio[index] + '%';
        }
      }),
      legend: {
        top: 0, right: 0, itemWidth: 10, itemHeight: 10,
        textStyle: textStyle(11), icon: 'roundRect'
      },
      grid: baseGrid(),
      xAxis: {
        type: 'category', data: months, boundaryGap: true,
        axisLine: { lineStyle: { color: '#e2e8f0' } }, axisTick: { show: false },
        axisLabel: axisLabel({ interval: Math.max(0, Math.floor(months.length / 10)) })
      },
      yAxis: [
        {
          type: 'value', splitLine: { lineStyle: { color: '#f1f5f9' } }, axisLabel: axisLabel()
        },
        {
          type: 'value', max: 100, splitLine: { show: false },
          axisLabel: axisLabel({ formatter: '{value}%' })
        }
      ],
      series: [
        {
          name: '月度提交', type: 'bar', data: commits, barMaxWidth: 14,
          itemStyle: { color: '#bfdbfe', borderRadius: [3, 3, 0, 0] }
        },
        {
          name: '6 月移动平均', type: 'line', data: movingAverage(commits, 6),
          smooth: true, symbol: 'none', lineStyle: { width: 2.2, color: '#2563eb' },
          itemStyle: { color: '#2563eb' }, z: 3
        },
        {
          name: '修复占比', type: 'line', yAxisIndex: 1, data: fixRatio,
          smooth: true, symbol: 'none', lineStyle: { width: 1.6, color: '#f59e0b', type: 'dashed' },
          itemStyle: { color: '#f59e0b' }
        }
      ]
    });
  }

  function renderTypes(repo) {
    const chart = init('chart-types');
    if (!chart) return;
    const counts = repo.quality.category_counts || {};
    const data = Object.keys(counts)
      .sort(function (a, b) { return counts[b] - counts[a]; })
      .map(function (key) { return { name: CATEGORY_NAMES[key] || key, value: counts[key] }; });
    chart.setOption({
      color: COLORS,
      tooltip: tooltip({ trigger: 'item', formatter: '{b}<br/>{c} 次（{d}%）' }),
      legend: {
        type: 'scroll', orient: 'vertical', right: 0, top: 'middle',
        itemWidth: 9, itemHeight: 9, itemGap: 7,
        textStyle: textStyle(10), pageTextStyle: textStyle(10)
      },
      series: [{
        type: 'pie', radius: ['38%', '62%'], center: ['34%', '50%'],
        avoidLabelOverlap: true,
        itemStyle: { borderColor: '#fff', borderWidth: 2 },
        label: { show: false },
        emphasis: { label: { show: true, fontSize: 12, fontWeight: 700, formatter: '{b}\n{d}%' } },
        data: data
      }]
    });
  }

  function renderLorenz(repo) {
    const chart = init('chart-lorenz');
    if (!chart) return;
    const points = repo.contributors.lorenz || [[0, 0], [1, 1]];
    chart.setOption({
      tooltip: tooltip({
        trigger: 'axis',
        formatter: function (params) {
          return '累计贡献者 ' + Math.round(params[0].value[0] * 100) + '%<br/>累计提交 ' +
            Math.round(params[0].value[1] * 100) + '%';
        }
      }),
      grid: baseGrid({ right: 36, top: 24 }),
      xAxis: {
        type: 'value', min: 0, max: 1,
        splitLine: { lineStyle: { color: '#f1f5f9' } },
        axisLabel: axisLabel({ formatter: function (v) { return Math.round(v * 100) + '%'; } })
      },
      yAxis: {
        type: 'value', min: 0, max: 1,
        splitLine: { lineStyle: { color: '#f1f5f9' } },
        axisLabel: axisLabel({ formatter: function (v) { return Math.round(v * 100) + '%'; } })
      },
      series: [
        {
          type: 'line', data: [[0, 0], [1, 1]], symbol: 'none',
          lineStyle: { color: '#cbd5e1', type: 'dashed', width: 1.4 }, silent: true
        },
        {
          type: 'line', data: points, smooth: true, symbol: 'none',
          areaStyle: { color: 'rgba(13,148,136,.12)' },
          lineStyle: { color: '#0d9488', width: 2.2 }, itemStyle: { color: '#0d9488' }
        }
      ]
    });
  }

  function renderHotspots(repo) {
    const chart = init('chart-hotspots');
    if (!chart) return;
    const files = (repo.churn.top_files || []).slice(0, 10).reverse();
    chart.setOption({
      tooltip: tooltip({
        trigger: 'axis', axisPointer: { type: 'shadow' },
        formatter: function (params) {
          const f = files[params[0].dataIndex];
          return '<b>' + f.path + '</b><br/>变更 ' + f.commits + ' 次<br/>新增 ' +
            kfmt(f.insertions) + ' 行 / 删除 ' + kfmt(f.deletions) + ' 行<br/>涉及 ' +
            f.authors + ' 位贡献者';
        }
      }),
      grid: baseGrid({ left: 10, right: 40, top: 16, bottom: 10 }),
      xAxis: {
        type: 'value', splitLine: { lineStyle: { color: '#f1f5f9' } }, axisLabel: axisLabel()
      },
      yAxis: {
        type: 'category', data: files.map(function (f) { return shortPath(f.path); }),
        axisLine: { show: false }, axisTick: { show: false },
        axisLabel: axisLabel({ fontSize: 11, color: '#334155' })
      },
      series: [{
        type: 'bar', data: files.map(function (f) { return f.commits; }),
        barWidth: 13, itemStyle: { color: '#0d9488', borderRadius: [0, 5, 5, 0] },
        label: { show: true, position: 'right', color: '#64748b', fontFamily: FONT, fontSize: 11 }
      }]
    });
  }

  function renderRadar(repo) {
    const chart = init('chart-radar');
    if (!chart) return;
    const dims = repo.health.dimensions || [];
    chart.setOption({
      tooltip: tooltip({ trigger: 'item' }),
      radar: {
        center: ['50%', '52%'], radius: '64%',
        indicator: dims.map(function (d) { return { name: d.name, max: 100 }; }),
        axisName: textStyle(11),
        splitLine: { lineStyle: { color: '#e2e8f0' } },
        splitArea: { areaStyle: { color: ['#fbfdff', '#f8fafc'] } },
        axisLine: { lineStyle: { color: '#e2e8f0' } }
      },
      series: [{
        type: 'radar',
        data: [{
          value: dims.map(function (d) { return d.score; }),
          name: '健康度',
          symbol: 'circle', symbolSize: 5,
          lineStyle: { color: '#2563eb', width: 2 },
          itemStyle: { color: '#2563eb' },
          areaStyle: { color: 'rgba(37,99,235,.18)' }
        }]
      }]
    });
  }

  function renderLanguage(repo) {
    const chart = init('chart-language');
    if (!chart) return;
    const languages = (repo.overview.languages || {}).languages || [];
    chart.setOption({
      color: COLORS,
      tooltip: tooltip({ trigger: 'item', formatter: '{b}<br/>{c} 个文件（{d}%）' }),
      legend: {
        orient: 'vertical', right: 0, top: 'middle', itemWidth: 9, itemHeight: 9,
        itemGap: 7, textStyle: textStyle(10), type: 'scroll', pageTextStyle: textStyle(10)
      },
      series: [{
        type: 'pie', radius: ['40%', '64%'], center: ['34%', '50%'],
        itemStyle: { borderColor: '#fff', borderWidth: 2 },
        label: { show: false },
        emphasis: { label: { show: true, fontSize: 12, formatter: '{b}\n{d}%' } },
        data: languages.map(function (l) { return { name: l.name, value: l.files }; })
      }]
    });
  }

  function renderCompare(id, rows) {
    const chart = init(id);
    if (!chart) return;
    const maxAuthors = Math.max.apply(null, rows.map(function (r) { return r.authors; }));
    chart.setOption({
      tooltip: tooltip({
        formatter: function (p) {
          const r = p.data.raw;
          return '<b>' + r.name + '</b><br/>提交 ' + r.commits + ' 次<br/>贡献者 ' + r.authors +
            ' 人<br/>巴士因子 ' + r.bus_factor + '<br/>健康度 ' + r.health + '（' + r.grade + ' 级）';
        }
      }),
      grid: baseGrid({ left: 24, right: 38, top: 34, bottom: 26 }),
      xAxis: {
        type: 'value',
        splitLine: { lineStyle: { color: '#f1f5f9' } },
        axisLabel: axisLabel({ formatter: function (v) { return kfmt(v); } })
      },
      yAxis: {
        type: 'value', min: 0, max: 100,
        splitLine: { lineStyle: { color: '#f1f5f9' } }, axisLabel: axisLabel()
      },
      series: [{
        type: 'scatter',
        data: rows.map(function (r) {
          return {
            value: [r.commits, r.health],
            raw: r,
            symbolSize: 14 + (r.authors / Math.max(1, maxAuthors)) * 26,
            itemStyle: { color: GRADE_COLORS[r.grade] || '#2563eb', opacity: .85, borderColor: '#fff', borderWidth: 2 }
          };
        }),
        label: {
          show: true, position: 'top', formatter: function (p) { return p.data.raw.name; },
          color: '#334155', fontFamily: FONT, fontSize: 12, fontWeight: 600
        },
        emphasis: { scale: 1.15 }
      }]
    });
  }

  let resizeTimer = null;
  window.addEventListener('resize', function () {
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(function () {
      charts.forEach(function (chart) { chart.resize(); });
    }, 120);
  });

  window.EvoScope = {
    renderOverview: renderOverview,
    renderRepository: renderRepository,
    renderCompare: renderCompare
  };
})();
