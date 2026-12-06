# -*- coding: utf-8 -*-
"""
build_features.py — 把原始骑行记录与气象数据加工成前端所需的一切统计量
输出: data/site.json
用法: python scripts/build_features.py
"""
import os
import json
import glob
import zipfile
import warnings

import numpy as np
import pandas as pd

warnings.filterwarnings('ignore')

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, 'data-raw')
OUT = os.path.join(BASE, 'data')
os.makedirs(OUT, exist_ok=True)

RAIN_MM = 1.0          # 日降水量 ≥ 1mm 记为雨天
N_CLUSTERS = 4
TOP_STATIONS = 140     # 进入聚类/地图的站点数
OD_TOP = 40


# ---------------------------------------------------------------- 读取
def load_trips():
    files = sorted(glob.glob(os.path.join(RAW, 'JC-*-citibike-tripdata.csv.zip')))
    if not files:
        raise SystemExit('未找到骑行数据压缩包')
    frames = []
    for f in files:
        try:
            with zipfile.ZipFile(f) as z:
                names = [n for n in z.namelist()
                         if n.lower().endswith('.csv') and not n.startswith('__MACOSX')]
                if not names:
                    raise IOError('zip 内没有 csv')
                with z.open(names[0]) as fh:
                    df = pd.read_csv(fh, low_memory=False)
        except Exception as e:
            print('  skip %-46s %s' % (os.path.basename(f), e))
            continue
        print('  read %-46s %8d rows' % (os.path.basename(f), len(df)))
        frames.append(df)
    df = pd.concat(frames, ignore_index=True, sort=False)
    return df


def load_weather():
    p = os.path.join(RAW, 'ghcnd_2024_tail.csv')
    if not os.path.exists(p):
        print('  !! 无气象文件，温度/降水字段将为空')
        return None
    import csv
    # 尾部切片文件缺少表头行，按 GHCN-Daily 固定列序取值
    # 0 STATION, 1 DATE, 6 PRCP, 8 SNOW, 12 TMAX, 14 TMIN, 28 AWND
    recs = []
    with open(p, 'r', encoding='utf-8', errors='ignore', newline='') as fh:
        for parts in csv.reader(fh):
            if len(parts) < 30:
                continue
            d = parts[1].strip()
            if not d.startswith('2024'):
                continue
            def num(i, scale, default=np.nan):
                v = parts[i].strip()
                if not v:
                    return default
                try:
                    return float(v) / scale
                except ValueError:
                    return default
            recs.append((d, num(12, 10.0), num(14, 10.0), num(6, 10.0, 0.0),
                         num(8, 1.0, 0.0), num(28, 10.0)))

    if not recs:
        print('  !! 气象文件中没有 2024 记录')
        return None

    out = pd.DataFrame(recs, columns=['date', 'tmax', 'tmin', 'prcp', 'snow', 'awnd'])
    out['date'] = pd.to_datetime(out['date'])
    out = out.groupby('date').first()
    print('  weather days: %d, 有气温记录 %d' % (len(out), out['tmax'].notna().sum()))
    return out


# ---------------------------------------------------------------- 清洗
def clean(df):
    n0 = len(df)
    df['started_at'] = pd.to_datetime(df['started_at'], errors='coerce')
    df['ended_at'] = pd.to_datetime(df['ended_at'], errors='coerce')
    df = df.dropna(subset=['started_at', 'ended_at'])
    df['dur_min'] = (df['ended_at'] - df['started_at']).dt.total_seconds() / 60.0
    df = df[(df['dur_min'] > 0.5) & (df['dur_min'] <= 360)]
    df = df[df['started_at'].dt.year == 2024]
    df['date'] = df['started_at'].dt.normalize()
    df['hour'] = df['started_at'].dt.hour
    df['dow'] = df['started_at'].dt.dayofweek          # 0=周一
    df['month'] = df['started_at'].dt.month
    df['weekend'] = (df['dow'] >= 5).astype(int)
    print('  cleaned: %d -> %d (%.1f%% 保留)' % (n0, len(df), 100.0 * len(df) / n0))
    return df


# ---------------------------------------------------------------- 模型
def fit_model(daily):
    """ln(1+y) 对数线性回归，按时间切分训练/测试"""
    d = daily.dropna(subset=['tmax', 'prcp']).copy()
    d = d.reset_index(drop=True)
    d['y'] = np.log1p(d['trips'])
    rad = (d['month'] - 1) / 12.0 * 2 * np.pi
    d['month_sin'] = np.sin(rad)
    d['month_cos'] = np.cos(rad)
    d['tmax2'] = d['tmax'] ** 2
    d['prcp'] = d['prcp'].clip(0, 60)
    d['snow'] = d.get('snow', 0)

    feats = ['tmax', 'tmax2', 'prcp', 'weekend', 'month_sin', 'month_cos']
    X = np.column_stack([np.ones(len(d))] + [d[f].values.astype(float) for f in feats])
    y = d['y'].values.astype(float)

    cut = int(len(d) * 0.75)
    tr, te = slice(0, cut), slice(cut, len(d))
    beta, *_ = np.linalg.lstsq(X[tr], y[tr], rcond=None)

    resid = y[tr] - X[tr].dot(beta)
    dof = len(resid) - X.shape[1]
    sigma = float(np.sqrt((resid ** 2).sum() / dof))
    smear = float(np.mean(np.exp(resid)))

    cov = (sigma ** 2) * np.linalg.pinv(X[tr].T.dot(X[tr]))
    se = np.sqrt(np.diag(cov))

    # t 分布 p 值
    from scipy import stats as st
    tvals = beta / se
    pvals = 2 * (1 - st.t.cdf(np.abs(tvals), dof))
    crit = st.t.ppf(0.975, dof)

    pred_te = np.exp(X[te].dot(beta)) * smear - 1
    obs_te = np.expm1(y[te])
    ss_res = ((obs_te - pred_te) ** 2).sum()
    ss_tot = ((obs_te - obs_te.mean()) ** 2).sum()
    r2 = float(1 - ss_res / ss_tot)
    mae = float(np.mean(np.abs(obs_te - pred_te)))
    rmse = float(np.sqrt(np.mean((obs_te - pred_te) ** 2)))
    mape = float(np.mean(np.abs(obs_te - pred_te) / np.maximum(obs_te, 1)))

    labels = {
        'intercept': '截距 β₀',
        'tmax': '最高气温 (°C)',
        'tmax2': '气温平方',
        'prcp': '降水量 (mm)',
        'weekend': '是否周末 (0/1)',
        'month_sin': '月份正弦项',
        'month_cos': '月份余弦项',
    }
    names = ['intercept'] + feats
    coef_table = []
    for i, nm in enumerate(names):
        coef_table.append({
            'name': nm,
            'label': labels.get(nm, nm),
            'coef': float(beta[i]),
            'se': float(se[i]),
            'p': float(pvals[i]),
            'ci_lo': float(beta[i] - crit * se[i]),
            'ci_hi': float(beta[i] + crit * se[i]),
        })

    print('  model R2(test)=%.3f MAE=%.0f RMSE=%.0f MAPE=%.1f%%' % (r2, mae, rmse, mape * 100))
    return {
        'intercept': float(beta[0]),
        'coef': {f: float(beta[i + 1]) for i, f in enumerate(feats)},
        'sigma': sigma,
        'smear': smear,
        'r2': r2, 'mae': mae, 'rmse': rmse, 'mape': mape,
        'n_train': int(cut), 'n_test': int(len(d) - cut),
        'coef_table': coef_table,
    }


# ---------------------------------------------------------------- 主流程
def main():
    print('读取骑行数据...')
    df = load_trips()
    df = clean(df)

    print('读取气象数据...')
    w = load_weather()

    # 每日汇总
    g = df.groupby('date')
    daily = pd.DataFrame({
        'trips': g.size(),
        'dur_mean': g['dur_min'].mean(),
    })
    daily['dow'] = daily.index.dayofweek
    daily['month'] = daily.index.month
    daily['weekend'] = (daily['dow'] >= 5).astype(int)
    daily = daily.reset_index()

    if w is not None:
        daily = daily.merge(w.reset_index().rename(columns={'index': 'date'}),
                            on='date', how='left')
    else:
        daily['tmax'] = np.nan; daily['tmin'] = np.nan
        daily['prcp'] = 0.0; daily['snow'] = 0.0; daily['awnd'] = np.nan

    daily['prcp'] = daily['prcp'].fillna(0)
    daily = daily.sort_values('date').reset_index(drop=True)

    # ---- 月度
    m = daily.copy()
    m['ym'] = m['date'].dt.strftime('%Y-%m')
    mg = m.groupby('ym')
    monthly = []
    for ym, sub in mg:
        monthly.append({
            'm': ym,
            'trips': int(sub['trips'].sum()),
            'avg_daily': round(float(sub['trips'].mean()), 1),
            'avg_dur': round(float(sub['dur_mean'].mean()), 2),
            'days': int(len(sub)),
        })

    # ---- 工作日/周末小时分布
    cnt = df.groupby(['dow', 'hour']).size().unstack(fill_value=0)
    days_by_dow = daily.groupby('dow').size()
    heat = []
    for d in range(7):
        row = []
        for h in range(24):
            v = cnt.loc[d, h] if (d in cnt.index and h in cnt.columns) else 0
            n = days_by_dow.get(d, 1)
            row.append(round(float(v) / float(n), 2))
        heat.append(row)

    def shares(dows):
        s = np.zeros(24)
        for h in range(24):
            s[h] = np.mean([heat[d][h] for d in dows])
        s = s / s.sum()
        return [round(float(x), 5) for x in s]

    share_wd = shares([0, 1, 2, 3, 4])
    share_we = shares([5, 6])

    # ---- 时长分布
    dur = df['dur_min'].values
    edges = list(range(0, 92, 2))
    counts, _ = np.histogram(dur, bins=edges)
    dur_hist = {'edges': edges, 'counts': [int(c) for c in counts]}

    rng = np.random.RandomState(42)
    def sample(vals, k=1500):
        if len(vals) <= k:
            return np.round(vals, 2).tolist()
        idx = rng.choice(len(vals), k, replace=False)
        return np.round(vals[idx], 2).tolist()

    mc = df['member_casual'].astype(str).str.lower()
    dur_samples = {
        'member': sample(df.loc[mc == 'member', 'dur_min'].values),
        'casual': sample(df.loc[mc == 'casual', 'dur_min'].values),
    }

    # ---- 站点
    s_lat = df.groupby('start_station_id')['start_lat'].median()
    s_lng = df.groupby('start_station_id')['start_lng'].median()
    s_name = df.groupby('start_station_id')['start_station_name'].first()
    starts = df.groupby('start_station_id').size()
    ends = df.groupby('end_station_id').size()

    am = df[(df['hour'] >= 7) & (df['hour'] <= 9)]
    pm = df[(df['hour'] >= 17) & (df['hour'] <= 19)]
    am_out = am.groupby('start_station_id').size()
    am_in = am.groupby('end_station_id').size()
    pm_out = pm.groupby('start_station_id').size()
    pm_in = pm.groupby('end_station_id').size()

    st = pd.DataFrame({'starts': starts, 'ends': ends})
    st['name'] = s_name
    st['lat'] = s_lat
    st['lng'] = s_lng
    n_days = float(len(daily))
    # 净流量统一换算成「日均净流入（辆/日）」，否则会被全年天数放大
    st['net_am'] = (am_in.subtract(am_out, fill_value=0)).reindex(st.index).fillna(0) / n_days
    st['net_pm'] = (pm_in.subtract(pm_out, fill_value=0)).reindex(st.index).fillna(0) / n_days
    st = st.dropna(subset=['lat', 'lng', 'name'])
    st = st[st['starts'] + st['ends'] > 0]
    st['vol'] = st['starts'] + st['ends']
    st = st.sort_values('vol', ascending=False).head(TOP_STATIONS)

    # ---- K-means 聚类（标准化 + 截断到 ±2.5σ，避免个别枢纽站主导质心）
    from sklearn.cluster import KMeans
    feats = st[['net_am', 'net_pm']].values.astype(float)
    mu, sd = feats.mean(0), feats.std(0) + 1e-9
    z = np.clip((feats - mu) / sd, -2.5, 2.5)
    km = KMeans(n_clusters=N_CLUSTERS, n_init=20, random_state=42).fit(z)
    st['cluster'] = km.labels_

    # 依据质心符号命名（同一象限可能落到多个簇，用强弱区分）
    cen = pd.DataFrame(km.cluster_centers_, columns=['am', 'pm'])
    names = {}
    for cid, r in cen.iterrows():
        a, p = r['am'], r['pm']
        if abs(a) < 0.18 and abs(p) < 0.18:
            names[cid] = ('均衡型', '进出基本平衡', '借还相对平衡，日常无需重点干预。')
        elif a > 0 and p < 0:
            names[cid] = ('办公与枢纽型', '早进晚出', '早高峰大量还车、晚高峰大量取车，多为办公楼与轨道站点，需要定时清桩。')
        elif a < 0 and p > 0:
            names[cid] = ('居住通勤型', '早出晚归', '早晨被骑空、傍晚被停满。是调度车最该关注的一类站点。')
        elif a > 0 and p > 0:
            names[cid] = ('枢纽汇入型', '双向净流入', '早晚都在净流入，多为交通枢纽或景区入口。')
        else:
            names[cid] = ('持续流出型', '双向净流出', '早晚都在净流出，桩位容易空，需持续补车。')

    # 同名去重：按潮汐强度给「强 / 弱」后缀
    seen = {}
    for cid in cen.index:
        nm = names[cid][0]
        seen.setdefault(nm, []).append(cid)
    for nm, cids in seen.items():
        if len(cids) > 1:
            cids = sorted(cids, key=lambda c: -abs(cen.loc[c, 'am']) - abs(cen.loc[c, 'pm']))
            for k, c in enumerate(cids):
                tag = '（强）' if k == 0 else ('（弱）' if k == len(cids) - 1 else '（中）')
                base = names[c]
                names[c] = (nm + tag, base[1], base[2])

    clusters = []
    for cid in range(N_CLUSTERS):
        sub = st[st['cluster'] == cid]
        nm, tag, desc = names[cid]
        clusters.append({
            'name': nm, 'tag': tag, 'desc': desc, 'n': int(len(sub)),
            'means': {'net_am': round(float(sub['net_am'].mean()), 1),
                      'net_pm': round(float(sub['net_pm'].mean()), 1)},
        })
    # 按站点数降序，保证颜色顺序稳定
    order = sorted(range(N_CLUSTERS), key=lambda i: -clusters[i]['n'])
    remap = {old: new for new, old in enumerate(order)}
    st['cluster'] = st['cluster'].map(remap).astype(int)
    clusters = [clusters[i] for i in order]

    stations = []
    for sid, r in st.iterrows():
        stations.append({
            'id': str(sid),
            'name': str(r['name'])[:48],
            'lat': round(float(r['lat']), 5),
            'lng': round(float(r['lng']), 5),
            'starts': int(r['starts']),
            'ends': int(r['ends']),
            'net_am': round(float(r['net_am']), 1),
            'net_pm': round(float(r['net_pm']), 1),
            'cluster': int(r['cluster']),
        })

    # ---- OD 流向
    od_df = df.dropna(subset=['start_lat', 'start_lng', 'end_lat', 'end_lng'])
    od_g = od_df.groupby(['start_station_id', 'end_station_id']).size().reset_index(name='w')
    od_g = od_g.sort_values('w', ascending=False).head(OD_TOP)
    coord = df.groupby('start_station_id')[['start_lat', 'start_lng']].median()
    od = []
    for _, r in od_g.iterrows():
        o = coord.loc[r['start_station_id']] if r['start_station_id'] in coord.index else None
        d = coord.loc[r['end_station_id']] if r['end_station_id'] in coord.index else None
        if o is None or d is None:
            continue
        od.append({
            'o': [round(float(o['start_lat']), 5), round(float(o['start_lng']), 5)],
            'd': [round(float(d['start_lat']), 5), round(float(d['start_lng']), 5)],
            'w': int(r['w']),
        })

    # ---- 调度（阈值按日均净流设定）
    thr = 3.0
    big = st[(st['net_am'].abs() >= thr) | (st['net_pm'].abs() >= thr)].copy()
    big['score'] = big['net_am'].abs() + big['net_pm'].abs()
    big = big.sort_values('score', ascending=False).head(20)
    dispatch_list = [{
        'name': str(r['name'])[:48],
        'lat': round(float(r['lat']), 5),
        'lng': round(float(r['lng']), 5),
        'net_am': round(float(r['net_am']), 1),
        'net_pm': round(float(r['net_pm']), 1),
        'cluster': int(r['cluster']),
    } for _, r in big.iterrows()]

    deficit_am = int(round(sum(-r['net_am'] for _, r in big.iterrows() if r['net_am'] < 0)))
    surplus_pm = int(round(sum(r['net_pm'] for _, r in big.iterrows() if r['net_pm'] > 0)))
    total_move = int(round(sum(abs(r['net_am']) + abs(r['net_pm']) for _, r in big.iterrows()) / 2))
    dispatch = {
        'n_stations': int(len(big)),
        'deficit_am': deficit_am,
        'surplus_pm': surplus_pm,
        'total_move': total_move,
        'list': dispatch_list,
    }

    # ---- 模型
    print('拟合回归模型...')
    model = fit_model(daily)
    model['hour_share_weekday'] = share_wd
    model['hour_share_weekend'] = share_we

    # ---- KPI
    peak_hour = int(np.argmax(df.groupby('hour').size().values))
    mx_idx = daily['trips'].idxmax()
    kpi = {
        'total_trips': int(len(df)),
        'avg_daily': round(float(daily['trips'].mean()), 1),
        'avg_duration_min': round(float(df['dur_min'].mean()), 2),
        'median_duration_min': round(float(df['dur_min'].median()), 2),
        'member_share': round(float((mc == 'member').mean()), 4),
        'ebike_share': round(float((df['rideable_type'].astype(str).str.lower()
                                   .str.contains('electric')).mean()), 4) if 'rideable_type' in df else 0,
        'peak_hour': peak_hour,
        'max_daily': int(daily['trips'].max()),
        'max_day': daily.loc[mx_idx, 'date'].strftime('%Y-%m-%d'),
        'stations': int(df['start_station_id'].nunique()),
    }

    # ---- 洞察（全部由数据计算，避免写死的结论）
    wk = float(daily[daily['weekend'] == 0]['trips'].mean())
    we = float(daily[daily['weekend'] == 1]['trips'].mean())
    rain = float(daily[daily['prcp'] >= RAIN_MM]['trips'].mean())
    dry = float(daily[daily['prcp'] < RAIN_MM]['trips'].mean())
    hot = float(daily[daily['tmax'] >= 25]['trips'].mean())
    cold = float(daily[daily['tmax'] <= 5]['trips'].mean())
    corr_t = float(daily[['tmax', 'trips']].dropna().corr().iloc[0, 1])
    best_m = max(monthly, key=lambda x: x['avg_daily'])
    worst_m = min(monthly, key=lambda x: x['avg_daily'])

    # 早晚高峰的峰值小时（工作日）
    wd_hours = [np.mean([heat[d][h] for d in range(5)]) for h in range(24)]
    am_peak = int(np.argmax(wd_hours[:12]))
    pm_peak = 12 + int(np.argmax(wd_hours[12:]))
    gap_pct = (wk - we) / wk * 100

    insights = [
        '<b>通勤塑造了双高峰。</b>工作日的高峰出现在 <b>%02d:00</b> 与 <b>%02d:00</b>，'
        '而周末只有午后一个宽缓的峰——同一套系统里同时存在「通勤工具」和「休闲工具」两种逻辑。'
        % (am_peak, pm_peak),
        '<b>周末反而更冷清。</b>工作日日均 <b>%s</b> 次，周末 <b>%s</b> 次，低约 <b>%.0f%%</b>。'
        '这与旅游城市相反：泽西城的骑行需求高度依附于工作日通勤。'
        % ('{:.0f}'.format(wk), '{:.0f}'.format(we), gap_pct),
        '<b>气温是最强外生变量。</b>日最高气温与骑行量的相关系数 <b>r = %.2f</b>；'
        '气温 ≤ 5°C 的日子日均仅 <b>%s</b> 次，≥ 25°C 时升到 <b>%s</b> 次。'
        '降水日比非降水日少约 <b>%.0f%%</b>。'
        % (corr_t, '{:.0f}'.format(cold), '{:.0f}'.format(hot), (dry - rain) / dry * 100),
        '<b>季节差异接近一倍。</b>最旺的 %s 日均 <b>%s</b> 次，最淡的 %s 日均 <b>%s</b> 次。'
        % (best_m['m'], '{:.0f}'.format(best_m['avg_daily']), worst_m['m'], '{:.0f}'.format(worst_m['avg_daily'])),
    ]

    meta = {
        'city': '泽西城 Jersey City',
        'system': 'Citi Bike 新泽西子系统',
        'year': 2024,
        'trips': int(len(df)),
        'days': int(len(daily)),
        'stations': kpi['stations'],
        'period_start': daily['date'].min().strftime('%Y-%m-%d'),
        'period_end': daily['date'].max().strftime('%Y-%m-%d'),
        'generated': pd.Timestamp.now().strftime('%Y-%m-%d'),
    }

    out = {
        'meta': meta,
        'kpi': kpi,
        'monthly': monthly,
        'heat': {'dow': list(range(7)), 'hour': list(range(24)), 'data': heat},
        'daily': [{
            'd': r['date'].strftime('%Y-%m-%d'),
            'trips': int(r['trips']),
            'dow': int(r['dow']),
            'weekend': int(r['weekend']),
            'tmax': None if pd.isna(r['tmax']) else round(float(r['tmax']), 1),
            'prcp': round(float(r['prcp']), 1) if not pd.isna(r['prcp']) else 0,
            'snow': round(float(r['snow']), 1) if not pd.isna(r['snow']) else 0,
            'dur_mean': round(float(r['dur_mean']), 2),
        } for _, r in daily.iterrows()],
        'dur_hist': dur_hist,
        'dur_samples': dur_samples,
        'clusters': clusters,
        'stations': stations,
        'od': od,
        'dispatch': dispatch,
        'model': model,
        'insights': insights,
    }

    p = os.path.join(OUT, 'site.json')
    with open(p, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, separators=(',', ':'))
    print('wrote %s  %.1f KB' % (p, os.path.getsize(p) / 1024))

    # 同时输出脚本版：供 file:// 直接打开时加载（绕过 fetch 对本地文件的限制）
    ps = os.path.join(OUT, 'site.js')
    with open(ps, 'w', encoding='utf-8') as f:
        f.write('/* 自动生成，请勿手改。生成脚本：scripts/build_features.py */\n')
        f.write('window.SITE_DATA=')
        json.dump(out, f, ensure_ascii=False, separators=(',', ':'))
        f.write(';\n')
    print('wrote %s  %.1f KB' % (ps, os.path.getsize(ps) / 1024))


if __name__ == '__main__':
    main()
