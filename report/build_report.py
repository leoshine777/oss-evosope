"""Build the course report DOCX from Markdown-ish content and the DUT template.

Usage::

    python report/build_report.py            # build DOCX + update TOC + export PDF
    python report/build_report.py --no-word  # build DOCX only

The script uses the official ``大连理工大学本科生毕业设计模板.doc`` converted to
DOCX in ``_work/template.docx``.  It keeps the cover, section breaks and page
numbering of the template, replaces the abstract/TOC/body, and finally asks
Microsoft Word to update the table of contents and export a PDF.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

REPORT_DIR = Path(__file__).resolve().parent
REPO_DIR = REPORT_DIR.parent
PROJECT_DIR = REPO_DIR.parent
TEMPLATE = PROJECT_DIR / "_work" / "template.docx"
CONTENT_DIR = REPORT_DIR / "content"
FIG_DIR = REPORT_DIR / "figures"
OUT_DIR = PROJECT_DIR / "报告"
DOCX_PATH = OUT_DIR / "开源软件仓库演化规律分析平台_大作业报告.docx"
PDF_PATH = OUT_DIR / "开源软件仓库演化规律分析平台_大作业报告.pdf"

TITLE_CN = "开源软件仓库演化规律分析平台的设计与实现"
TITLE_EN = "Design and Implementation of an Open-Source Repository Evolution Analysis Platform"

SONG = "宋体"
HEI = "黑体"
TNR = "Times New Roman"
CONSOLAS = "Consolas"


# --------------------------------------------------------------------------- data
def load_data():
    analyses = []
    for path in sorted((REPO_DIR / "data" / "analysis").glob("*.json")):
        analyses.append(json.loads(path.read_text(encoding="utf-8")))
    order = ["flask", "requests", "tqdm", "black", "rich"]
    analyses.sort(key=lambda d: order.index(d["repo"]["name"]) if d["repo"]["name"] in order else 99)
    perf_path = REPORT_DIR / "data" / "perf.json"
    perf = json.loads(perf_path.read_text(encoding="utf-8")) if perf_path.exists() else {}
    return analyses, perf


def table_defs(analyses, perf):
    def row_for(data):
        return data

    t1_team = (
        "表1.1  团队成员与分工",
        ["成员", "角色", "主要模块", "主要工作"],
        [
            ["成员A", "组长 / 后端", "mining、analysis、cli", "需求分析与总体设计；Git 采集与缓存；流水线编排；进度与质量管理"],
            ["成员B", "算法工程师", "metrics", "活跃度、贡献者、变更、质量指标；健康度模型；实验数据分析"],
            ["成员C", "前端 / 全栈", "web", "Flask 应用与 REST API；Jinja2 模板；ECharts 图表与交互设计"],
            ["成员D", "测试 / 交付", "tests、scripts、docs", "单元测试与集成测试；CI；Docker；实验脚本；报告排版与提交打包"],
        ],
        [2.0, 2.8, 4.0, 7.2],
    )
    t2_stack = (
        "表2.1  系统技术栈",
        ["层次", "技术 / 工具", "版本", "用途"],
        [
            ["数据采集", "Git CLI", "2.28+", "读取提交历史与行级变更"],
            ["开发语言", "Python", "3.9+", "采集、指标、编排与 Web 服务"],
            ["Web 框架", "Flask", "2.2+", "路由、模板渲染、JSON API"],
            ["模板引擎", "Jinja2", "3.0+", "服务端页面渲染"],
            ["可视化", "Apache ECharts", "5.5", "趋势、雷达、Lorenz、饼图与散点"],
            ["测试", "unittest", "标准库", "66 个单元测试"],
            ["持续集成", "GitHub Actions", "—", "四版本测试与 CLI 冒烟"],
            ["容器化", "Docker", "24+", "镜像构建与部署"],
        ],
        [3.0, 4.0, 2.0, 7.0],
    )
    t2_func = (
        "表2.2  功能需求",
        ["编号", "需求名称", "说明", "优先级"],
        [
            ["FR1", "仓库扫描", "识别本地 Git 仓库，读取 HEAD、分支、标签与受控文件数", "M"],
            ["FR2", "历史解析", "双通道解析提交元数据与文件级增删行数，支持缓存", "M"],
            ["FR3", "活跃度分析", "月度提交序列、活跃天数、峰值月、突发检测、近 12 个月趋势", "M"],
            ["FR4", "贡献者分析", "作者聚合、基尼系数、巴士因子、Lorenz 曲线、Top-k 份额", "M"],
            ["FR5", "变更分析", "文件热点、变更熵、文件共变、语言构成", "M"],
            ["FR6", "质量分析", "提交类型、缺陷修复占比、回滚率、测试/文档触碰比例", "M"],
            ["FR7", "健康度评估", "五维加权评分与 A/B/C/D 等级", "M"],
            ["FR8", "可视化与 API", "三类页面、七个 REST 接口、响应式布局", "M"],
            ["FR9", "命令行与批量", "scan、batch、serve、compare、demo 子命令", "S"],
            ["FR10", "持久化与缓存", "JSON 结果持久化、JSONL 历史缓存、原子写入", "S"],
        ],
        [1.4, 3.2, 10.0, 1.8],
    )
    t2_nonfunc = (
        "表2.3  非功能需求",
        ["类别", "需求描述", "验收标准"],
        [
            ["性能", "单仓库首次分析应快速完成", "一万次提交以内 5 秒内完成；缓存命中 1 秒内完成"],
            ["可靠性", "异常输入不得导致进程崩溃", "空仓库、浅克隆、非 Git 目录、损坏缓存均有明确处理"],
            ["易用性", "一条命令完成分析，一条命令启动服务", "默认参数即可运行；界面 1280 像素宽无需横向滚动"],
            ["可移植性", "支持主流操作系统", "Windows、Linux、macOS 均可运行，仅依赖 Python 与 Git"],
            ["安全性", "只读访问、不联网、不泄露数据", "只执行只读 Git 命令；服务默认绑定 127.0.0.1"],
            ["可维护性", "模块解耦、测试充分、文档完整", "66 个单元测试通过；CI 四版本矩阵；文档覆盖架构与指标"],
        ],
        [2.6, 6.0, 7.4],
    )
    t3_modules = (
        "表3.1  功能模块划分",
        ["模块", "职责", "关键文件", "对外接口"],
        [
            ["采集模块", "Git 访问、历史解析、缓存与身份键", "mining/gitrepo.py、mining/history.py", "GitRepository、load_commits"],
            ["指标模块", "活跃度、贡献者、变更、质量与健康度", "metrics/*.py", "activity_summary、contributor_summary 等"],
            ["编排模块", "流水线组装、JSON 持久化、跨仓库对比", "analysis/pipeline.py", "analyze_repository、save_analysis、compare_analyses"],
            ["表现模块", "页面渲染、REST API、图表交互", "web/app.py、templates/、static/", "create_app、/api/*"],
            ["命令行模块", "参数解析、子命令分发、演示数据生成", "cli.py、demo.py", "evoscope scan/batch/serve/compare/demo"],
        ],
        [2.6, 5.2, 5.2, 5.0],
    )
    t3_data = (
        "表3.2  核心数据结构",
        ["数据结构", "主要字段", "说明"],
        [
            ["Commit", "sha、author_name/email、author_time、commit_time、parents、subject、body、files", "一次提交的完整信息，提供 is_merge、churn 等派生属性"],
            ["FileChange", "path、insertions、deletions", "一次提交中单个文件的增删行数"],
            ["RepoInfo", "name、path、head、branch、commit_count、first/last_commit_time、tags、tracked_files、is_shallow", "仓库轻量元信息"],
            ["AuthorStats", "key、name、commits、insertions、deletions、first/last_commit", "贡献者聚合结果"],
            ["FileStats", "path、commits、insertions、deletions、authors", "文件聚合结果"],
            ["MonthlyPoint", "month、commits、insertions、deletions、authors、fix_commits", "月度序列中的一个月"],
        ],
        [2.8, 8.2, 5.0],
    )
    t3_json = (
        "表3.3  分析结果 JSON 顶层字段",
        ["字段", "类型", "说明"],
        [
            ["schema_version", "int", "结果结构版本，当前为 1"],
            ["tool_version / generated_at / elapsed_seconds", "str / str / float", "工具版本、生成时间与分析耗时"],
            ["repo", "object", "仓库名称、路径、HEAD、分支、标签数、是否浅克隆"],
            ["overview", "object", "提交总数、非合并提交、作者数、文件数、首末提交、语言构成"],
            ["activity", "object", "月均、峰值、活跃天数、近 12 个月提交、增长率、突发月份"],
            ["monthly", "array", "逐月提交、增删行、作者数与修复提交数"],
            ["contributors", "object", "基尼系数、巴士因子、Lorenz 曲线、Top 作者、留存"],
            ["churn", "object", "热点文件、变更熵、文件共变"],
            ["quality", "object", "类型分布、修复占比、回滚率、测试/文档触碰比例"],
            ["health", "object", "五维得分、权重、总分与等级"],
        ],
        [4.6, 3.6, 7.8],
    )
    t3_metrics = (
        "表3.4  指标体系汇总",
        ["指标", "计算口径", "范围 / 单位"],
        [
            ["月提交量", "按作者时间归月，非合并提交计数", "次 / 月"],
            ["突发月份", "稳健 z ≥ 3.5 且月提交数 ≥ max(3, 2×中位数)", "月份列表"],
            ["基尼系数", "提交数分布的集中程度", "0–1"],
            ["巴士因子", "覆盖 50% 或 80% 提交所需作者数", "人"],
            ["Lorenz 曲线", "作者累计占比与提交累计占比", "0–1 曲线"],
            ["热点分数", "提交次数 × log2(1 + 变更行数)", "无量纲"],
            ["变更熵", "单次提交内文件行变更分布的香农熵", "bit"],
            ["文件共变", "支持度、置信度、提升度", "次数 / 0–1 / 倍数"],
            ["缺陷修复占比", "类型为 fix 的提交 / 非合并提交", "0–1"],
            ["健康度", "五维加权评分", "0–100，A–D"],
        ],
        [3.4, 9.2, 3.4],
    )
    t3_health = (
        "表3.5  健康度维度与权重",
        ["维度", "权重", "计算式", "含义"],
        [
            ["活跃度 A", "30%", "min(100, 100 × C12 / 200)", "近一年是否持续开发"],
            ["贡献者健康 B", "25%", "50 × (1 − G) + 50 × min(1, BF50 / 4)", "分布均衡与关键人风险"],
            ["维护规范性 M", "15%", "60 × min(1, r_test / 0.40) + 40 × min(1, r_doc / 0.20)", "测试与文档文化"],
            ["代码稳定性 S", "15%", "100 − 100 × (3 × r_revert + r_large)", "回滚与大提交越少越稳"],
            ["迭代节奏 R", "15%", "min(100, 100 × T24 / 8)", "近两年发布标签数"],
        ],
        [3.2, 1.8, 8.0, 3.0],
    )
    t3_api = (
        "表3.6  REST API 设计",
        ["方法", "路径", "说明", "返回"],
        [
            ["GET", "/api/repos", "仓库摘要列表", "repos、count"],
            ["GET", "/api/repo/<name>", "单仓库完整分析结果", "完整 JSON"],
            ["GET", "/api/repo/<name>/<section>", "指定 section", "overview/activity/monthly/contributors/churn/quality/health"],
            ["GET", "/api/compare", "跨仓库对比行", "rows、count"],
            ["GET", "/healthz", "服务健康检查", "status、repos"],
            ["GET", "/", "仓库总览页", "HTML"],
            ["GET", "/repo/<name>、/compare", "仓库详情页、对比页", "HTML"],
        ],
        [1.2, 4.8, 4.8, 5.0],
    )
    t4_env = (
        "表4.1  开发与运行环境",
        ["项目", "配置"],
        [
            ["操作系统", "Windows 11（开发）；Ubuntu 22.04 / macOS（CI 验证）"],
            ["Python", "3.11（开发）；3.9 / 3.10 / 3.12（CI 矩阵）"],
            ["Git", "2.45"],
            ["Web 框架", "Flask 3.x + Jinja2"],
            ["可视化", "Apache ECharts 5.5.1（本地静态资源）"],
            ["测试", "unittest（标准库），66 个用例"],
            ["持续集成", "GitHub Actions，四版本矩阵"],
            ["容器", "Docker，python:3.11-slim 基础镜像"],
        ],
        [4.0, 11.8],
    )
    t4_rules = (
        "表4.2  提交类型分类规则（节选）",
        ["类型", "关键词（节选）", "示例"],
        [
            ["fix", "fix、bug、crash、regression、issue、修复、修正", "fix: handle empty history"],
            ["docs", "doc、readme、docstring、typo、example、文档、注释", "docs: update quick start"],
            ["test", "test、pytest、coverage、mypy、测试、用例", "test: cover bus factor"],
            ["refactor", "refactor、rename、move、extract、remove、update、重构、重构", "refactor: extract git adapter"],
            ["feat", "add、implement、support、introduce、new、新增、实现", "feat(web): add repo selector"],
            ["build", "build、deps、bump、release、wheel、构建、依赖", "build: bump version"],
            ["chore", "chore、format、lint、ignore、license、杂项", "chore: tidy imports"],
            ["revert", "revert、rollback、回滚、撤销", "revert: revert feat(web)"],
        ],
        [2.4, 8.2, 5.2],
    )
    t4_cli = (
        "表4.3  命令行子命令",
        ["命令", "作用", "示例"],
        [
            ["scan", "分析单个仓库", "evoscope scan --repo /path/to/repo --out data/analysis"],
            ["batch", "批量分析目录下所有仓库", "evoscope batch --repos-dir /repos --out data/analysis"],
            ["serve", "启动 Web 仪表盘", "evoscope serve --data data/analysis --port 8000"],
            ["compare", "打印对比表 / JSON / Markdown", "evoscope compare --data data/analysis --format markdown"],
            ["demo", "生成合成仓库并分析", "evoscope demo"],
        ],
        [2.0, 6.2, 7.8],
    )
    t5_env = (
        "表5.1  测试环境",
        ["项目", "配置"],
        [
            ["处理器 / 内存", "Intel Core i7 / 16 GB"],
            ["操作系统", "Windows 11 专业版"],
            ["Python / Git", "Python 3.11.4 / Git 2.45.1"],
            ["浏览器", "Microsoft Edge（Chromium 内核）"],
            ["测试框架", "unittest（标准库）"],
            ["测试日期", "2026 年 11 月 29 日"],
        ],
        [4.0, 11.8],
    )
    t5_unit = (
        "表5.2  单元测试分布",
        ["测试文件", "覆盖内容", "用例数"],
        [
            ["test_statistics.py", "基尼、巴士因子、Lorenz、分位数、稳健 z、斜率", "18"],
            ["test_history.py", "元数据解析、numstat 解析、仓库信息、缓存", "11"],
            ["test_metrics.py", "活跃度、贡献者、变更、质量、健康度", "16"],
            ["test_pipeline.py", "端到端分析、空仓库、持久化、对比、meta-only", "5"],
            ["test_web.py", "首页、详情页、对比页、API、404、热加载", "11"],
            ["test_cli.py", "参数解析、scan、batch、compare、错误处理", "5"],
            ["合计", "—", "66"],
        ],
        [4.6, 9.4, 2.2],
    )
    t5_func = (
        "表5.3  功能测试用例（节选）",
        ["编号", "测试场景", "预期结果", "结果"],
        [
            ["FT1", "分析合成仓库", "生成 JSON，字段完整，提交数正确", "通过"],
            ["FT2", "批量分析两个仓库", "输出两个 JSON 文件", "通过"],
            ["FT3", "分析空仓库", "不崩溃，返回 0 提交、D 级", "通过"],
            ["FT4", "meta-only 模式", "churn 为 0，速度更快", "通过"],
            ["FT5", "缓存命中", "两次结果一致，缓存文件生成", "通过"],
            ["FT6", "损坏缓存", "自动重建，不中断分析", "通过"],
            ["FT7", "总览页渲染", "显示仓库卡片与健康度", "通过"],
            ["FT8", "详情页渲染", "显示 KPI、图表容器与表格", "通过"],
            ["FT9", "对比页渲染", "显示指标表与散点图", "通过"],
            ["FT10", "未知仓库 API", "返回 404 与 JSON 错误", "通过"],
            ["FT11", "未知 section", "返回 404 与 unknown_section", "通过"],
            ["FT12", "浅克隆仓库", "界面提示指标可能偏低", "通过"],
        ],
        [1.4, 6.0, 6.6, 1.8],
    )

    rows_perf = []
    for data in analyses:
        name = data["repo"]["name"]
        item = perf.get(name, {})
        cold = item.get("cold")
        warm = item.get("warm")
        speed = round(cold / warm, 2) if cold and warm else "—"
        rows_perf.append([
            name,
            f"{data['overview']['commits_non_merge']:,}",
            f"{cold:.2f}" if cold else "—",
            f"{warm:.2f}" if warm else "—",
            f"{speed}×" if speed != "—" else "—",
        ])
    t5_perf = (
        "表5.4  单仓库分析耗时",
        ["仓库", "非合并提交", "首次耗时 / s", "缓存耗时 / s", "加速比"],
        rows_perf,
        [3.4, 3.6, 3.6, 3.6, 2.6],
    )

    rows_repos = []
    domains = {"flask": "Web 框架", "requests": "HTTP 客户端", "tqdm": "进度条库", "black": "代码格式化", "rich": "终端渲染"}
    for data in analyses:
        name = data["repo"]["name"]
        rows_repos.append([
            name,
            domains.get(name, "—"),
            f"{data['overview']['commits_non_merge']:,}",
            f"{data['overview']['authors']:,}",
            f"{data['overview']['span_years']:.2f}",
            (data["overview"]["last_commit"] or "")[:10],
        ])
    t5_repos = (
        "表5.5  实验仓库基本信息",
        ["仓库", "领域", "非合并提交", "贡献者", "历史跨度 / 年", "最近提交"],
        rows_repos,
        [2.8, 4.0, 3.0, 2.8, 3.0, 3.0],
    )

    rows_identity = []
    for data in analyses:
        name = data["repo"]["name"]
        item = perf.get(name, {})
        emails = item.get("authors_email")
        names = item.get("authors_name")
        merged = (emails - names) if emails and names else "—"
        rows_identity.append([
            name,
            str(emails) if emails else "—",
            str(names) if names else "—",
            str(merged),
            f"{data['contributors']['gini']:.3f}",
            str(data["contributors"]["bus_factor_50"]),
            f"{data['contributors']['top1_share'] * 100:.1f}%",
        ])
    t5_identity = (
        "表5.6  作者身份消解与集中度",
        ["仓库", "邮箱身份", "姓名身份", "合并数", "基尼系数", "巴士因子", "Top-1 份额"],
        rows_identity,
        [2.8, 2.4, 2.4, 1.8, 2.6, 2.4, 2.8],
    )

    rows_health = []
    for data in analyses:
        dims = data["health"]["dimensions"]
        rows_health.append(
            [data["repo"]["name"]]
            + [f"{d['score']:.1f}" for d in dims]
            + [f"{data['health']['score']:.1f}", data["health"]["grade"]]
        )
    t5_health = (
        "表5.7  健康度分项得分",
        ["仓库", "活跃度", "贡献者健康", "维护规范", "代码稳定性", "迭代节奏", "总分", "等级"],
        rows_health,
        [2.6, 2.2, 2.4, 2.2, 2.4, 2.2, 1.8, 1.4],
    )

    return {
        "t1_team": t1_team,
        "t2_stack": t2_stack,
        "t2_func": t2_func,
        "t2_nonfunc": t2_nonfunc,
        "t3_modules": t3_modules,
        "t3_data": t3_data,
        "t3_json": t3_json,
        "t3_metrics": t3_metrics,
        "t3_health": t3_health,
        "t3_api": t3_api,
        "t4_env": t4_env,
        "t4_rules": t4_rules,
        "t4_cli": t4_cli,
        "t5_env": t5_env,
        "t5_unit": t5_unit,
        "t5_func": t5_func,
        "t5_perf": t5_perf,
        "t5_repos": t5_repos,
        "t5_identity": t5_identity,
        "t5_health": t5_health,
    }


# --------------------------------------------------------------------------- styles
def set_font(run, ascii_font=SONG, ea_font=SONG, size=12, bold=None, color=None):
    run.font.name = ascii_font
    run.font.size = Pt(size)
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.append(rfonts)
    rfonts.set(qn("w:ascii"), ascii_font)
    rfonts.set(qn("w:hAnsi"), ascii_font)
    rfonts.set(qn("w:eastAsia"), ea_font)
    if bold is not None:
        run.bold = bold
    if color is not None:
        run.font.color.rgb = RGBColor(*color)


def style_font(style, ascii_font, ea_font, size, bold=None):
    style.font.name = ascii_font
    style.font.size = Pt(size)
    if bold is not None:
        style.font.bold = bold
    rpr = style.element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.append(rfonts)
    rfonts.set(qn("w:ascii"), ascii_font)
    rfonts.set(qn("w:hAnsi"), ascii_font)
    rfonts.set(qn("w:eastAsia"), ea_font)


def ensure_style(doc, name, base="Normal"):
    try:
        return doc.styles[name]
    except KeyError:
        style = doc.styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
        style.base_style = doc.styles[base]
        return style


def setup_styles(doc):
    normal = doc.styles["Normal"]
    style_font(normal, TNR, SONG, 12)
    normal.paragraph_format.line_spacing = 1.25
    normal.paragraph_format.space_before = Pt(0)
    normal.paragraph_format.space_after = Pt(0)

    body = doc.styles["正文1"] if "正文1" in [s.name for s in doc.styles] else normal
    style_font(body, TNR, SONG, 12)
    body.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    body.paragraph_format.first_line_indent = Pt(24)
    body.paragraph_format.line_spacing = 1.25
    body.paragraph_format.space_before = Pt(0)
    body.paragraph_format.space_after = Pt(0)
    body.paragraph_format.widow_control = True

    h1 = doc.styles["Heading 1"]
    style_font(h1, HEI, HEI, 15, bold=False)
    h1.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
    h1.paragraph_format.space_before = Pt(0)
    h1.paragraph_format.space_after = Pt(11)
    h1.paragraph_format.line_spacing = 1.5
    h1.paragraph_format.keep_with_next = True

    h2 = doc.styles["Heading 2"]
    style_font(h2, HEI, HEI, 14, bold=False)
    h2.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
    h2.paragraph_format.space_before = Pt(10)
    h2.paragraph_format.space_after = Pt(0)
    h2.paragraph_format.line_spacing = 1.5
    h2.paragraph_format.keep_with_next = True

    h3 = doc.styles["Heading 3"]
    style_font(h3, HEI, HEI, 12, bold=False)
    h3.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
    h3.paragraph_format.space_before = Pt(10)
    h3.paragraph_format.space_after = Pt(0)
    h3.paragraph_format.line_spacing = 1.5
    h3.paragraph_format.keep_with_next = True

    caption = ensure_style(doc, "图表题注")
    style_font(caption, TNR, SONG, 10.5)
    caption.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    caption.paragraph_format.first_line_indent = Pt(0)
    caption.paragraph_format.line_spacing = 1.0
    caption.paragraph_format.space_before = Pt(4)
    caption.paragraph_format.space_after = Pt(6)

    code = ensure_style(doc, "代码清单")
    style_font(code, CONSOLAS, SONG, 8)
    code.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
    code.paragraph_format.first_line_indent = Pt(0)
    code.paragraph_format.line_spacing = 1.0
    code.paragraph_format.space_before = Pt(0)
    code.paragraph_format.space_after = Pt(0)

    code_caption = ensure_style(doc, "代码题注")
    style_font(code_caption, TNR, SONG, 10.5)
    code_caption.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
    code_caption.paragraph_format.first_line_indent = Pt(0)
    code_caption.paragraph_format.space_before = Pt(6)
    code_caption.paragraph_format.space_after = Pt(3)
    code_caption.paragraph_format.keep_with_next = True

    ref = doc.styles["参考文献正文"]
    style_font(ref, TNR, SONG, 10.5)
    ref.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    ref.paragraph_format.first_line_indent = Pt(0)
    ref.paragraph_format.left_indent = Pt(0)
    ref.paragraph_format.line_spacing = 1.25
    ref.paragraph_format.space_before = Pt(0)
    ref.paragraph_format.space_after = Pt(0)


# --------------------------------------------------------------------------- build
CITATION_RE = re.compile(r"(\*\*.+?\*\*|`[^`]+`|\[\d+(?:[-,]\d+)*\])")


def add_runs(paragraph, text, size=None):
    for token in CITATION_RE.split(text):
        if not token:
            continue
        if token.startswith("**") and token.endswith("**") and len(token) > 4:
            run = paragraph.add_run(token[2:-2])
            run.bold = True
            if size:
                run.font.size = Pt(size)
        elif token.startswith("`") and token.endswith("`") and len(token) > 2:
            run = paragraph.add_run(token[1:-1])
            set_font(run, CONSOLAS, SONG, (size or 12) - 2.5)
        elif re.fullmatch(r"\[\d+(?:[-,]\d+)*\]", token):
            run = paragraph.add_run(token)
            run.font.superscript = True
            if size:
                run.font.size = Pt(size)
        else:
            run = paragraph.add_run(token)
            if size:
                run.font.size = Pt(size)


def add_body_paragraph(doc, text):
    p = doc.add_paragraph(style="正文1")
    add_runs(p, text)
    return p


def add_bullet(doc, text):
    p = doc.add_paragraph(style="正文1")
    p.paragraph_format.left_indent = Pt(24)
    p.paragraph_format.first_line_indent = Pt(-12)
    add_runs(p, "• " + text)
    return p


def add_caption(doc, text, style="图表题注", keep_with_next=False):
    p = doc.add_paragraph(style=style)
    p.add_run(text)
    p.paragraph_format.keep_with_next = keep_with_next
    return p


def add_figure(doc, filename, caption, width_cm):
    path = FIG_DIR / filename
    if not path.exists():
        raise FileNotFoundError(f"缺少图片: {path}")
    doc.add_picture(str(path), width=Cm(float(width_cm)))
    pic_para = doc.paragraphs[-1]
    pic_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pic_para.paragraph_format.first_line_indent = Pt(0)
    pic_para.paragraph_format.space_before = Pt(6)
    pic_para.paragraph_format.space_after = Pt(2)
    pic_para.paragraph_format.keep_with_next = True
    add_caption(doc, caption, "图表题注", keep_with_next=False)


def shade_cell(cell, hex_color):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_color)
    tc_pr.append(shd)


def add_table(doc, table_def):
    caption, headers, rows, widths = table_def
    add_caption(doc, caption, "图表题注", keep_with_next=True)
    table = doc.add_table(rows=1, cols=len(headers))
    table.style = doc.styles["Table Grid"]
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = True

    size = 9 if len(headers) >= 7 else 10
    left_columns = {"说明", "主要工作", "覆盖内容", "计算式", "含义", "示例", "路径", "用途", "配置", "主要模块", "测试场景", "预期结果"}
    header_cells = table.rows[0].cells
    for index, header in enumerate(headers):
        cell = header_cells[index]
        cell.text = ""
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(2)
        p.paragraph_format.space_after = Pt(2)
        p.paragraph_format.line_spacing = 1.0
        run = p.add_run(header)
        set_font(run, TNR, SONG, size, bold=True)
        shade_cell(cell, "E8EEF7")
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER

    tr_pr = table.rows[0]._tr.get_or_add_trPr()
    tbl_header = OxmlElement("w:tblHeader")
    tbl_header.set(qn("w:val"), "true")
    tr_pr.append(tbl_header)

    for row_data in rows:
        cells = table.add_row().cells
        for index, value in enumerate(row_data):
            cell = cells[index]
            cell.text = ""
            p = cell.paragraphs[0]
            if index == 0 or headers[index] in left_columns:
                p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            else:
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_before = Pt(2)
            p.paragraph_format.space_after = Pt(2)
            p.paragraph_format.line_spacing = 1.0
            p.paragraph_format.first_line_indent = Pt(0)
            run = p.add_run(str(value))
            set_font(run, TNR, SONG, size)
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER

    if widths:
        total = sum(widths)
        scale = 15.8 / total if total > 15.8 else 1.0
        for row in table.rows:
            for index, width in enumerate(widths):
                row.cells[index].width = Cm(width * scale)

    # Keep the table on one page and repeat the header if it still splits.
    for row_index, row in enumerate(table.rows):
        tr_pr = row._tr.get_or_add_trPr()
        cant_split = OxmlElement("w:cantSplit")
        tr_pr.append(cant_split)
        if row_index < len(table.rows) - 1:
            for cell in row.cells:
                for paragraph in cell.paragraphs:
                    paragraph.paragraph_format.keep_with_next = True
    return table


def add_code_block(doc, lines, caption=None):
    if caption:
        add_caption(doc, caption, "代码题注", keep_with_next=True)
    p = doc.add_paragraph(style="代码清单")
    p.paragraph_format.keep_together = len(lines) <= 40
    p.paragraph_format.keep_with_next = False
    p_pr = p._p.get_or_add_pPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), "F6F8FA")
    p_pr.append(shd)
    for index, line in enumerate(lines):
        if index:
            p.add_run().add_break()
        run = p.add_run((line.replace("\t", "    ") if line else " "))
        set_font(run, CONSOLAS, SONG, 8)
    spacer = doc.add_paragraph(style="正文1")
    spacer.paragraph_format.first_line_indent = Pt(0)
    spacer.paragraph_format.space_after = Pt(0)
    spacer.paragraph_format.line_spacing = 1.0


def add_formula(doc, text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = Pt(0)
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(6)
    run = p.add_run(text)
    set_font(run, TNR, SONG, 11)


def add_heading(doc, text, level, first_h1=False):
    p = doc.add_paragraph(style=f"Heading {level}")
    p.add_run(text)
    if level == 1:
        p.paragraph_format.page_break_before = not first_h1
        if text.startswith("参 考") or text.startswith("致") or text.startswith("附录"):
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    return p


def read_markdown_files():
    files = sorted(CONTENT_DIR.glob("*.md"))
    if not files:
        raise SystemExit("没有找到 report/content/*.md")
    text = "\n".join(path.read_text(encoding="utf-8-sig") for path in files)
    return text.split("\n")


def build_content(doc, tables):
    lines = read_markdown_files()
    first_h1 = True
    in_refs = False
    in_codeblock = False
    codeblock_lines: list[str] = []
    codeblock_caption = ""

    for raw in lines:
        line = raw.rstrip("\n")
        if in_codeblock:
            if line.strip() == "[[ENDCODE]]":
                add_code_block(doc, codeblock_lines, codeblock_caption)
                in_codeblock = False
                codeblock_lines = []
                continue
            codeblock_lines.append(line)
            continue

        if in_refs:
            if line.strip() == "[[ENDREFS]]":
                in_refs = False
                continue
            if not line.strip():
                continue
            p = doc.add_paragraph(style="参考文献正文")
            run = p.add_run(line.strip())
            set_font(run, TNR, SONG, 10.5)
            continue

        if not line.strip():
            continue

        if line.startswith("[[FIG:"):
            body = line[len("[[FIG:") : -2]
            filename, caption, width = [part.strip() for part in body.split("|")]
            add_figure(doc, filename, caption, width)
            continue
        if line.startswith("[[TABLE:"):
            key = line[len("[[TABLE:") : -2].strip()
            if key not in tables:
                raise KeyError(f"未知表格: {key}")
            add_table(doc, tables[key])
            continue
        if line.startswith("[[CODE:"):
            body = line[len("[[CODE:") : -2]
            path_text, start, end, caption = [part.strip() for part in body.split("|")]
            source = (REPO_DIR / path_text).read_text(encoding="utf-8").split("\n")
            snippet = source[int(start) - 1 : int(end)]
            add_code_block(doc, snippet, caption)
            continue
        if line.startswith("[[CODEBLOCK:"):
            codeblock_caption = line[len("[[CODEBLOCK:") : -2].strip()
            in_codeblock = True
            codeblock_lines = []
            continue
        if line.startswith("[[FORMULA:"):
            add_formula(doc, line[len("[[FORMULA:") : -2])
            continue
        if line.startswith("[[REFS]]"):
            in_refs = True
            continue
        if line.strip() == "[[PAGEBREAK]]":
            doc.add_page_break()
            continue

        if line.startswith("### "):
            add_heading(doc, line[4:].strip(), 3)
        elif line.startswith("## "):
            add_heading(doc, line[3:].strip(), 2)
        elif line.startswith("# "):
            add_heading(doc, line[2:].strip(), 1, first_h1=first_h1)
            first_h1 = False
        elif line.startswith("- "):
            add_bullet(doc, line[2:].strip())
        else:
            add_body_paragraph(doc, line.strip())


# --------------------------------------------------------------------------- template surgery
def fill_paragraph(paragraph, text):
    if not paragraph.runs:
        paragraph.add_run(text)
        return
    paragraph.runs[0].text = text
    for run in paragraph.runs[1:]:
        run._element.getparent().remove(run._element)


def remove_template_notes(doc):
    """Delete the template's instructional text boxes and their empty paragraphs."""
    containers = [doc.element.body]
    for section in doc.sections:
        containers.extend([section.header._element, section.footer._element])

    for container in containers:
        for box in list(container.findall(".//" + qn("w:txbxContent"))):
            shape = box
            while shape is not None and shape.tag not in (qn("w:pict"), qn("w:drawing")):
                shape = shape.getparent()
            if shape is not None and shape.getparent() is not None:
                shape.getparent().remove(shape)


def fill_cover(doc):
    # The template keeps two empty spacer paragraphs before the university name;
    # the long English title makes the final line overflow to a new page.
    for index in (23, 22):
        element = doc.paragraphs[index]._p
        element.getparent().remove(element)

    paras = doc.paragraphs
    fill_paragraph(paras[4], TITLE_CN)
    fill_paragraph(paras[5], TITLE_EN)

    values = {
        15: "软件学院",
        16: "软件工程",
        17: "×××（组长）",
        18: "2023××××××",
        19: "×××",
        20: "×××",
        21: "2026 年 12 月",
    }
    for index, value in values.items():
        p = paras[index]
        underlined = [r for r in p.runs if r.underline]
        run = underlined[-1] if underlined else p.runs[-1]
        run.text = value + " " * max(0, 20 - len(value))


def replace_header(doc):
    for section in doc.sections[1:]:
        for paragraph in section.header.paragraphs:
            if paragraph.text.strip():
                fill_paragraph(paragraph, TITLE_CN)
                for run in paragraph.runs:
                    set_font(run, TNR, SONG, 9)


def clear_body(doc):
    """Remove everything after the last front-matter section break."""
    body = doc.element.body
    section_breaks = []
    for paragraph in doc.paragraphs:
        p_pr = paragraph._p.pPr
        if p_pr is not None and p_pr.find(qn("w:sectPr")) is not None:
            section_breaks.append(paragraph._p)
    if not section_breaks:
        raise RuntimeError("模板结构异常：未找到正文前的分节符")
    toc_end = section_breaks[-1]
    started = False
    for child in list(body.iterchildren()):
        if child is toc_end:
            started = True
            continue
        if started and child.tag != qn("w:sectPr"):
            body.remove(child)


def reset_toc(doc):
    """Replace the template's cached TOC result with a fresh TOC field."""
    body = doc.element.body
    title = None
    for paragraph in doc.paragraphs:
        text = paragraph.text.replace(" ", "").strip()
        if text == "目录":
            title = paragraph._p
            break
    if title is None:
        raise RuntimeError("模板结构异常：未找到目录标题")

    end = None
    seen_title = False
    for child in body.iterchildren():
        if child is title:
            seen_title = True
            continue
        if seen_title and child.tag == qn("w:p"):
            p_pr = child.find(qn("w:pPr"))
            if p_pr is not None and p_pr.find(qn("w:sectPr")) is not None:
                end = child
                break
    if end is None:
        raise RuntimeError("模板结构异常：未找到目录分节符")

    # Delete the cached TOC paragraphs between the title and the section break.
    started = False
    for child in list(body.iterchildren()):
        if child is title:
            started = True
            continue
        if not started:
            continue
        if child is end:
            break
        if child.tag == qn("w:p"):
            body.remove(child)

    p = doc.add_paragraph(style="Normal")
    end.addprevious(p._p)
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)

    begin_run = p.add_run()
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    begin_run._r.append(begin)

    instr_run = p.add_run()
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = ' TOC \\o "1-3" \\h \\z \\u '
    instr_run._r.append(instr)

    sep_run = p.add_run()
    sep = OxmlElement("w:fldChar")
    sep.set(qn("w:fldCharType"), "separate")
    sep_run._r.append(sep)

    p.add_run("目录将在文档打开时自动生成")

    end_run = p.add_run()
    finish = OxmlElement("w:fldChar")
    finish.set(qn("w:fldCharType"), "end")
    end_run._r.append(finish)


def fill_abstracts(doc):
    # Chinese abstract: paragraphs 29..35 are template instructions.
    for index in range(35, 28, -1):
        element = doc.paragraphs[index]._p
        element.getparent().remove(element)

    abstract_lines = [
        "开源软件已成为数字基础设施的重要组成部分，其协作过程在 Git 提交历史中留下了完整痕迹。针对现有仓库分析工具依赖在线平台、指标碎片化、部署成本高的问题，本文设计并实现了一个面向本地 Git 仓库的演化分析平台 OSS-EvoScope。平台采用元数据与行级变更双通道解析，构建统一的提交模型，并计算活跃度、贡献者结构、代码变更、提交质量与迭代节奏五类指标；引入基尼系数、巴士因子、Lorenz 曲线、变更熵、文件共变与稳健 z 分数等模型；将多维指标聚合为可解释的加权健康度评分，并以 Flask 与 ECharts 提供交互式仪表盘和 REST API。系统在 Flask、Requests、tqdm、Black、Rich 五个真实仓库上完成实验，共分析 16 460 次非合并提交与 2 719 名贡献者。结果表明：平台能够识别“早期爆发—后期收敛”“持续活跃—周期放量”“长尾波动—偶发爆发”三类演化形态；能够发现巴士因子为 1 的治理风险；健康度评分区分了“高活跃但贡献集中”与“低活跃但稳定维护”的项目。单仓库首次分析在 2.5 秒内完成，缓存命中后约 1 秒；66 个单元测试全部通过。",
    ]
    anchor = doc.paragraphs[29]
    for text in abstract_lines:
        p = anchor.insert_paragraph_before(style="正文1")
        add_runs(p, text)

    keywords = doc.paragraphs[36] if len(doc.paragraphs) > 36 else None
    # Keywords paragraph is the first Normal paragraph after the abstract text.
    for p in doc.paragraphs:
        if p.text.startswith("关键词："):
            fill_paragraph(p, "关键词：开源软件；仓库挖掘；软件演化；健康度评估；数据可视化")
            break

    # English abstract: locate heading "Abstract" and remove instructions until Key Words.
    start = None
    for index, p in enumerate(doc.paragraphs):
        if p.text.strip() == "Abstract":
            start = index
            break
    if start is not None:
        to_remove = []
        for p in doc.paragraphs[start + 1 :]:
            if p.text.startswith("Key Words"):
                break
            if p.text.strip():
                to_remove.append(p)
        for p in to_remove:
            p._p.getparent().remove(p._p)
        anchor = doc.paragraphs[start + 1]
        english = (
            "Open-source software has become critical digital infrastructure, and its collaboration process leaves "
            "a complete trace in Git history. Existing repository analytics tools either depend on online platforms "
            "or provide fragmented metrics that are hard to reproduce. This paper designs and implements OSS-EvoScope, "
            "an offline evolution analytics platform for local Git repositories. A dual-channel parser extracts commit "
            "metadata and line-level changes into a unified commit model, on top of which five metric families are "
            "computed: activity, contributor structure, code churn, commit quality, and release cadence. The platform "
            "employs the Gini coefficient, bus factor, Lorenz curve, change entropy, file co-change mining, and robust "
            "z-scores, and aggregates them into an explainable weighted health score. A Flask and ECharts dashboard, "
            "together with a REST API, presents the results interactively. Experiments on five real repositories "
            "(Flask, Requests, tqdm, Black, and Rich) cover 16,460 non-merge commits and 2,719 contributors. The "
            "results reveal three evolution patterns, identify projects with a bus factor of one, and distinguish "
            "high-activity but concentrated projects from low-activity but stable ones. A single repository is analyzed "
            "in under 2.5 seconds, about one second with a warm cache, and all 66 unit tests pass."
        )
        p = anchor.insert_paragraph_before(style="正文1")
        add_runs(p, english)
        for p in doc.paragraphs:
            if p.text.startswith("Key Words"):
                fill_paragraph(p, "Key Words: open-source software; repository mining; software evolution; health assessment; data visualization")
                break


def set_doc_properties(doc):
    props = doc.core_properties
    props.title = TITLE_CN
    props.subject = "开源软件基础课程大作业报告"
    props.author = "OSS-EvoScope 小组"
    props.keywords = "开源软件；仓库挖掘；软件演化；健康度；Flask；ECharts"
    props.comments = "大连理工大学《开源软件基础》课程大作业"


def finalize_with_word(docx_path: Path, pdf_path: Path):
    import pythoncom
    import win32com.client

    pythoncom.CoInitialize()
    word = None
    try:
        word = win32com.client.DispatchEx("Word.Application")
        word.Visible = False
        word.DisplayAlerts = 0
        document = word.Documents.Open(str(docx_path))
        if document.TablesOfContents.Count:
            document.TablesOfContents(1).Update()
        document.Fields.Update()
        document.Repaginate()
        document.SaveAs2(str(docx_path), 16)
        document.ExportAsFixedFormat(str(pdf_path), 17)
        document.Close(0)
    finally:
        if word is not None:
            word.Quit()
        pythoncom.CoUninitialize()


def main() -> int:
    analyses, perf = load_data()
    tables = table_defs(analyses, perf)
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    doc = Document(str(TEMPLATE))
    setup_styles(doc)
    remove_template_notes(doc)
    fill_abstracts(doc)
    clear_body(doc)
    reset_toc(doc)
    fill_cover(doc)
    replace_header(doc)
    build_content(doc, tables)
    set_doc_properties(doc)
    doc.save(str(DOCX_PATH))
    print(f"DOCX written: {DOCX_PATH}")

    if "--no-word" not in sys.argv:
        finalize_with_word(DOCX_PATH, PDF_PATH)
        print(f"PDF written: {PDF_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
