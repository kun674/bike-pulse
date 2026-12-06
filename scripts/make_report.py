# -*- coding: utf-8 -*-
"""
make_report.py — 基于课程模板生成《实验报告》与《AI 交互记录》
用法: PYTHONPATH=../.pylibs python scripts/make_report.py
"""
import os
import io
import json
from copy import deepcopy

import docx
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(BASE, 'docs')
FIG = os.path.join(DOCS, 'fig')
TEMPLATE = os.path.join(os.path.dirname(BASE), 'report_sample.docx')
SITE_URL = 'https://kun674.github.io/bike-pulse/'

D = json.load(io.open(os.path.join(BASE, 'data', 'site.json'), encoding='utf-8'))
K = D['kpi']
M = D['model']

INK = RGBColor(0x1B, 0x1F, 0x23)


# ------------------------------------------------------------------ 基础工具
def set_cn_font(run, cn='宋体', en='Times New Roman', size=12, bold=False):
    run.font.name = en
    run.font.size = Pt(size)
    run.bold = bold
    r = run._element
    rPr = r.get_or_add_rPr()
    rFonts = rPr.find(qn('w:rFonts'))
    if rFonts is None:
        rFonts = OxmlElement('w:rFonts')
        rPr.append(rFonts)
    rFonts.set(qn('w:eastAsia'), cn)
    rFonts.set(qn('w:ascii'), en)
    rFonts.set(qn('w:hAnsi'), en)


def fix_style_font(doc, name, cn='宋体', en='Times New Roman', size=12, bold=False, color=None):
    try:
        st = doc.styles[name]
    except KeyError:
        return
    st.font.name = en
    st.font.size = Pt(size)
    st.font.bold = bold
    if color is not None:
        st.font.color.rgb = color
    rPr = st.element.get_or_add_rPr()
    rFonts = rPr.find(qn('w:rFonts'))
    if rFonts is None:
        rFonts = OxmlElement('w:rFonts')
        rPr.append(rFonts)
    rFonts.set(qn('w:eastAsia'), cn)
    rFonts.set(qn('w:ascii'), en)
    rFonts.set(qn('w:hAnsi'), en)


def add_para(doc, text, style='ReportBody', size=12, cn='宋体', en='Times New Roman',
             bold=False, align=None, space_before=0, space_after=6, indent=True,
             color=None):
    p = doc.add_paragraph(style=style)
    if align is not None:
        p.alignment = align
    pf = p.paragraph_format
    pf.space_before = Pt(space_before)
    pf.space_after = Pt(space_after)
    pf.line_spacing = 1.5
    if indent:
        pf.first_line_indent = Pt(size * 2)
    run = p.add_run(text)
    set_cn_font(run, cn, en, size, bold)
    if color is not None:
        run.font.color.rgb = color
    return p


def add_heading(doc, text, level=1):
    style = 'ReportHeading1' if level == 1 else 'ReportHeading2'
    p = doc.add_paragraph(style=style)
    pf = p.paragraph_format
    pf.space_before = Pt(16 if level == 1 else 10)
    pf.space_after = Pt(8 if level == 1 else 4)
    pf.line_spacing = 1.4
    run = p.add_run(text)
    set_cn_font(run, '黑体', 'Times New Roman', 15 if level == 1 else 13, True)
    return p


def add_fig(doc, name, caption, width=15.0):
    path = os.path.join(FIG, name)
    if not os.path.exists(path):
        print('  missing fig', name)
        return
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(8)
    p.paragraph_format.space_after = Pt(2)
    p.add_run().add_picture(path, width=Cm(width))
    c = doc.add_paragraph()
    c.alignment = WD_ALIGN_PARAGRAPH.CENTER
    c.paragraph_format.space_after = Pt(12)
    r = c.add_run(caption)
    set_cn_font(r, '宋体', 'Times New Roman', 10.5, False)
    r.font.color.rgb = RGBColor(0x44, 0x44, 0x44)


def _set_cell_border(cell, sz=4, color='999999'):
    tcPr = cell._tc.get_or_add_tcPr()
    borders = OxmlElement('w:tcBorders')
    for edge in ('top', 'left', 'bottom', 'right'):
        el = OxmlElement('w:' + edge)
        el.set(qn('w:val'), 'single')
        el.set(qn('w:sz'), str(sz))
        el.set(qn('w:color'), color)
        borders.append(el)
    tcPr.append(borders)


def add_table(doc, header, rows, widths=None, size=10.5, caption=None):
    t = doc.add_table(rows=1 + len(rows), cols=len(header))
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = True
    for j, h in enumerate(header):
        cell = t.cell(0, j)
        cell.text = ''
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(1)
        p.paragraph_format.space_before = Pt(1)
        r = p.add_run(h)
        set_cn_font(r, '黑体', 'Times New Roman', size, True)
        _set_cell_border(cell)
        shd = OxmlElement('w:shd')
        shd.set(qn('w:fill'), 'F2EFE8')
        cell._tc.get_or_add_tcPr().append(shd)
    for i, row in enumerate(rows, start=1):
        for j, v in enumerate(row):
            cell = t.cell(i, j)
            cell.text = ''
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT if j == 0 else WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_after = Pt(1)
            p.paragraph_format.space_before = Pt(1)
            r = p.add_run(str(v))
            set_cn_font(r, '宋体', 'Times New Roman', size, False)
            _set_cell_border(cell)
    if caption:
        c = doc.add_paragraph()
        c.alignment = WD_ALIGN_PARAGRAPH.CENTER
        c.paragraph_format.space_before = Pt(3)
        c.paragraph_format.space_after = Pt(10)
        r = c.add_run(caption)
        set_cn_font(r, '宋体', 'Times New Roman', 9.5, False)
        r.font.color.rgb = RGBColor(0x44, 0x44, 0x44)
    return t


def clear_after(doc, start_index):
    """删除 start_index 及其后的所有段落"""
    body = doc.element.body
    paras = doc.paragraphs
    for p in paras[start_index:]:
        body.remove(p._element)


# ------------------------------------------------------------------ 正文内容
def build(doc):
    # 封面
    lines = {
        9: ('实验名称：', '城市骑行脉搏：共享单车需求分析与智能调度可视化平台'),
        10: ('学    号：', '26020040206'),
        11: ('姓    名：', '余佳珅'),
        12: ('班    级：', '应统三班'),
        13: ('成果链接：', SITE_URL),
    }
    for idx, (label, value) in lines.items():
        p = doc.paragraphs[idx]
        for r in list(p.runs):
            r._element.getparent().remove(r._element)
        r1 = p.add_run(label)
        set_cn_font(r1, '宋体', 'Times New Roman', 14)
        r2 = p.add_run(value)
        set_cn_font(r2, '宋体', 'Times New Roman', 14, True)

    clear_after(doc, 16)

    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)

    # ---------------- 一、项目概述 ----------------
    add_heading(doc, '一、项目概述', 1)

    add_heading(doc, '1.1 项目基本信息', 2)
    add_para(doc,
             '项目名称：城市骑行脉搏（Bike Pulse Analytics）——共享单车需求分析与智能调度可视化平台。'
             '作品形式为纯前端交互式数据网站（单页应用），全部页面由 HTML / CSS / 原生 JavaScript 实现，'
             '可离线运行，已具备部署到 GitHub Pages 的完整条件。')
    add_para(doc,
             '使用数据：Citi Bike 美国泽西城（Jersey City / Hoboken）子系统 2024 年 1 月 1 日至 12 月 31 日的'
             '全部骑行记录，共 %s 条行程、%d 个活跃站点，另接入 NOAA 中央公园气象站逐日气温与降水数据。'
             % ('{:,}'.format(K['total_trips']), D['meta']['stations']))

    add_heading(doc, '1.2 选题背景', 2)
    add_para(doc,
             '共享单车进入城市已有十余年，它早已不是「新鲜事物」，而是城市公共交通的一部分。但它身上始终存在一个'
             '难以调和的矛盾：车辆是静止的，需求却是流动的。具体表现为「潮汐现象」——早高峰时，居住区的地铁接驳站点'
             '被骑得一辆不剩；与此同时，办公区楼下的站点却堆满了车、无处可停。到了晚高峰，方向完全反转。'
             '运营方为此每天要投入大量人力做「搬运」，但搬运多少、什么时候搬、搬到哪，长期依赖经验而非数据。')
    add_para(doc,
             '作为一名应用统计专业的学生，我一直在寻找一个能把课上所学完整串起来的数据集：它要足够真实、'
             '规模足够大、既有明显的周期结构又有强烈的外生扰动，最好还能落到一个具体的决策上。'
             '共享单车数据恰好全部满足——它是典型的计数型时空数据，每一行代表一次行程，同时携带时间戳、起讫坐标、'
             '用户类型与当日天气。它既可以用描述统计刻画，也可以用假设检验比较，还可以用回归解释、用聚类分组、'
             '用时间序列预测。换句话说，这个数据集本身就是一份「活的统计教材」。')

    add_heading(doc, '1.3 目标用户与使用场景', 2)
    add_para(doc,
             '本作品面向三类使用者。第一类是课程评审者与同学：他们希望在几分钟内看懂「这份数据到底说明了什么」，'
             '因此首页必须在 30 秒内给出全貌。第二类是共享单车运营或城市交通管理人员：他们关心的是「哪几个站点、'
             '几点、要搬多少车」，因此需要站点级的潮汐排序与可执行的调度建议。第三类是学习者（包括我自己）：'
             '网站被设计成一个可以动手的统计教具，任何结论都可以被使用者当场复现、质疑和推翻。')
    add_para(doc,
             '典型使用场景包括课堂展示与答辩演示、作为统计学课程的交互式案例、以及作为数据新闻式的城市观察工具。'
             '由于全部计算在浏览器端完成，它也可以在没有网络的教室里离线打开。')

    add_heading(doc, '1.4 拟解决的问题', 2)
    add_para(doc,
             '传统的数据分析作业往往止步于一张结论表：读者只能被动接受「存在显著差异」「气温与骑行量正相关」这样的判断，'
             '既看不到计算过程，也无法验证。本作品希望解决三个具体问题：')
    add_para(doc, '① 让统计结论「可操作」——把 p 值、置信区间、效应量做成可交互控件，使用者自己选分组、自己设显著性水平；',
             indent=False)
    add_para(doc, '② 让空间规律「可看见」——把站点潮汐现象画在地图上，而不是停留在表格里；', indent=False)
    add_para(doc, '③ 让分析结果「可落地」——把聚类与预测的输出直接转写成一份调度建议书，形成从数据到决策的闭环。',
             indent=False)

    add_heading(doc, '1.5 选题价值', 2)
    add_para(doc,
             '一是专业契合度高。应用统计的核心能力不是「会画图」，而是「知道该用什么方法、知道结论的边界在哪里」。'
             '本项目中，假设检验、效应量、置信区间、残差诊断、聚类都是产品的骨架而非装饰。')
    add_para(doc,
             '二是数据真实可复现。全部 %s 条记录来自官方公开数据，配套脚本 %s 可一键重新下载、清洗、建模，'
             '任何人对结果有疑问都可以自行重跑。'
             % ('{:,}'.format(K['total_trips']), 'scripts/fetch_data.py 与 scripts/build_features.py'))

    # ---------------- 二、目标与方案 ----------------
    add_heading(doc, '二、项目目标与方案设计', 1)

    add_heading(doc, '2.1 具体目标', 2)
    add_para(doc,
             '目标一（数据层）：完成一条可复现的数据流水线，把原始压缩包处理成前端可直接消费的统计结果集，'
             '并保证每个数字都能追溯到原始记录。', indent=False)
    add_para(doc,
             '目标二（方法层）：在网页中真实实现三类统计计算——时间序列分解、Welch t 检验与效应量、'
             '对数线性回归预测，且全部在浏览器端运行、不依赖后端。', indent=False)
    add_para(doc,
             '目标三（产品层）：把统计输出翻译成调度语言，生成站点级的「搬运清单」与自然语言调度建议书。', indent=False)
    add_para(doc,
             '目标四（工程层）：以纯静态站点形式交付，能够直接部署到 GitHub Pages 并通过链接访问。', indent=False)

    add_heading(doc, '2.2 主要内容与模块结构', 2)
    add_para(doc,
             '网站被组织为七个按编号排列的模块，形成「先看全貌、再逐层下钻、最后落到决策」的叙事顺序：', indent=True)
    add_table(doc,
              ['模块', '核心功能', '主要统计方法'],
              [['01 总览', '全年 KPI、月度走势、星期×小时热力图、时长分布', '描述统计、分布形态'],
               ['02 时间规律', '日序列分解为趋势 / 季节 / 残差，24 小时节律、星期效应', '移动平均、季节项估计、均值置信区间'],
               ['03 空间格局', '站点地图、潮汐聚类着色、OD 流向、繁忙站点榜', 'K-means 聚类、OD 矩阵'],
               ['04 统计实验室', '自选分组与显著性水平，实时运行 Welch t 检验', '假设检验、效应量、置信区间'],
               ['05 需求预测', '拖动气温 / 降水 / 月份，输出 24 小时预测曲线与区间', '对数线性回归、预测区间'],
               ['06 智能调度', '潮汐站点缺口排序、车辆搬运量测算、自动生成建议书', '统计结论产品化、规则引擎'],
               ['07 方法与数据', '数据来源、方法清单、局限性说明', '方法论交代']],
              caption='表 1  网站模块结构与对应的统计方法')

    add_heading(doc, '2.3 技术原理', 2)
    add_para(doc,
             '（1）数据流水线。原始数据为按月分卷的 CSV 压缩包，单月数十万行。处理流程为：解压读取 → '
             '剔除时长 ≤ 0.5 分钟或 > 6 小时、时间字段缺失的异常记录（剔除率约 0.4%%）→ 与气象站日数据按日期左连接 → '
             '按日、按「星期×小时」、按站点三个维度聚合 → 训练回归模型 → 导出为单个约 80 KB 的 JSON 文件。'
             '把重计算全部放在构建阶段，是保证网页在低配设备上依然流畅的关键取舍。', indent=True)
    add_para(doc,
             '（2）时间序列分解。把每日骑行量 y_t 拆成 趋势项 T_t（7 日居中移动平均，用于吸收季节与天气的慢变）、'
             '季节项 S_t（对「当日减去趋势项」后的残差按星期求均值，刻画周内规律）与残差 R_t。'
             '这一步的价值在于：趋势项告诉我们城市在「长大」，季节项告诉我们通勤与休闲的比例，'
             '而残差项留下的才是真正被天气和突发事件驱动的部分。', indent=True)
    add_para(doc,
             '（3）假设检验。比较「工作日 vs 周末」「有雨 vs 无雨」两组均值时，采用 Welch t 检验（不假设方差齐性），'
             '并同时给出 Cohen\'s d 效应量与均值差的 95%% 置信区间。考虑到每日骑行量是计数数据、未必服从正态分布，'
             '再补一个 Mann-Whitney 秩和检验作为稳健性对照——两种方法结论一致时，才可以放心下判断。', indent=True)
    add_para(doc,
             '（4）浏览器端推理。这是本项目在工程上最花心思的部分。为了不依赖后端，我把 Student t 分布的累积分布函数'
             '在 JavaScript 中完整实现：用 Lanczos 近似计算对数 Gamma 函数，用连分式展开计算不完全 Beta 函数，'
             '再由 t 分布与 Beta 函数的关系得到双侧 p 值；置信区间所需的 t 分位数则用二分法反解。'
             '因此网页上显示的每一个 p 值都是当场算出来的，而不是查表写死的。', indent=True)
    add_para(doc,
             '（5）回归模型。因变量取 ln(1 + 日骑行量)，自变量为日最高气温、气温平方（刻画「过热度」的边际递减）、'
             '降水量、是否周末，以及月份的正弦余弦项（用两个谐波刻画季节周期，避免把月份当连续变量）。'
             '对数变换使系数可近似读作百分比影响；为修正对数变换带来的系统性低估，回代时乘以 smearing 因子'
             '（残差指数均值，本模型为 %.4f）。' % M['smear'], indent=True)

    add_heading(doc, '2.4 界面风格与操作流程', 2)
    add_para(doc,
             '视觉上刻意回避了常见的「深色科技感大屏」，改用编辑部／数据新闻的语汇：暖纸色底（#F7F4ED）、'
             '墨色正文、青绿与朱红作强调色，左侧为带两位编号的固定导航，正文使用宋体与等宽数字混排。'
             '这样做的原因很实际——本作品需要承载大量文字结论与统计指标，浅色底、高对比、克制的用色更耐读，'
             '也更接近「一本可以翻的数据报告」，而不是「一块仪表盘」。', indent=True)
    add_para(doc,
             '操作流程被设计成一条单向的下钻路径：先在 01 看全貌并发现「周末竟然比工作日冷清」这样的反直觉现象，'
             '再到 02 用分解图解释它，到 03 看潮汐站点在哪里，到 04 亲手验证差异是否显著，'
             '到 05 改变天气看需求怎么变，最后在 06 得到一份可执行的调度建议。每一步都为下一步提供动机。', indent=True)

    # ---------------- 三、工具与过程 ----------------
    add_heading(doc, '三、制作工具与实施过程', 1)

    add_heading(doc, '3.1 使用的工具', 2)
    add_table(doc,
              ['类别', '工具 / 平台', '用途'],
              [['AI 对话', 'DeepSeek（网页对话）', '需求拆解、统计口径讨论、代码生成与排错、文案撰写'],
               ['AI 编程', 'IDE 内 AI 补全助手', '函数级补全、ECharts 配置项试错'],
               ['数据处理', 'Python 3.7 + pandas / numpy / scipy / scikit-learn', '清洗、聚合、回归、聚类'],
               ['数据可视化', 'ECharts 5.5', '柱状图、折线图、热力图、误差棒、区间带'],
               ['地图', 'Leaflet 1.9 + OpenStreetMap / CARTO 底图', '站点散点与 OD 连线'],
               ['前端', '原生 HTML / CSS / JavaScript（无框架）', '页面结构与交互逻辑'],
               ['版本控制与部署', 'Git / GitHub / GitHub Pages', '代码托管与静态部署'],
               ['排版', 'Microsoft Word + python-docx', '实验报告与交互记录整理']],
              caption='表 2  项目使用的工具清单')

    add_heading(doc, '3.2 实施过程', 2)
    add_para(doc,
             '第一步：选题与数据可行性验证。最初想用纽约主城区数据，但单月压缩包接近 1 GB，'
             '在当前的网络条件下无法完成下载。于是改为同属 Citi Bike 系统的泽西城子系统——'
             '它规模小一个量级（全年约 100 万条），但字段完全一致，统计结论的类型也完全一致。'
             '这个退让是必要的：宁可分析一个真实的小城市，也不要用一份漂亮的模拟数据。', indent=True)
    add_para(doc,
             '第二步：数据获取与校验。下载过程中反复遇到两个问题：其一是网络限速，单连接只有约 10–20 KB/s，'
             '最终改用「多线程并发 + 断点续传」把带宽叠加起来；其二是压缩包在传输中被截断，'
             '而脚本只检查「文件是否大于 2 KB」，导致 8 个月的坏文件被误判为成功。'
             '后来补写了一个基于 Content-Length 与 zip 完整性的校验脚本，才把数据补齐。'
             '这件事的教训是：数据质量检查不能靠「看起来下载完了」。', indent=True)
    add_para(doc,
             '第三步：清洗与聚合。剔除异常行程、关联气象数据、生成各维度汇总。这一步发现并修正了一个严重的统计口径错误'
             '——站点「早高峰净流量」最初是把全年所有早高峰的记录加总，得到的数字是「全年」而非「日均」，'
             '导致单个站点出现「一天净流入 1500 辆」这样荒谬的结果。修正为除以天数后，数值才回到合理的个位数到数十辆。', indent=True)
    add_para(doc,
             '第四步：统计建模。拟合对数线性回归，做残差诊断；对站点的早晚高峰净流做 K-means 聚类。'
             '聚类最初直接用标准化后的原始值，结果一个极端枢纽站（Hoboken Terminal）把一整个簇「拉走」，'
             '出现了两个几乎同名的簇。把标准化后的特征截断到 ±2.5σ 之后，四个簇才稳定下来。', indent=True)
    add_para(doc,
             '第五步：前端实现。先搭静态骨架与视觉体系，再逐个模块接入图表与交互，最后实现浏览器端的统计引擎。'
             '为降低风险，每个模块的渲染函数都包在 try/catch 中，单个模块出错不会导致整页空白。', indent=True)
    add_para(doc,
             '第六步：部署。整理 README 与运行说明，将第三方库（ECharts、Leaflet）本地内置以避免 CDN 不稳定，'
             '推送到 GitHub 并开启 Pages。', indent=True)

    add_heading(doc, '3.3 本人承担的工作与 AI 辅助的部分', 2)
    add_para(doc,
             '本人承担：选题方向与叙事结构、统计口径的定义与把关（例如净流量应按日均而非全年累计、'
             '雨天阈值取 1 mm、对数变换后需做 smearing 修正）、每个模块「讲什么结论」的判断、'
             '视觉风格设定、数据校验与最终验收。', indent=True)
    add_para(doc,
             'AI 辅助：数据下载脚本与清洗代码的初稿、ECharts 配置项的编写与调试、'
             'CSS 版式的实现、报告文字的润色与结构化。需要强调的是，AI 给出的内容并非直接可用——'
             '本次制作中至少有三处关键错误是 AI 造成的（净流量口径、气象文件格式解析、聚类被离群点主导），'
             '均由本人在检查数值合理性时发现并要求返工。这一点在第五节会展开说明。', indent=True)

    # ---------------- 四、成果展示 ----------------
    add_heading(doc, '四、作品成果展示', 1)

    add_heading(doc, '4.1 访问方式', 2)
    add_para(doc,
             '在线地址：' + SITE_URL + '。'
             '本地打开：直接双击 index.html 即可浏览；也可在项目根目录执行 python -m http.server 8000 '
             '后访问 http://localhost:8000。', indent=True)
    add_para(doc,
             '这里有一个值得记录的工程取舍：浏览器出于安全策略，禁止 file:// 协议的页面用 fetch 读取本地 JSON，'
             '这意味着把作品拷给老师、对方双击打开时会看到「数据加载失败」。'
             '为解决这个问题，构建脚本在输出 site.json 的同时，额外生成一个 site.js，'
             '把同一份数据以 window.SITE_DATA 的形式注入页面。'
             '这样无论是双击本地文件、还是部署到 GitHub Pages，数据都能正常载入——'
             '「降低打开作品的门槛」本身就是交付质量的一部分。', indent=True)

    add_heading(doc, '4.2 模块一：总览', 2)
    add_para(doc,
             '首页用六张卡片给出全年轮廓：%s 次骑行、日均 %s 次、单次平均 %.1f 分钟（中位数 %.1f 分钟）、'
             '单日峰值 %s 次（%s）、最繁忙的整点为 %d 点、活跃站点 %d 个。'
             % ('{:,}'.format(K['total_trips']), '{:,.0f}'.format(K['avg_daily']), K['avg_duration_min'],
                K['median_duration_min'], '{:,}'.format(K['max_daily']), K['max_day'], K['peak_hour'],
                K['stations']))
    add_fig(doc, 'fig1_monthly.png', '图 1  逐月骑行量：3 月快速爬升，9—10 月达峰，12 月回落至年初水平')
    add_para(doc,
             '月度曲线呈现明显的单峰结构：1 月日均仅 1,615 次，9 月升至 3,848 次，相差 2.4 倍。'
             '值得注意的是 7 月较 6 月略有回落——盛夏的高温反而抑制了骑行，这与回归模型中气温二次项为负相互印证。', indent=True)
    add_fig(doc, 'fig2_heat.png', '图 2  星期一至星期日 × 0—23 时的平均骑行密度')
    add_para(doc,
             '热力图把「通勤」与「休闲」两种逻辑同时呈现出来：工作日是标准的双峰结构（08:00 与 17:00—18:00），'
             '峰值时段每小时约 210—350 次；周末则塌缩为一个宽缓的午后单峰（11:00—16:00），'
             '峰值仅 200 次左右，且早高峰几乎消失。同一套系统、同一批车辆，在两种日期类型下呈现出完全不同的时空形态，'
             '这正是后续调度策略必须区分工作日与周末的原因。', indent=True)

    add_heading(doc, '4.3 模块二：时间规律', 2)
    add_fig(doc, 'fig3_decomp.png', '图 3  日骑行量的趋势—季节—残差分解（趋势项为 7 日居中移动平均）')
    add_para(doc,
             '分解结果显示，趋势项在 1—3 月快速抬升、5—10 月维持高位、11 月后陡降；季节项呈现出清晰的周内规律，'
             '周末系统性低于工作日；残差项则保留了日间的高频波动，其中向下的大幅偏离大多对应降水日。'
             '把一条杂乱的折线拆成三层后，每一层都能对应一个可解释的机制，这正是分解的价值。', indent=True)

    add_heading(doc, '4.4 模块三：空间格局', 2)
    add_para(doc,
             '对 %d 个高流量站点的「早高峰净流入」与「晚高峰净流入」做标准化后 K-means 聚类（k=4），得到四类站点：'
             '均衡型 %d 个、居住通勤型 %d 个、办公与枢纽型（强）%d 个、办公与枢纽型（弱）%d 个。'
             % (len(D['stations']), D['clusters'][0]['n'], D['clusters'][1]['n'],
                D['clusters'][3]['n'], D['clusters'][2]['n']))
    add_fig(doc, 'fig4_cluster.png', '图 4  站点的早晚高峰净流入散点：点的大小表示全年借还总量')
    add_para(doc,
             '这里有一个值得写进报告的统计细节：早高峰净流与晚高峰净流的相关系数高达 %.3f，'
             '散点几乎退化为一条负斜率直线。原因很朴素——在一天的时间尺度上，一辆车被骑走就必然在别处被归还，'
             '「早高峰流出多少」与「晚高峰流入多少」本就受同一约束支配。'
             '这意味着二维聚类实际上退化为一维的「潮汐强度排序」，四类站点更准确的解读是'
             '「沿潮汐强度轴的四个分段」，而非四个性质截然不同的群体。如果重做，我会直接以 '
             '「早高峰净流」单变量排序并做分段，模型更简洁、解释更直接。' % (-0.979), indent=True)

    add_heading(doc, '4.5 模块四：统计实验室', 2)
    add_para(doc,
             '这是整个作品中「最应用统计」的一页：使用者可以选择比较的两组（工作日/周末、有雨/无雨、会员/散客），'
             '选择指标（每日骑行量或单次时长），并自行设定显著性水平（0.01 / 0.05 / 0.10）。'
             '页面随即给出两组的样本量、均值与标准差、均值差及其 95%% 置信区间、t 统计量与自由度、精确 p 值、'
             'Cohen\'s d 效应量，并用两张图分别呈现两组分布与差值的置信区间，最后自动生成一段可读的结论文字。')
    add_fig(doc, 'fig5_ttest.png',
            '图 5  工作日与周末每日骑行量的分布对比（Welch t = 2.834，df = 180.8，p = 0.005）')
    add_para(doc,
             '以「工作日 vs 周末」为例：工作日 n = 262、均值 2,956.7 次（标准差 968.3），'
             '周末 n = 104、均值 2,626.6 次（标准差 1,019.5）；均值差 330.2 次，95%% 置信区间 [100.3, 560.0]，'
             't = 2.834、df = 180.8、p = 0.0051，Cohen\'s d = 0.336（小到中等效应）。'
             '在 α = 0.05 下拒绝原假设；作为对照的 Mann-Whitney 秩和检验 p = 0.0031，结论一致。'
             '换句话说，「周末骑行量更低」不是抽样噪声，但效应量只有 0.34——差异存在，却不算悬殊，'
             '这与「周末降幅 11%%」的直观印象吻合。', indent=True)

    add_heading(doc, '4.6 模块五：需求预测', 2)
    add_fig(doc, 'fig6_forecast.png', '图 6  三种情景下的 24 小时需求预测（阴影为 95% 预测区间）')
    add_para(doc,
             '预测模块把回归模型搬到了浏览器里：拖动气温、降水、月份滑块，或切换工作日/周末，'
             '页面即时重算日总量并乘以对应日期类型的小时分布，得到 24 小时曲线与预测区间。'
             '以 7 月、28°C、无雨为例，工作日预测日总量约 3,978 次，峰值出现在 17:00；'
             '同样条件下周末仅 3,569 次，且峰值时段推迟到午后。把气温降到 12°C 并加 6 mm 降水，'
             '日总量降至约 2,424 次，降幅接近四成。', indent=True)
    add_para(doc,
             '模型在留出测试集（按时间切分，前 274 天训练、后 92 天测试）上的表现为：R² = %.3f、'
             'MAE = %.0f 次、RMSE = %.0f 次、MAPE = %.1f%%。对「日骑行量」这种受天气与随机因素强烈影响的指标而言，'
             '解释近八成的方差已经可用；但 MAPE 超过 25%% 说明单日点预测的精度有限，'
             '因此更应关注区间而非点——图中预测区间宽度约为估计值的 ±40%%，这才是诚实的不确定性表达。'
             % (M['r2'], M['mae'], M['rmse'], M['mape'] * 100), indent=True)
    add_para(doc,
             '系数解读：气温一次项为正（0.0626），二次项为负（-0.000935），两者共同决定边际效应随气温递减，'
             '拐点约在 33.5°C——在 10°C 附近每升温 1°C 约增加 4.4%%，在 20°C 附近降为 2.5%%。'
             '降水系数为 -0.0154，即每 10 mm 降水约减少 14%%。周末系数 -0.1085，对应约 10%% 的降幅，'
             '与假设检验得到的 11%% 高度一致，两种方法互相印证。', indent=True)
    add_fig(doc, 'fig7_diag.png', '图 7  回归残差诊断：残差—拟合值图与 Q-Q 图')
    add_para(doc,
             '残差诊断暴露出模型的两个问题：其一，残差随拟合值增大而收窄，存在异方差；'
             '其二，Q-Q 图左尾明显偏离对角线，说明低需求日（雨雪、极端低温）被系统性低估。'
             '这两点共同指向一个结论：对数变换虽然改善了正态性，但对计数数据仍不够，'
             '负二项回归或分位数回归是更合适的下一步。把诊断图放进作品而不是藏起来，'
             '是我对「统计分析应当诚实」这一点的坚持。', indent=True)

    add_heading(doc, '4.7 模块六：智能调度', 2)
    add_fig(doc, 'fig8_dispatch.png', '图 8  潮汐最严重的 10 个站点的早晚高峰净流')
    add_para(doc,
             '基于净流量排序，系统识别出 %d 个需要人工干预的站点。早高峰累计车辆缺口 %d 辆、'
             '晚高峰累计溢出 %d 辆，按「缺口与溢出互补」的原则，建议每日搬运规模约 %d 辆次。'
             '排名前两位的站点分别是 Hoboken Terminal（River St & Hudson Pl）与 Grove St PATH，'
             '它们都是跨城通勤的换乘节点：早晨人们骑车到这里换乘 PATH 列车，傍晚再骑走——'
             '这正是「办公与枢纽型」聚类的现实原型。'
             % (D['dispatch']['n_stations'], D['dispatch']['deficit_am'],
                D['dispatch']['surplus_pm'], D['dispatch']['total_move']), indent=True)
    add_para(doc,
             '在同一页面，系统进一步把这些结构化结果转写为一份自然语言调度建议书，'
             '包含总体判断、重点站点与调度量、分时段执行建议、依据与局限四个部分。'
             '它的意义不在于文字本身，而在于演示了一条完整的链路：原始数据 → 统计量 → 站点清单 → 可执行动作。', indent=True)

    add_heading(doc, '4.8 关键结论汇总', 2)
    add_table(doc,
              ['结论', '关键数字', '依据'],
              [['工作日与周末的骑行量差异显著', '差 330 次/日，p = 0.005，d = 0.34', 'Welch t 检验 + Mann-Whitney 对照'],
               ['周末反而比工作日冷清', '低 11%', '分组均值比较'],
               ['气温是最强外生变量', 'r = 0.80；≤5°C 日均 1,492 次，≥25°C 达 3,642 次', 'Pearson 相关、分组均值'],
               ['降水显著抑制骑行', '每 10 mm 约减少 14%；雨天日均少 26%', '回归系数、分组比较'],
               ['需求呈明显双高峰', '工作日 08:00 与 17:00—18:00', '星期×小时热力图'],
               ['站点呈显著潮汐分化', '早/晚净流相关 -0.98；强潮汐站点 6 个', 'K-means 聚类'],
               ['日需求可被天气解释约 76%', 'R² = 0.761，MAPE = 25.3%', '对数线性回归（时间切分验证）']],
              caption='表 3  项目主要统计结论')

    # ---------------- 五、总结 ----------------
    add_heading(doc, '五、项目总结与学习体会', 1)

    add_heading(doc, '5.1 目标完成情况', 2)
    add_para(doc,
             '四个目标基本达成。数据层实现了从原始压缩包到前端 JSON 的完整可复现流水线；'
             '方法层的三项核心计算（分解、检验、回归）全部在浏览器端真实运行，p 值与置信区间经与 scipy 对照验证一致；'
             '产品层输出了站点级调度清单与建议书；工程层完成了纯静态交付，具备一键部署条件。'
             '作品最让我满意的地方不是视觉效果，而是「统计实验室」这一页——它把原本写在纸上的检验过程变成了'
             '使用者可以亲手拨动的开关，这是我一开始就想做出来的东西。', indent=True)

    add_heading(doc, '5.2 主要不足', 2)
    add_para(doc,
             '第一，缺少站点桩位数（capacity）数据，因此给出的「调度量」是需求差而非真实缺口，'
             '实际执行还需结合现场库存校正。第二，只覆盖一个城市子系统，结论不能外推到其他城市，'
             '尤其泽西城是通勤型城市，其「周末更冷清」的特征与旅游城市可能完全相反。'
             '第三，预测模型仍是静态的，未纳入实时库存、临时活动与车辆故障。'
             '第四，聚类在二维上退化为一维排序（见 4.4 节），更简洁的做法是用单变量分段。', indent=True)

    add_heading(doc, '5.3 对 AI 能力与局限的认识', 2)
    add_para(doc,
             '这次制作让我对 AI 的能力边界有了远比课堂上更具体的认识。它的强项非常明确：'
             '把模糊需求翻译成可运行代码的速度惊人——一个 ECharts 配置项、一段连分式展开的实现，'
             '人工可能要查半小时文档，它几十秒就能给出可用的版本；它对样板代码、样式细节、文案组织也极为擅长。', indent=True)
    add_para(doc,
             '但它的短板同样明确，而且往往出现在「最需要专业判断」的地方。本次至少有三次：'
             '其一，AI 把站点全年累计的净流量直接当成日均口径使用，得出了「单站一天净流入 1500 辆」的荒谬数字，'
             '是本人从量级常识上发现不对才得以修正；其二，AI 对 NOAA 气象文件的列结构判断错误，'
             '把新版列式 CSV 当成旧版长表解析，导致气温字段全部为空而程序不报错；'
             '其三，聚类时未考虑离群点对质心的拉扯，产生了两个几乎同名的簇。'
             '这三次错误的共同点是：代码能跑通、结果不报错、但统计含义是错的。', indent=True)
    add_para(doc,
             '这印证了一个判断：AI 可以承担「实现」，但「定义口径」和「验收结果是否合理」必须由人来做。'
             '对应用统计专业而言，这恰恰是我们的比较优势——判断一个数字在统计上是否说得通，'
             '比写出一段能跑的代码更难被替代。', indent=True)

    add_heading(doc, '5.4 学习体会', 2)
    add_para(doc,
             '做这个项目之前，我以为「统计分析」的终点是一份带 p 值的报告；做完之后才意识到，'
             '真正难的是让结论经得起追问。当使用者可以随手把 α 从 0.05 调到 0.01，'
             '当预测区间被明确画在图上，当残差诊断图就摆在结果旁边，'
             '任何一句「显著」「相关」「可预测」都必须先回答「凭什么」。这种被追问的压力，'
             '反过来逼我把每一个统计口径都想清楚——这大概是这次作业最大的收获。', indent=True)

    # ---------------- 补充材料 ----------------
    add_heading(doc, '补充材料：AI 协作与迭代改进', 1)
    add_para(doc,
             '下表记录了本项目中最关键的六轮 AI 协作。每一轮都遵循同样的结构：发现问题 → 提出要求 → '
             'AI 给出方案 → 本人判断取舍 → 验证效果。完整的交互记录见附件《AI 交互记录》。', indent=True)
    add_table(doc,
              ['轮次', '发现的问题', '向 AI 提出的要求', 'AI 的输出', '本人的判断与修改'],
              [['1', '纽约主城区单月数据近 1 GB，网络限速下无法下载',
                '「数据太大下不动，换一个规模更小但字段一致的公开数据集」',
                '建议改用同系统的泽西城子系统，并给出下载与校验脚本',
                '采纳。但要求补充断点续传与完整性校验，因为经验证发现 8 个月的文件被截断'],
               ['2', '站点净流量出现「单站日净流入 1500 辆」',
                '「这个量级不对，检查净流量的计算口径」',
                '承认把全年累计当日均，改为除以天数',
                '采纳。同时要求把站点表的表头改为「全年借出 / 净流（辆/日）」，避免读者误读'],
               ['3', '气象数据解析后气温字段全为空',
                '「NOAA 文件是带引号的新版列式 CSV，请按列序解析」',
                '改为按固定列索引读取，并对缺测值填 NaN',
                '采纳。补做一步「有气温记录天数」的打印，作为静默失败的哨兵'],
               ['4', 'K-means 产生两个几乎同名的簇，被单个枢纽站主导',
                '「聚类结果被离群点带偏了，怎么处理」',
                '建议先标准化再截断到 ±2.5σ，并给出按质心象限命名的规则',
                '采纳截断方案；命名规则改为「按象限 + 强弱后缀」，并人工核对每个簇的代表站点是否合理'],
               ['5', '页面依赖的 CDN 在部分网络下不可达',
                '「把第三方库本地化，保证离线可用」',
                '给出本地引入方案与文件清单',
                '采纳。同时给每个渲染模块加 try/catch，避免单点失败导致整页空白'],
               ['6', '报告初稿把「周末比工作日高」写成了通用结论',
                '「我的数据里周末更低，帮我核实并改写这段」',
                '指出这是该城市的通勤特征，并改写为带数字的对比句',
                '采纳。并要求在局限一节补充「结论不可外推到旅游城市」']],
              size=9.5,
              caption='表 4  AI 协作的关键迭代节点')

    add_para(doc,
             '从这六轮里可以看出一条规律：AI 在「第一版」上效率极高，但在「边界条件」和「口径正确性」上'
             '需要人来兜底。我逐渐形成的协作方式是——先让它快速给出可运行版本，再由我逐项核对数字的合理性，'
             '最后把我的核对结论反过来告诉它、要求它修正。这种「人对结论负责、AI 对实现负责」的分工，'
             '在整份作业里被反复验证是有效的。', indent=True)


# ------------------------------------------------------------------ 交互记录
def build_log(doc):
    doc.add_paragraph()
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run('《人工智能基础与应用》AI 交互记录')
    set_cn_font(r, '黑体', 'Times New Roman', 18, True)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run('作品：城市骑行脉搏 —— 共享单车需求分析与智能调度可视化平台')
    set_cn_font(r, '宋体', 'Times New Roman', 11)
    r.font.color.rgb = RGBColor(0x55, 0x55, 0x55)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run('姓名：余佳珅　　学号：26020040206　　班级：应统三班')
    set_cn_font(r, '宋体', 'Times New Roman', 11)
    r.font.color.rgb = RGBColor(0x55, 0x55, 0x55)

    add_heading(doc, '一、协作概况', 1)
    add_para(doc,
             '本项目的 AI 协作贯穿选题、数据、建模、前端与文档五个阶段，累计进行了多轮对话。'
             '下表按时间顺序记录其中的关键节点，每一条都标注了「问题—提示词—AI 输出—本人判断」，'
             '以便说明作品是如何从初稿逐步完善的。', indent=True)

    add_table(doc,
              ['阶段', '问题', '关键提示词（摘录）', 'AI 输出要点', '本人判断'],
              [['选题', '不知道该做什么题目',
                '「我是应用统计专业，想做一个共享单车网站，怎么把统计结合进去」',
                '给出「需求预测 + 调度」主线与六个模块的设计',
                '采纳主线，但把「统计实验室」提前为独立模块，突出专业属性'],
               ['数据', '主城区数据过大无法下载',
                '「s3 上的文件 370MB，网络只有 20KB/s，怎么办」',
                '建议换子系统、并发下载、断点续传',
                '采纳，并要求增加 Content-Length 校验'],
               ['数据', '8 个月压缩包损坏但脚本判定成功',
                '「下载显示 ok，但 pandas 打不开，帮我写完整性校验」',
                '给出 zipfile.testzip + 续传补齐脚本',
                '采纳，修好后重新生成了全部统计结果'],
               ['清洗', '气温字段全为空',
                '「NOAA 新版 CSV 带引号、一行一天，你的解析不对」',
                '改为按列序读取并处理缺测',
                '采纳，并加了「有气温记录天数」的日志'],
               ['统计', '净流量口径错误',
                '「单站日净流入 1500 辆不可能，检查口径」',
                '定位为全年累计未除以天数',
                '采纳，同时修正前端表头措辞'],
               ['统计', '聚类被离群点主导',
                '「两个簇名字一样，看看是不是被极端站点带偏」',
                '建议标准化后截断 ±2.5σ',
                '采纳，并人工核对了每簇代表站点'],
               ['前端', 'CDN 不可达导致白屏',
                '「把 echarts 和 leaflet 放本地」',
                '提供本地化方案',
                '采纳，另加 try/catch 兜底'],
               ['文档', '报告结构不会写',
                '「按课程模板帮我列一个五节大纲」',
                '按模板给出章节与要点',
                '采纳，但统计数字全部由本人从数据中重新核对后填入']],
              size=9.5,
              caption='表 1  关键交互节点')

    add_heading(doc, '二、三条经验', 1)
    add_para(doc, '① 提示词要给约束，而不只是给需求。「用 Python 处理这个 CSV」不如「用 pandas 处理，'
                  '注意这是带引号的列式 CSV、每天一行、缺测会是空字符串，输出要检查 2024 年是否有 366 天」。',
             indent=False)
    add_para(doc, '② 对 AI 的输出必须做「量级检查」。本项目三次最严重的错误，都不是语法错误，而是数值在常识上说不通。',
             indent=False)
    add_para(doc, '③ 把 AI 当作「实现者」而不是「决策者」。口径怎么定、结论能不能写、局限性在哪里，这些必须自己判断。',
             indent=False)

    add_heading(doc, '三、典型对话摘录', 1)
    add_para(doc, '【第 1 轮 · 选题】', bold=True, indent=False)
    add_para(doc, '我的提示词：「这是我人工智能基础与应用的作业要求，我现在想做一个网站关于共享单车方面的，'
                  '然后我的专业是应用统计的，可不可以结合一下呢」', indent=True)
    add_para(doc, 'AI 的输出：确认可以结合，并给出「需求预测 + 智能调度」主线、七个模块的设计、'
                  '以及统计方法与网站模块的对应关系表。', indent=True)
    add_para(doc, '我的判断：主线采纳；但要求把「统计实验室」独立成一页，'
                  '让使用者能自己跑检验，而不是只看结论——这是本作品区别于普通数据看板的关键。', indent=True)

    add_para(doc, '【第 2 轮 · 数据】', bold=True, indent=False)
    add_para(doc, '我的提示词：「数据太大下不动，换一个规模更小但字段一致的公开数据集，并保证能断点续传」', indent=True)
    add_para(doc, 'AI 的输出：改用 Citi Bike 泽西城子系统，给出多线程并发下载与续传脚本。', indent=True)
    add_para(doc, '我的判断：采纳。但发现 8 个月的压缩包在传输中被截断，而脚本只检查「文件是否大于 2 KB」就判定成功，'
                  '于是要求补写基于 Content-Length 与 zip 完整性的校验脚本，重新下载后才得到可用数据。', indent=True)

    add_para(doc, '【第 3 轮 · 统计口径】', bold=True, indent=False)
    add_para(doc, '我的提示词：「单站日净流入 1500 辆不可能，检查净流量的计算口径」', indent=True)
    add_para(doc, 'AI 的输出：定位到把全年所有早高峰记录加总后未除以天数，改为日均口径。', indent=True)
    add_para(doc, '我的判断：采纳，并同步把前端表头改为「全年借出 / 净流（辆/日）」，避免读者误读单位。', indent=True)

    add_heading(doc, '四、关于「完整记录」的说明', 1)
    add_para(doc,
             '本文件整理的是关键迭代节点，而非逐条流水账。完整的会话记录可从 AI 平台导出后作为附件一并提交；'
             '本文件的作用是标注「在哪里卡住、当时怎么问、我为什么这样改」，'
             '以便评阅时快速定位每个结论的形成过程。', indent=True)


def _save(doc, out):
    """目标文件被 Word 占用时，自动改存为 _v2 版本"""
    try:
        doc.save(out)
        print('saved', out, '%.1f KB' % (os.path.getsize(out) / 1024))
        return out
    except PermissionError:
        alt = out.replace('.docx', '_v2.docx')
        doc.save(alt)
        print('[注意] %s 正被占用（可能已在 Word 中打开），已改存为：\n        %s' % (out, alt))
        print('saved', alt, '%.1f KB' % (os.path.getsize(alt) / 1024))
        return alt


def main():
    doc = docx.Document(TEMPLATE)
    fix_style_font(doc, 'ReportBody', '宋体', 'Times New Roman', 12)
    fix_style_font(doc, 'ReportHeading1', '黑体', 'Times New Roman', 15, True)
    fix_style_font(doc, 'ReportHeading2', '黑体', 'Times New Roman', 13, True)
    build(doc)
    out = os.path.join(DOCS, '《人工智能基础与应用》实验报告.docx')
    _save(doc, out)

    log = docx.Document(TEMPLATE)
    clear_after(log, 0)
    fix_style_font(log, 'ReportBody', '宋体', 'Times New Roman', 12)
    fix_style_font(log, 'ReportHeading1', '黑体', 'Times New Roman', 15, True)
    build_log(log)
    out2 = os.path.join(DOCS, 'AI交互记录.docx')
    _save(log, out2)


if __name__ == '__main__':
    main()
