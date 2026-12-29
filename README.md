> **当前仓库状态（李响负责部分）**
>
> 本仓库当前仅包含组长李响负责的模块：Git 采集与缓存（`evoscope/mining/`）、分析编排与持久化（`evoscope/analysis/`）、命令行入口（`evoscope/cli.py`、`evoscope/demo.py`）以及共享数据模型（`evoscope/models.py`）。`metrics/`、`web/`、`tests/`、`report/`、实验数据和部署配置由其他组员在后续提交中补充；待这些模块合入后，下列安装与运行命令即可完整使用。

# OSS-EvoScope

> 开源软件仓库演化规律分析与可视化平台  
> Open-Source Repository Evolution Analysis Platform

[![CI](https://github.com/your-org/oss-evosope/actions/workflows/ci.yml/badge.svg)](https://github.com/your-org/oss-evosope/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/python-3.9%20%7C%203.10%20%7C%203.11%20%7C%203.12-3776AB.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

OSS-EvoScope 以本地 Git 仓库为数据源，自动提取提交历史与文件级变更，计算活跃度、贡献者结构、代码变更、维护质量与综合健康度等指标，并通过 Flask + ECharts 仪表盘进行交互式呈现。项目全程离线运行，不上传任何仓库数据。

## 功能特性

- **零侵入采集**：仅依赖 Git CLI，支持任意语言、任意规模的本地仓库；解析结果按 HEAD 缓存，重复分析秒级完成。
- **多维指标体系**：提交节奏、突发检测、贡献者基尼系数、巴士因子、Lorenz 曲线、文件热点、文件共变、变更熵、提交类型与缺陷修复占比。
- **可解释健康度**：活跃度、贡献者健康、维护规范性、代码稳定性、迭代节奏五维加权评分，权重与公式完全公开。
- **交互式仪表盘**：仓库总览、单仓库详情、跨仓库对比、REST API，图表随窗口自适应。
- **工程化交付**：66 个单元测试、GitHub Actions 持续集成、Docker 镜像、完整中文文档与 Git 协作规范。

## 界面预览

![仓库总览](docs/images/dashboard.png)

![仓库详情](docs/images/repo-detail.png)

## 快速开始

环境要求：Python 3.9+、Git 2.28+。

```bash
git clone https://github.com/your-org/oss-evosope.git
cd oss-evosope

python -m venv .venv
# Windows: .venv\Scripts\activate
source .venv/bin/activate

pip install -e .
```

生成一个合成演示仓库并完成首次分析：

```bash
python -m evoscope demo
python -m evoscope serve --data data/analysis --port 8000
```

浏览器访问 <http://127.0.0.1:8000>。

分析自己的仓库：

```bash
# 单个仓库
python -m evoscope scan --repo /path/to/repo --name my-repo --out data/analysis

# 批量分析某目录下的所有仓库
python -m evoscope batch --repos-dir /path/to/repos --out data/analysis

# 启动仪表盘
python -m evoscope serve --data data/analysis --port 8000
```

常用参数：

| 参数 | 说明 |
| --- | --- |
| `--meta-only` | 只读取提交元数据，不统计行级变更，速度更快 |
| `--no-cache` | 忽略已有缓存并重新解析 |
| `--cache DIR` | 指定缓存目录（默认写入 `<repo>/.git/evoscope-cache`） |
| `--format table\|json\|markdown` | `compare` 子命令的输出格式 |

## 指标体系

| 维度 | 指标 | 说明 |
| --- | --- | --- |
| 活跃度 | 月提交量、活跃天数、峰值月、突发月份、近 12 个月提交、同比增长 | 识别开发节奏与集中爆发 |
| 贡献者 | 作者数、提交份额、基尼系数、巴士因子（50%/80%）、Lorenz 曲线、新人/留存 | 衡量治理结构与关键人风险 |
| 变更 | 文件热点、Top10 变更占比、单次触碰比例、变更熵、文件共变（支持度/置信度/提升度） | 定位高维护成本模块 |
| 质量 | 提交类型分布、缺陷修复占比、回滚率、约定式提交比例、测试/文档触碰比例、大提交比例 | 反映维护规范性 |
| 健康度 | 活跃度 30% + 贡献者健康 25% + 维护规范 15% + 稳定性 15% + 迭代节奏 15% | 0–100 分，A/B/C/D 四级 |

完整定义与公式见 [docs/metrics.md](docs/metrics.md)。

## 系统架构

```text
┌─────────────┐   ┌──────────────┐   ┌──────────────┐   ┌─────────────┐
│  Git 仓库    │──▶│  mining 采集  │──▶│ metrics 指标  │──▶│ analysis    │
│  (本地磁盘)  │   │ git log/numstat│  │ 纯函数计算    │   │ 聚合 + 缓存  │
└─────────────┘   └──────────────┘   └──────────────┘   └──────┬──────┘
                                                                │ JSON
                                        ┌───────────────────────┴────────┐
                                        ▼                                ▼
                                 ┌─────────────┐                  ┌─────────────┐
                                 │ Flask REST  │─────────────────▶│ ECharts 仪表盘│
                                 └─────────────┘                  └─────────────┘
```

## 项目结构

```text
oss-evosope/
├── evoscope/
│   ├── mining/          # Git 访问与提交历史解析（含磁盘缓存）
│   ├── metrics/         # 活跃度、贡献者、变更、质量、健康度
│   ├── analysis/        # 流水线编排、JSON 持久化、跨仓库对比
│   ├── web/             # Flask 应用、Jinja2 模板、ECharts 前端
│   ├── cli.py           # scan / batch / serve / compare / demo
│   └── demo.py          # 合成演示仓库生成器
├── tests/               # 66 个 unittest 用例
├── scripts/             # 实验脚本、图表与截图生成
├── docs/                # 架构、指标定义、Git 协作规范
├── data/analysis/       # 预置的 5 个真实仓库分析结果
├── report/              # 大作业报告源文件、图表与生成脚本
├── team.json.example    # 团队信息模板（用于报告个人信息填充）
├── .github/workflows/   # GitHub Actions CI
├── Dockerfile
└── pyproject.toml
```

## 开发与测试

```bash
python -m unittest discover -s tests -t . -v
```

测试覆盖统计函数、Git 解析、指标计算、端到端流水线、CLI 与 Web API；测试使用临时合成仓库，不依赖网络。

## 数据说明

`data/analysis/` 中预置了对 Flask、Requests、tqdm、Black、Rich 五个真实开源仓库的分析结果（分析时间：2026 年 11 月）。重新分析只需执行：

```bash
git clone --depth 1 https://github.com/pallets/flask /tmp/flask
python -m evoscope scan --repo /tmp/flask --out data/analysis
```

> 注意：`--depth 1` 的浅克隆只包含最近一次提交，无法计算历史指标。请使用完整克隆。

## 团队分工

| 成员 | 角色 | 主要工作 |
| --- | --- | --- |
| 李响（组长） | 项目负责人 / 后端 | 需求分析与总体设计；Git 采集与缓存；流水线编排；进度与质量管理 |
| 姜佳彤 | 算法工程师 | 活跃度、贡献者、变更、质量指标；健康度模型；实验数据分析 |
| 张俐彤 | 前端 / 全栈 | Flask 应用与 REST API；Jinja2 模板；ECharts 图表与交互设计 |
| 孙小然 | 测试 / 交付 | 单元测试与集成测试；CI；Docker；实验脚本；报告排版与提交打包 |

详细分工与提交记录见 [docs/团队分工.md](docs/团队分工.md)。

## 许可证

本项目采用 [MIT License](LICENSE)。分析结果仅用于课程学习与研究，仓库版权归各自作者所有。

## 致谢

感谢大连理工大学《开源软件基础》课程对开源工具链与工程实践的引导；感谢 Flask、ECharts、Git 等开源项目提供的基础设施。

