# 城市骑行脉搏 · Bike Pulse Analytics

> 用 **2024 年全年真实共享单车骑行记录**，做一个能动手操作的统计分析网站：
> 时间分解、站点聚类、假设检验、需求预测、智能调度，全部在浏览器里实时计算。

《人工智能基础与应用》课程大作业 · 应用统计专业交叉选题

---

## 一、这个项目在做什么

共享单车是典型的 **计数型时空数据**：每一行都是一次行程，带着时间、地点、天气、用户类型。
这类数据几乎把应用统计的看家方法都能用上，而且天然适合做可视化。

本项目把「统计分析」从报告里的几张表，变成网页上 **可以点、可以拖、可以自己跑** 的交互：

| 模块 | 内容 | 对应统计方法 |
| --- | --- | --- |
| 总览 | 全年 KPI、月度走势、星期×小时热力图、时长分布 | 描述统计 |
| 时间规律 | 日序列分解为 趋势 / 季节 / 残差 | 移动平均、季节项估计 |
| 空间格局 | 站点地图、潮汐聚类、繁忙站点榜 | K-means 聚类、OD 分析 |
| 统计实验室 | 自选分组、自设 α，实时跑 Welch t 检验 | 假设检验、效应量、置信区间 |
| 需求预测 | 拖动气温/降水/月份，看 24 小时预测曲线 | 对数线性回归、预测区间 |
| 智能调度 | 潮汐站点缺口排序 + 自动生成调度方案 | 统计结论产品化 |

**亮点**：所有 p 值、置信区间、回归系数、预测值都在浏览器端用 JavaScript 现算，
不依赖任何后端接口，因此可以直接部署为静态站点。

---

## 二、目录结构

```
bikeshare-stats/
├── index.html                 # 单页应用入口
├── assets/
│   ├── css/style.css          # 样式（编辑部风格）
│   └── js/
│       ├── stats.js           # 统计引擎：Welch t 检验、不完全 Beta、p 值、CI
│       └── app.js             # 图表、地图、交互与模型推理
├── data/
│   └── site.json              # 预处理好的全部数据（约 100 KB）
├── scripts/
│   ├── fetch_data.py          # 下载原始数据（Citi Bike + NOAA）
│   └── build_features.py      # 清洗、建模、聚合，生成 site.json
├── docs/                      # 实验报告、AI 交互记录
├── .nojekyll                  # 关闭 GitHub Pages 的 Jekyll 处理
└── README.md
```

---

## 三、本地运行

**方式一：直接双击 `index.html`**（推荐给快速预览）

数据已被编译进 `data/site.js`（以 `window.SITE_DATA` 注入），不再依赖 `fetch` 读取本地文件，
因此**不需要本地服务器**也能正常显示。缺点是 `file://` 下地图底图仍需联网。

**方式二：本地服务器**（推荐给开发和截图）

```bash
cd bikeshare-stats
python -m http.server 8000
# 浏览器访问 http://localhost:8000

# 或 Node.js
npx serve .
```

> 如果打开后看到「数据加载失败」，说明 `data/site.js` 缺失。
> 运行 `python scripts/build_features.py` 会同时重新生成 `data/site.json` 与 `data/site.js`。

---

## 四、数据来源

| 数据 | 来源 | 说明 |
| --- | --- | --- |
| 骑行记录 | [Citi Bike 公开数据](https://s3.amazonaws.com/tripdata/) | 泽西城（Jersey City / Hoboken）子系统，2024 年 1–12 月全部行程 |
| 气象数据 | [NOAA GHCN-Daily](https://www.ncei.noaa.gov/data/global-climate-data/) | 中央公园站 USW00094728：日最高/最低气温、降水、降雪、风速 |

原始数据均为公开数据，仅用于课程学习。仓库不包含原始压缩包（约 30 MB），
可通过脚本重新下载。

---

## 五、复现数据流水线

```bash
# 1. 下载原始数据（带断点续传，网络较慢时约 10–20 分钟）
python scripts/fetch_data.py

# 2. 清洗 + 聚合 + 建模，生成 data/site.json
python scripts/build_features.py
```

依赖：`pandas numpy scipy scikit-learn`（Python 3.7+ 即可）。

处理逻辑（`build_features.py`）：

1. **清洗**：剔除时长 ≤ 0.5 分钟或 > 360 分钟、时间缺失的记录；只保留 2024 年。
2. **聚合**：按日、按「星期×小时」、按站点汇总骑行量。
3. **建模**：`ln(1 + 日骑行量) ~ 气温 + 气温² + 降水 + 周末 + 月份正余弦`，
   最小二乘拟合，按时间切分（前 75% 训练 / 后 25% 测试），
   用 smearing 因子修正对数变换的偏误。
4. **聚类**：对站点早/晚高峰净流量做标准化后 K-means（k=4）。
5. **调度**：按净流量绝对值排序，取前 20 个潮汐站点，计算缺口与搬运量。

---

## 六、部署到 GitHub Pages

1. 在 GitHub 新建仓库，例如 `bike-pulse`。
2. 将本项目全部文件推送到 `main` 分支：

   ```bash
   git init
   git add .
   git commit -m "城市骑行脉搏：共享单车需求分析与智能调度平台"
   git branch -M main
   git remote add origin https://github.com/<你的用户名>/bike-pulse.git
   git push -u origin main
   ```

3. 打开仓库 **Settings → Pages**：
   - Source 选择 `Deploy from a branch`
   - Branch 选择 `main`，目录选 `/ (root)`
   - 保存
4. 等待 1–2 分钟，访问 `https://<你的用户名>.github.io/bike-pulse/`

> 注意：仓库根目录已有 `.nojekyll`，避免 Jekyll 处理静态资源。
> 若页面空白但控制台报 404，检查是否把项目放在了子目录里访问。

---

## 七、方法说明与局限

- **只覆盖一个城市子系统**，结论不能直接外推到其他城市。
- **缺少站点桩位数（capacity）**，调度量是「需求差」而非「真实缺口」。
- 回归假定误差同方差；计数数据若过度离散，**负二项回归**更合适（后续改进方向）。
- 预测为静态模型，未纳入实时库存、临时活动与故障车辆。

---

## 八、技术栈

原生 HTML / CSS / JavaScript（无框架）、ECharts 5、Leaflet 1.9 + OpenStreetMap、
Python（pandas / numpy / scipy / scikit-learn）。

前端统计引擎 `assets/js/stats.js` 自行实现了不完全 Beta 函数与 Student t 分布，
因此 p 值与置信区间是**真实计算**而非查表写死。

---

## 九、许可

代码部分 MIT License；数据版权归 Citi Bike 与 NOAA 所有。
