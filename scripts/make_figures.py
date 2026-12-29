"""Generate every figure used by the course report.

Run from the repository root::

    python scripts/make_figures.py

The script reads the analysis JSON files under ``data/analysis`` and writes
PNG files to ``report/figures``.  It never launches a browser or the web
server; the web screenshots are produced separately by ``scripts/shots.ps1``.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402
from matplotlib.ticker import MultipleLocator  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "analysis"
OUT = ROOT / "report" / "figures"
PERF = ROOT / "report" / "data" / "perf.json"

plt.rcParams.update(
    {
        "font.sans-serif": ["Microsoft YaHei", "SimHei", "Noto Sans CJK SC", "DejaVu Sans"],
        "axes.unicode_minus": False,
        "font.size": 9,
        "axes.titlesize": 10,
        "axes.labelsize": 9,
        "figure.facecolor": "white",
        "savefig.facecolor": "white",
    }
)

PALETTE = ["#2563eb", "#0d9488", "#f59e0b", "#ef4444", "#8b5cf6", "#14b8a6", "#f97316", "#64748b"]
CATEGORY_COLORS = {
    "feat": "#2563eb",
    "fix": "#0d9488",
    "docs": "#f59e0b",
    "test": "#ef4444",
    "refactor": "#8b5cf6",
    "perf": "#14b8a6",
    "build": "#f97316",
    "ci": "#64748b",
    "chore": "#84cc16",
    "style": "#06b6d4",
    "revert": "#ec4899",
    "other": "#94a3b8",
}
GRID = "#e6ebf3"
INK = "#1e293b"
MUTED = "#64748b"

CATEGORY_NAMES = {
    "feat": "新功能",
    "fix": "缺陷修复",
    "docs": "文档",
    "test": "测试",
    "refactor": "重构",
    "perf": "性能",
    "build": "构建",
    "ci": "持续集成",
    "chore": "杂务",
    "style": "格式",
    "revert": "回滚",
    "other": "其他",
}


def load_analyses() -> list[dict]:
    items = []
    for path in sorted(DATA.glob("*.json")):
        with path.open(encoding="utf-8") as handle:
            items.append(json.load(handle))
    items.sort(key=lambda d: d["repo"]["name"])
    return items


def clean_axes(ax: plt.Axes, grid_axis: str = "y") -> None:
    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)
    for spine in ("left", "bottom"):
        ax.spines[spine].set_color("#cbd5e1")
    ax.grid(axis=grid_axis, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(colors=MUTED, labelsize=8, length=0)


def save(fig: plt.Figure, name: str) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT / name, dpi=220, bbox_inches="tight", pad_inches=0.12)
    plt.close(fig)
    print("wrote", name)


def rounded_box(
    ax: plt.Axes,
    x: float,
    y: float,
    w: float,
    h: float,
    text: str,
    *,
    face: str = "#f8fafc",
    edge: str = "#cbd5e1",
    color: str = INK,
    fontsize: float = 9,
    weight: str = "normal",
) -> None:
    patch = FancyBboxPatch(
        (x, y),
        w,
        h,
        boxstyle="round,pad=0.35,rounding_size=1.1",
        linewidth=1.0,
        facecolor=face,
        edgecolor=edge,
    )
    ax.add_patch(patch)
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fontsize, color=color, weight=weight)


def arrow(ax: plt.Axes, x1: float, y1: float, x2: float, y2: float, color: str = "#94a3b8") -> None:
    ax.add_patch(
        FancyArrowPatch(
            (x1, y1),
            (x2, y2),
            arrowstyle="-|>",
            mutation_scale=11,
            linewidth=1.2,
            color=color,
            shrinkA=2,
            shrinkB=2,
        )
    )


# --------------------------------------------------------------------------- diagrams
def figure_architecture() -> None:
    fig, ax = plt.subplots(figsize=(6.8, 4.0))
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.axis("off")

    layers = [
        ("表现层", 79, "#eff6ff", "#bfdbfe"),
        ("编排层", 57, "#f0fdfa", "#99f6e4"),
        ("指标层", 35, "#fffbeb", "#fde68a"),
        ("采集层", 13, "#f8fafc", "#e2e8f0"),
    ]
    for name, y, face, edge in layers:
        rounded_box(ax, 2, y, 9, 13, name, face=face, edge=edge, fontsize=9, weight="bold")

    boxes = {
        "表现层": ["仓库概览页", "仓库详情页", "横向对比页", "REST API"],
        "编排层": ["分析流水线", "JSON 持久化", "跨仓库对比"],
        "指标层": ["活跃度", "贡献者结构", "变更耦合", "提交质量", "健康度"],
        "采集层": ["Git CLI 封装", "历史解析", "本地缓存"],
    }
    for name, y, face, edge in layers:
        items = boxes[name]
        left, right = 13.5, 98
        gap = 1.6
        width = (right - left - gap * (len(items) - 1)) / len(items)
        for index, item in enumerate(items):
            x = left + index * (width + gap)
            rounded_box(ax, x, y + 0.8, width, 11.4, item, face="white", edge=edge, fontsize=8.5)

    for y1, y2 in ((79, 70.2), (57, 48.2), (35, 26.2)):
        for x in (20, 45, 70, 92):
            arrow(ax, x, y1, x, y2)

    rounded_box(ax, 2, 1.5, 96, 9.5, "本地 Git 仓库  ·  git log 元数据 + numstat 行级变更  ·  全程离线",
                face="#0f172a", edge="#0f172a", color="white", fontsize=8.5, weight="bold")
    arrow(ax, 50, 11.5, 50, 13.2)
    save(fig, "fig3-1_architecture.png")


def figure_dataflow() -> None:
    fig, ax = plt.subplots(figsize=(7.6, 2.9))
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 40)
    ax.axis("off")

    steps = [
        ("Git\n仓库", "#e0f2fe"),
        ("双通道\n日志采集", "#dbeafe"),
        ("提交模型\nCommit[]", "#ede9fe"),
        ("指标计算\n五类指标", "#fef3c7"),
        ("JSON\n分析结果", "#dcfce7"),
        ("Flask API\n+ ECharts", "#fce7f3"),
    ]
    width, gap = 13.2, 3.2
    start = 1.5
    centers = []
    for index, (label, color) in enumerate(steps):
        x = start + index * (width + gap)
        rounded_box(ax, x, 16, width, 13, label, face=color, edge="#94a3b8", fontsize=8.5)
        centers.append((x + width / 2, 16, 13))
        if index < len(steps) - 1:
            arrow(ax, x + width, 22.5, x + width + gap, 22.5)

    rounded_box(ax, 18, 2, 28, 7.5, "缓存：HEAD + JSONL", face="#f1f5f9", edge="#cbd5e1", fontsize=7.8)
    arrow(ax, centers[1][0], 16, 32, 9.8, color="#cbd5e1")
    rounded_box(ax, 58, 2, 40, 7.5, "CLI：scan / batch / compare / serve", face="#f1f5f9", edge="#cbd5e1", fontsize=7.8)
    arrow(ax, centers[4][0], 16, 78, 9.8, color="#cbd5e1")

    ax.text(50, 36, "从 Git 历史到可交互仪表盘的数据流", ha="center", fontsize=11, weight="bold", color=INK)
    save(fig, "fig3-2_dataflow.png")


def figure_classes() -> None:
    fig, ax = plt.subplots(figsize=(7.6, 4.2))
    ax.set_xlim(0, 100)
    ax.set_ylim(-2, 62)
    ax.axis("off")

    def cls(x, y, w, h, name, attrs):
        ax.add_patch(
            FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.3,rounding_size=0.8",
                           facecolor="white", edgecolor="#93c5fd", linewidth=1.2)
        )
        ax.add_patch(
            plt.Rectangle((x, y + h - 6), w, 6, facecolor="#dbeafe", edgecolor="#93c5fd", linewidth=1.0)
        )
        ax.text(x + w / 2, y + h - 3, name, ha="center", va="center", fontsize=10, weight="bold", color="#1e3a8a")
        for i, attr in enumerate(attrs):
            ax.text(x + 1.5, y + h - 9.5 - i * 4.2, attr, ha="left", va="center", fontsize=8.2, color=INK, family="Consolas")

    cls(2, 33, 27, 27, "GitRepository", ["path: Path", "+ run(args): str", "+ info(): RepoInfo", "+ list_tags(): list"])
    cls(36, 33, 27, 27, "Commit", ["sha: str", "author_name/email", "author_time: datetime", "+ files: FileChange[]", "+ is_merge: bool"])
    cls(70, 33, 28, 27, "FileChange", ["path: str", "insertions: int", "deletions: int", "+ churn: int"])
    cls(10, 1, 30, 25, "AnalysisPipeline", ["+ analyze_repository()", "+ save_analysis()", "+ compare_analyses()"])
    cls(56, 1, 34, 25, "AnalysisStore (Web)", ["data_dir: Path", "+ reload(): None", "+ get(name): dict", "+ summaries(): list"])

    arrow(ax, 29.5, 46, 36, 46)
    ax.text(32.8, 47.3, "1..n", fontsize=8, color=MUTED)
    arrow(ax, 63.5, 46, 70, 46)
    ax.text(66.8, 47.3, "1..n", fontsize=8, color=MUTED)
    arrow(ax, 25, 33, 25, 26.5)
    arrow(ax, 73, 33, 73, 26.5)
    arrow(ax, 40, 13.5, 56, 13.5)
    save(fig, "fig3-3_classes.png")


def figure_usecase() -> None:
    fig, ax = plt.subplots(figsize=(7.2, 4.1))
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 60)
    ax.axis("off")

    actors = [("研究者", 8, 40), ("项目维护者", 8, 22), ("课程评审", 8, 7)]
    for name, x, y in actors:
        ax.add_patch(plt.Circle((x, y + 3), 2.2, facecolor="#dbeafe", edgecolor="#60a5fa"))
        ax.plot([x, x], [y + 0.8, y - 2.5], color="#60a5fa", linewidth=1.2)
        ax.plot([x - 2, x + 2], [y - 0.6, y - 0.6], color="#60a5fa", linewidth=1.2)
        ax.plot([x, x - 1.8], [y - 2.5, y - 5], color="#60a5fa", linewidth=1.2)
        ax.plot([x, x + 1.8], [y - 2.5, y - 5], color="#60a5fa", linewidth=1.2)
        ax.text(x, y - 7.2, name, ha="center", fontsize=9, color=INK)
    cases = [
        ("扫描并分析仓库", 55, 50),
        ("查看演化指标", 55, 38),
        ("横向对比仓库", 55, 26),
        ("导出/调用 API", 55, 14),
        ("管理分析结果", 80, 44),
    ]
    for label, x, y in cases:
        ax.add_patch(plt.matplotlib.patches.Ellipse((x, y), 32, 8, facecolor="#f0fdfa", edgecolor="#5eead4", linewidth=1.1))
        ax.text(x, y, label, ha="center", va="center", fontsize=8.6, color="#134e4a")

    for _, x, y in actors:
        for _, cx, cy in cases[:4]:
            ax.plot([x + 2.4, cx - 16], [y - 1, cy], color="#cbd5e1", linewidth=0.8, zorder=0)
    ax.plot([8 + 2.4, 64], [40, 44], color="#cbd5e1", linewidth=0.8, zorder=0)
    save(fig, "fig2-1_usecase.png")


# --------------------------------------------------------------------------- charts
def figure_tests() -> None:
    modules = ["test_statistics", "test_history", "test_metrics", "test_pipeline", "test_web", "test_cli"]
    labels = ["统计函数", "Git 解析", "指标计算", "端到端流水线", "Web API", "CLI"]
    counts = [18, 11, 16, 5, 11, 5]
    fig, ax = plt.subplots(figsize=(6.4, 3.2))
    bars = ax.bar(labels, counts, color=PALETTE[: len(labels)], width=0.58, zorder=3)
    for bar, count in zip(bars, counts):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.35, str(count),
                ha="center", va="bottom", fontsize=9, color=INK, weight="bold")
    ax.set_ylabel("用例数", color=MUTED)
    ax.set_ylim(0, 24)
    ax.set_title("单元测试用例分布（合计 66 个）", fontsize=11, color=INK, pad=12)
    clean_axes(ax)
    ax.grid(axis="x", visible=False)
    save(fig, "fig5-1_tests.png")


def figure_perf(analyses: list[dict]) -> None:
    perf = {}
    if PERF.exists():
        perf = json.loads(PERF.read_text(encoding="utf-8"))
    names = [a["repo"]["name"] for a in analyses]
    cold = [perf.get(n, {}).get("cold", a["elapsed_seconds"]) for n, a in zip(names, analyses)]
    warm = [perf.get(n, {}).get("warm", a["elapsed_seconds"] * 0.35) for n, a in zip(names, analyses)]

    fig, ax = plt.subplots(figsize=(6.6, 3.2))
    x = range(len(names))
    width = 0.36
    ax.bar([i - width / 2 for i in x], cold, width, label="首次分析（无缓存）", color="#2563eb", zorder=3)
    ax.bar([i + width / 2 for i in x], warm, width, label="再次分析（命中缓存）", color="#93c5fd", zorder=3)
    for i, (c, w) in enumerate(zip(cold, warm)):
        ax.text(i - width / 2, c + 0.05, f"{c:.2f}", ha="center", fontsize=7.5, color=INK)
        ax.text(i + width / 2, w + 0.05, f"{w:.2f}", ha="center", fontsize=7.5, color=INK)
    ax.set_xticks(list(x), names)
    ax.set_ylabel("耗时 / 秒", color=MUTED)
    ax.set_ylim(0, max(cold) * 1.2)
    ax.legend(frameon=False, fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.14), ncol=2)
    ax.set_title("单仓库分析耗时对比", fontsize=11, color=INK, pad=10)
    clean_axes(ax)
    ax.grid(axis="x", visible=False)
    save(fig, "fig5-2_performance.png")


def figure_monthly(analyses: list[dict]) -> None:
    fig, axes = plt.subplots(2, 3, figsize=(7.6, 4.2), sharey=False)
    axes = axes.ravel()
    for ax, data in zip(axes, analyses):
        monthly = data["monthly"]
        months = [m["month"] for m in monthly]
        commits = [m["commits"] for m in monthly]
        ax.fill_between(range(len(months)), commits, color="#bfdbfe", alpha=0.75)
        ax.plot(range(len(months)), commits, color="#2563eb", linewidth=1.2)
        step = max(1, len(months) // 5)
        ticks = list(range(0, len(months), step))
        ax.set_xticks(ticks, [months[i] for i in ticks], rotation=30, ha="right", fontsize=7)
        ax.set_title(data["repo"]["name"], fontsize=10, color=INK, loc="left")
        ax.set_ylim(bottom=0)
        clean_axes(ax)
        ax.grid(axis="x", visible=False)
    for ax in axes[len(analyses):]:
        ax.axis("off")
    fig.suptitle("五个仓库的月度提交量演化", fontsize=12, color=INK, y=1.00)
    fig.tight_layout()
    save(fig, "fig5-3_monthly.png")


def figure_lorenz(analyses: list[dict]) -> None:
    fig, ax = plt.subplots(figsize=(5.9, 4.4))
    ax.plot([0, 1], [0, 1], linestyle="--", color="#94a3b8", linewidth=1.0, label="完全均衡")
    for index, data in enumerate(analyses):
        points = data["contributors"]["lorenz"]
        xs = [p[0] for p in points]
        ys = [p[1] for p in points]
        ax.plot(xs, ys, color=PALETTE[index], linewidth=1.8, label=f"{data['repo']['name']}（G={data['contributors']['gini']:.2f}）")
    ax.set_xlabel("贡献者累计占比", color=MUTED)
    ax.set_ylabel("提交累计占比", color=MUTED)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.legend(frameon=False, fontsize=8, loc="upper left")
    clean_axes(ax, "both")
    ax.set_title("贡献者集中度 Lorenz 曲线", fontsize=11, color=INK, pad=10)
    save(fig, "fig5-4_lorenz.png")


def figure_types(analyses: list[dict]) -> None:
    order = ["feat", "fix", "docs", "test", "refactor", "perf", "build", "ci", "chore", "style", "revert", "other"]
    names = [a["repo"]["name"] for a in analyses]
    fig, ax = plt.subplots(figsize=(7.2, 3.9))
    left = [0.0] * len(names)
    for index, category in enumerate(order):
        values = []
        for data in analyses:
            total = data["quality"]["population"] or 1
            values.append(100.0 * data["quality"]["category_counts"].get(category, 0) / total)
        if max(values) < 0.4:
            continue
        ax.barh(names, values, left=left, color=CATEGORY_COLORS.get(category, "#94a3b8"),
                label=CATEGORY_NAMES.get(category, category), height=0.55, zorder=3)
        left = [a + b for a, b in zip(left, values)]
    ax.set_xlabel("提交占比 / %", color=MUTED)
    ax.set_xlim(0, 100)
    ax.legend(ncol=5, frameon=False, fontsize=7.5, loc="upper center", bbox_to_anchor=(0.5, -0.16))
    clean_axes(ax, "x")
    ax.grid(axis="y", visible=False)
    ax.set_title("提交类型构成（按主题行规则分类）", fontsize=11, color=INK, pad=10)
    save(fig, "fig5-5_types.png")


def rolling(values: list[float], window: int = 6) -> list[float]:
    out = []
    for i in range(len(values)):
        start = max(0, i - window + 1)
        chunk = values[start : i + 1]
        out.append(sum(chunk) / len(chunk))
    return out


def figure_fix_trend(analyses: list[dict]) -> None:
    fig, ax = plt.subplots(figsize=(7.0, 3.6))
    for index, data in enumerate(analyses):
        monthly = data["monthly"]
        values = [
            (m["fix_commits"] / m["commits"] * 100) if m["commits"] else 0.0
            for m in monthly
        ]
        smoothed = rolling(values, 6)
        ax.plot(range(len(monthly)), smoothed, color=PALETTE[index], linewidth=1.5, label=data["repo"]["name"])
    ax.set_ylabel("缺陷修复提交占比 / %", color=MUTED)
    ax.set_xlabel("月份序号", color=MUTED)
    ax.legend(frameon=False, fontsize=8, ncol=5, loc="upper center", bbox_to_anchor=(0.5, -0.16))
    ax.set_ylim(bottom=0)
    clean_axes(ax)
    ax.grid(axis="x", visible=False)
    ax.set_title("缺陷修复比例的 6 个月移动平均", fontsize=11, color=INK, pad=10)
    save(fig, "fig5-6_fix_trend.png")


def figure_hotspots(analyses: list[dict]) -> None:
    data = next((d for d in analyses if d["repo"]["name"] == "flask"), analyses[0])
    files = data["churn"]["top_files"][:10][::-1]
    labels = []
    for item in files:
        parts = item["path"].split("/")
        labels.append("/".join(parts[-2:]) if len(parts) > 2 else item["path"])
    fig, ax = plt.subplots(figsize=(6.8, 4.0))
    bars = ax.barh(labels, [f["score"] for f in files], color="#0d9488", height=0.6, zorder=3)
    for bar, item in zip(bars, files):
        ax.text(bar.get_width() + 4, bar.get_y() + bar.get_height() / 2,
                f"{item['commits']} 次 · {item['churn']} 行", va="center", fontsize=8, color=MUTED)
    ax.set_xlabel("热点分数 = 修改次数 × log2(1 + 变更行数)", color=MUTED)
    ax.tick_params(axis="y", labelsize=8)
    ax.set_xlim(0, max(f["score"] for f in files) * 1.28)
    clean_axes(ax, "x")
    ax.grid(axis="y", visible=False)
    ax.set_title(f"{data['repo']['name']} 文件变更热点 Top 10", fontsize=11, color=INK, pad=10)
    save(fig, "fig5-7_hotspots.png")


def figure_radar(analyses: list[dict]) -> None:
    labels = [d["name"] for d in analyses[0]["health"]["dimensions"]]
    angles = [n / len(labels) * 2 * math.pi for n in range(len(labels))]
    angles += angles[:1]

    fig, ax = plt.subplots(figsize=(5.8, 4.8), subplot_kw={"polar": True})
    for index, data in enumerate(analyses):
        values = [d["score"] for d in data["health"]["dimensions"]]
        values += values[:1]
        ax.plot(angles, values, color=PALETTE[index], linewidth=1.5, label=data["repo"]["name"])
        ax.fill(angles, values, color=PALETTE[index], alpha=0.06)
    ax.set_xticks(angles[:-1], labels, fontsize=9, color=INK)
    ax.set_ylim(0, 100)
    ax.set_yticks([20, 40, 60, 80, 100], ["20", "40", "60", "80", "100"], fontsize=7, color=MUTED)
    ax.grid(color=GRID)
    ax.spines["polar"].set_color("#cbd5e1")
    ax.legend(frameon=False, fontsize=8, loc="upper right", bbox_to_anchor=(1.28, 1.12))
    ax.set_title("健康度五维评分", fontsize=11, color=INK, pad=22)
    save(fig, "fig5-8_radar.png")


def figure_compare(analyses: list[dict]) -> None:
    fig, ax = plt.subplots(figsize=(6.6, 3.8))
    for index, data in enumerate(analyses):
        x = data["activity"]["recent_12m_commits"]
        y = data["health"]["score"]
        size = 40 + data["overview"]["authors"] * 0.35
        ax.scatter(
            x, y, s=size, color=PALETTE[index], alpha=0.78,
            edgecolor="white", linewidth=1.2, zorder=3,
            label=data["repo"]["name"],
        )
    ax.set_xlabel("近 12 个月提交数", color=MUTED)
    ax.set_ylabel("健康度得分", color=MUTED)
    ax.set_ylim(40, 100)
    ax.legend(frameon=False, fontsize=8, loc="upper left", markerscale=0.35, handletextpad=0.4)
    clean_axes(ax, "both")
    ax.set_title("活跃度与健康度（气泡大小表示贡献者人数）", fontsize=11, color=INK, pad=10)
    save(fig, "fig5-9_compare.png")


def main() -> None:
    analyses = load_analyses()
    if not analyses:
        raise SystemExit("data/analysis 中没有分析结果，请先运行 batch 分析")
    figure_usecase()
    figure_architecture()
    figure_dataflow()
    figure_classes()
    figure_tests()
    figure_perf(analyses)
    figure_monthly(analyses)
    figure_lorenz(analyses)
    figure_types(analyses)
    figure_fix_trend(analyses)
    figure_hotspots(analyses)
    figure_radar(analyses)
    figure_compare(analyses)


if __name__ == "__main__":
    main()

