# -*- coding: utf-8 -*-
"""
make_figures.py — 用与网页完全一致的数据与配色，生成实验报告插图
用法: PYTHONPATH=../.pylibs python scripts/make_figures.py
"""
import os
import json
import io

import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import rcParams
import matplotlib.dates as mdates
import pandas as pd
from scipy import stats

rcParams['font.sans-serif'] = ['Microsoft YaHei', 'SimHei', 'DejaVu Sans']
rcParams['axes.unicode_minus'] = False
rcParams['font.size'] = 10
rcParams['axes.edgecolor'] = '#C9C2B4'
rcParams['axes.linewidth'] = 0.9

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(BASE, 'docs', 'fig')
os.makedirs(OUT, exist_ok=True)

TEAL, CORAL, GOLD, PLUM, SKY = '#0F6E63', '#C9502E', '#A8812A', '#57497F', '#2F6D96'
CL = [TEAL, CORAL, GOLD, PLUM]
DOW = ['周一', '周二', '周三', '周四', '周五', '周六', '周日']

d = json.load(io.open(os.path.join(BASE, 'data', 'site.json'), encoding='utf-8'))
daily = pd.DataFrame(d['daily'])
daily['date'] = pd.to_datetime(daily['d'])
daily['month'] = daily['date'].dt.month


def save(fig, name):
    p = os.path.join(OUT, name)
    fig.savefig(p, dpi=170, bbox_inches='tight', facecolor='white')
    plt.close(fig)
    print('  ', name, '%.0f KB' % (os.path.getsize(p) / 1024))


def style(ax):
    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)
    ax.grid(axis='y', color='#F0EBE1', lw=0.9)
    ax.set_axisbelow(True)


# ---------------- 1 月度 ----------------
fig, ax = plt.subplots(figsize=(8.2, 3.4))
m = d['monthly']
x = np.arange(len(m))
ax.bar(x, [v['trips'] for v in m], color=TEAL, width=0.62, label='月骑行总量')
ax.set_ylabel('月骑行总量（次）')
ax.set_xticks(x)
ax.set_xticklabels([v['m'][5:] + '月' for v in m], fontsize=9)
ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, p: '%.0fk' % (v / 1000)))
ax2 = ax.twinx()
ax2.plot(x, [v['avg_daily'] for v in m], color=CORAL, marker='o', ms=3.5, lw=1.8, label='日均骑行量')
ax2.set_ylabel('日均骑行量（次）', color=CORAL)
ax2.tick_params(axis='y', colors=CORAL)
ax2.spines['top'].set_visible(False)
style(ax)
h1, l1 = ax.get_legend_handles_labels()
h2, l2 = ax2.get_legend_handles_labels()
ax.legend(h1 + h2, l1 + l2, loc='upper left', frameon=False, fontsize=9)
ax.set_title('图 1  2024 年逐月骑行量（柱）与日均骑行量（线）', fontsize=11, loc='left', pad=10)
save(fig, 'fig1_monthly.png')

# ---------------- 2 热力图 ----------------
fig, axes = plt.subplots(2, 1, figsize=(8.4, 4.6), sharex=True)
heat = np.array(d['heat']['data'])
for i, dows in enumerate([[0, 1, 2, 3, 4], [5, 6]]):
    sub = np.mean([heat[k] for k in dows], axis=0).reshape(1, -1)
    im = axes[i].imshow(sub, aspect='auto', cmap='YlGnBu', interpolation='nearest')
    axes[i].set_yticks([])
    for h in range(24):
        v = sub[0, h]
        if v > 200:
            axes[i].text(h, 0, '%.0f' % v, ha='center', va='center', fontsize=6.5, color='white')
    axes[i].set_ylabel('工作日' if i == 0 else '周末', fontsize=10)
axes[1].set_xticks(range(24))
axes[1].set_xticklabels(['%02d' % h for h in range(24)], fontsize=8)
axes[1].set_xlabel('小时')
fig.colorbar(im, ax=axes, orientation='horizontal', fraction=0.05, pad=0.16,
             label='平均每小时骑行次数')
fig.suptitle('图 2  工作日与周末的 24 小时骑行节律', fontsize=11, x=0.02, ha='left')
save(fig, 'fig2_heat.png')

# ---------------- 3 序列分解 ----------------
trips = daily['trips'].values.astype(float)
n = len(trips)
trend = np.full(n, np.nan)
for i in range(3, n - 3):
    trend[i] = trips[i - 3:i + 4].mean()
dow = daily['dow'].values
s = np.zeros(7); c = np.zeros(7)
for i in range(n):
    if not np.isnan(trend[i]):
        s[dow[i]] += trips[i] - trend[i]
        c[dow[i]] += 1
seas_by = s / np.maximum(c, 1)
seas = seas_by[dow]
resid = trips - trend - seas

fig, axes = plt.subplots(3, 1, figsize=(8.4, 5.6), sharex=True)
axes[0].plot(daily['date'], trips, color='#B9B2A4', lw=0.7, label='观测值')
axes[0].plot(daily['date'], trend, color=TEAL, lw=1.8, label='趋势项（7 日移动平均）')
axes[0].legend(loc='upper left', frameon=False, fontsize=8.5, ncol=2)
axes[0].set_ylabel('每日骑行量')
axes[1].plot(daily['date'], seas, color=GOLD, lw=1.2)
axes[1].set_ylabel('季节项')
axes[2].plot(daily['date'], resid, color=CORAL, lw=0.8)
axes[2].axhline(0, color='#C9C2B4', lw=0.8, ls='--')
axes[2].set_ylabel('残差')
axes[2].xaxis.set_major_locator(mdates.MonthLocator())
axes[2].xaxis.set_major_formatter(
    matplotlib.ticker.FuncFormatter(lambda v, p: '%d月' % mdates.num2date(v).month))
for a in axes:
    style(a)
fig.suptitle('图 3  日骑行量序列的 趋势—季节—残差 分解', fontsize=11, x=0.02, ha='left')
fig.tight_layout(rect=[0, 0, 1, 0.96])
save(fig, 'fig3_decomp.png')

# ---------------- 4 站点聚类 ----------------
fig, ax = plt.subplots(figsize=(6.4, 4.4))
st = pd.DataFrame(d['stations'])
for i in range(4):
    sub = st[st['cluster'] == i]
    ax.scatter(sub['net_am'], sub['net_pm'], s=np.sqrt(sub['starts'] + sub['ends']) * 1.1,
               color=CL[i], alpha=0.75, edgecolors='white', linewidths=0.6,
               label=d['clusters'][i]['name'] + '（%d）' % len(sub))
ax.axhline(0, color='#C9C2B4', lw=0.8, ls='--')
ax.axvline(0, color='#C9C2B4', lw=0.8, ls='--')
ax.set_xlabel('早高峰净流入（辆/日）')
ax.set_ylabel('晚高峰净流入（辆/日）')
ax.legend(frameon=False, fontsize=8.5, loc='upper right')
style(ax)
ax.grid(axis='x', color='#F0EBE1', lw=0.9)
ax.set_title('图 4  站点潮汐类型：K-means 聚类（k=4）', fontsize=11, loc='left', pad=10)
save(fig, 'fig4_cluster.png')

# ---------------- 5 假设检验 ----------------
wk = daily[daily['weekend'] == 0]['trips'].values
we = daily[daily['weekend'] == 1]['trips'].values
r = stats.ttest_ind(wk, we, equal_var=False)

fig, ax = plt.subplots(figsize=(6.6, 3.4))
bins = np.linspace(min(wk.min(), we.min()), max(wk.max(), we.max()), 26)
ax.hist(wk, bins=bins, color=TEAL, alpha=0.55, label='工作日 (n=%d)' % len(wk))
ax.hist(we, bins=bins, color=CORAL, alpha=0.55, label='周末 (n=%d)' % len(we))
ax.axvline(wk.mean(), color=TEAL, lw=1.6, ls='--')
ax.axvline(we.mean(), color=CORAL, lw=1.6, ls='--')
ax.set_xlabel('每日骑行量（次）')
ax.set_ylabel('天数')
ax.legend(frameon=False, fontsize=9)
style(ax)
ax.set_title('图 5  工作日与周末每日骑行量分布（Welch t = %.2f, p = %.2g）'
             % (r.statistic, r.pvalue), fontsize=10.5, loc='left', pad=10)
save(fig, 'fig5_ttest.png')

# ---------------- 6 预测曲线 ----------------
mo = d['model']
c = mo['coef']


def predict(tmax, prcp, month, weekend):
    rad = (month - 1) / 12 * 2 * np.pi
    lin = mo['intercept'] + c['tmax'] * tmax + c['tmax2'] * tmax ** 2 + c['prcp'] * prcp + \
        c['weekend'] * weekend + c['month_sin'] * np.sin(rad) + c['month_cos'] * np.cos(rad)
    return np.exp(lin) * mo['smear'] - 1


fig, ax = plt.subplots(figsize=(7.4, 3.4))
hours = np.arange(24)
scen = [(28, 0, 7, 0, TEAL, '工作日 · 28°C · 无雨'),
        (28, 0, 7, 1, GOLD, '周末 · 28°C · 无雨'),
        (12, 6, 7, 0, SKY, '工作日 · 12°C · 6mm 降水')]
for k, (tmax, prcp, month, wknd, color, lab) in enumerate(scen):
    daily_pred = predict(tmax, prcp, month, wknd)
    share = np.array(mo['hour_share_weekend'] if wknd else mo['hour_share_weekday'])
    y = daily_pred * share
    if k == 0:
        lo, hi = y * np.exp(-1.96 * mo['sigma']), y * np.exp(1.96 * mo['sigma'])
        ax.fill_between(hours, lo, hi, color=color, alpha=0.13, lw=0,
                        label='95% 预测区间')
    ax.plot(hours, y, color=color, lw=1.8, label='%s（日总量 %.0f）' % (lab, daily_pred))
ax.set_xticks(range(0, 24, 2))
ax.set_xticklabels(['%02d' % h for h in range(0, 24, 2)])
ax.set_xlabel('小时')
ax.set_ylabel('预测骑行次数（次/小时）')
ax.legend(frameon=False, fontsize=8.5)
style(ax)
ax.set_title('图 6  三种情景下的 24 小时需求预测（阴影为 95% 预测区间）', fontsize=10.5, loc='left', pad=10)
save(fig, 'fig6_forecast.png')

# ---------------- 7 回归诊断 ----------------
d2 = daily.dropna(subset=['tmax']).copy()
y = np.log1p(d2['trips'].values)
rad = (d2['month'].values - 1) / 12 * 2 * np.pi
X = np.column_stack([np.ones(len(d2)), d2['tmax'].values, d2['tmax'].values ** 2,
                     d2['prcp'].values, d2['weekend'].values, np.sin(rad), np.cos(rad)])
beta, *_ = np.linalg.lstsq(X, y, rcond=None)
fit = X.dot(beta)
res = y - fit
sigma = np.sqrt((res ** 2).sum() / (len(y) - X.shape[1]))

fig, axes = plt.subplots(1, 2, figsize=(8.2, 3.4))
axes[0].scatter(fit, res, s=6, color=SKY, alpha=0.5)
axes[0].axhline(0, color=CORAL, lw=1.2)
axes[0].set_xlabel('拟合值 ln(1+骑行量)')
axes[0].set_ylabel('残差')
style(axes[0])
axes[0].set_title('(a) 残差 — 拟合值', fontsize=10, loc='left')

(osm, osr), (slope, inter, rr) = stats.probplot(res / sigma, dist='norm')
axes[1].scatter(osm, osr, s=6, color=PLUM, alpha=0.55)
axes[1].plot(osm, slope * osm + inter, color=CORAL, lw=1.2)
axes[1].set_xlabel('理论分位数')
axes[1].set_ylabel('样本分位数')
style(axes[1])
axes[1].set_title('(b) 残差 Q-Q 图（R\2\$=%.3f）' % rr ** 2, fontsize=10, loc='left')
fig.suptitle('图 7  对数线性回归的残差诊断', fontsize=11, x=0.02, ha='left')
fig.tight_layout(rect=[0, 0, 1, 0.94])
save(fig, 'fig7_diag.png')

# ---------------- 8 调度 ------------
dl = pd.DataFrame(d['dispatch']['list']).head(10).iloc[::-1]
fig, ax = plt.subplots(figsize=(7.2, 3.8))
yy = np.arange(len(dl))
ax.barh(yy - 0.2, dl['net_am'], height=0.38, color=TEAL, label='早高峰净流')
ax.barh(yy + 0.2, dl['net_pm'], height=0.38, color=CORAL, label='晚高峰净流')
ax.set_yticks(yy)
ax.set_yticklabels([s if len(s) < 28 else s[:27] + '…' for s in dl['name']], fontsize=8)
ax.axvline(0, color='#8A857B', lw=0.9)
ax.set_xlabel('净流入（辆/日）')
ax.legend(frameon=False, fontsize=8.5, loc='lower right')
style(ax)
ax.grid(axis='x', color='#F0EBE1', lw=0.9)
ax.set_title('图 8  潮汐最严重的 10 个站点的早晚高峰净流', fontsize=11, loc='left', pad=10)
save(fig, 'fig8_dispatch.png')

print('done')
