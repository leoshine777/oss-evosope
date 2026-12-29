# 系统架构设计

## 1. 设计目标

OSS-EvoScope 面向“本地、可复现、可扩展”的仓库演化分析，设计上遵循四条原则：

1. **单一数据源**：只读取 Git 提交历史，不依赖 GitHub API、不需要数据库；任何本地克隆都能分析。
2. **分层解耦**：采集、指标、编排、展示四层通过普通 dataclass / dict 通信，指标层是纯函数，便于单测与复用。
3. **昂贵操作只做一次**：提交历史解析结果按 HEAD 缓存为 JSONL，分析结果按仓库持久化为 JSON。
4. **离线优先**：前端 ECharts 静态资源随仓库分发，内网环境也能完整展示。

## 2. 分层结构

```text
┌──────────────────────────────────────────────────────────────┐
│ 表现层  Flask + Jinja2 + ECharts                              │
│  /  /repo/<name>  /compare  /api/repo/<name>  /healthz        │
├──────────────────────────────────────────────────────────────┤
│ 编排层  evoscope.analysis                                     │
│ analyze_repository() · save_analysis() · compare_analyses()   │
├──────────────────────────────────────────────────────────────┤
│ 指标层  evoscope.metrics（纯函数，无 I/O）                     │
│ activity · contributors · churn · quality · health            │
├──────────────────────────────────────────────────────────────┤
│ 采集层  evoscope.mining                                      │
│ GitRepository（git CLI 封装） · load_commits（解析 + 缓存）    │
└──────────────────────────────────────────────────────────────┘
```

### 2.1 采集层

`GitRepository` 封装 `git` 子进程调用，提供 `head_sha`、`commit_count`、`list_tags`、`info` 等只读能力，并通过 `-c core.quotepath=false` 保证中文路径不被转义。

`load_commits` 执行两次 `git log`：

1. 元数据：`--format=%x1e%H%x1f%an%x1f%ae%x1f%at%x1f%ct%x1f%P%x1f%s%x1f%b`；
2. 行统计：`--numstat --no-renames --format=%x1e%H`。

使用 `\x1e`（记录分隔符）与 `\x1f`（字段分隔符）避免提交信息中的换行、制表符破坏解析；`parse_numstat` 只按 `\n` 切分，因为 Python 的 `str.splitlines()` 会把 `\x1e` 也当作换行。

缓存文件为 `<repo>/.git/evoscope-cache/<name>-<head12>-full.jsonl`，以 HEAD 前 12 位区分版本；HEAD 变化自然失效，无需手动清理。

### 2.2 指标层

所有函数接收 `Iterable[Commit]`，返回可 JSON 序列化的 dict。指标之间不共享可变状态，因此可以按需组合、单独测试。`metrics/statistics.py` 提供基尼、巴士因子、Lorenz、稳健 z 分数、分位数等基础算法。

### 2.3 编排层

`analyze_repository` 的顺序为：仓库信息 → 提交历史 → 月度序列 → 活跃度 → 贡献者 → 变更 → 质量 → 健康度 → 语言构成。输出一个带 `schema_version` 的 JSON 文档，作为 Web、CLI、报告脚本的统一输入。

### 2.4 表现层

Flask 应用通过 `AnalysisStore` 惰性加载 `data/analysis/*.json`，以文件 mtime 作为缓存签名：新增或更新分析结果后，刷新页面即可看到，无需重启服务。

页面：

| 路由 | 说明 |
| --- | --- |
| `/` | 仓库卡片、健康度总览、关键统计 |
| `/repo/<name>` | KPI、活跃度、雷达、类型、Lorenz、热点、语言、贡献者、共变 |
| `/compare` | 多仓库指标表与散点图 |
| `/api/repos` | 仓库摘要列表 |
| `/api/repo/<name>` | 单仓库完整 JSON |
| `/api/repo/<name>/<section>` | 指定 section（overview/activity/monthly/...） |
| `/healthz` | 健康检查，返回已加载仓库数 |

## 3. 数据流

```text
Git 仓库
  │ git log（元数据 + numstat）
  ▼
list[Commit] ──缓存──▶ .git/evoscope-cache/*.jsonl
  │
  ├─▶ monthly_series ──▶ activity
  ├─▶ author_stats   ──▶ contributors
  ├─▶ file_stats     ──▶ churn / coupling / entropy
  └─▶ classify       ──▶ quality
                              │
                              ▼
                        health_score
                              │
                              ▼
                     data/analysis/<name>.json
                        │              │
                        ▼              ▼
                  Flask API        CLI compare / 报告图表
```

## 4. JSON 结构（schema_version = 1）

```json
{
  "schema_version": 1,
  "tool_version": "1.0.0",
  "generated_at": "2026-11-29T05:00:00+00:00",
  "elapsed_seconds": 2.4,
  "repo": {"name": "flask", "path": "...", "head": "...", "branch": "main", "commit_count": 5566, "tags": 45},
  "overview": {"commits_non_merge": 3832, "authors": 858, "span_years": 16.57, "languages": {"languages": []}},
  "activity": {"recent_12m_commits": 61, "bursts": [], "yearly": {}},
  "monthly": [{"month": "2010-04", "commits": 12, "insertions": 900, "deletions": 120, "authors": 4, "fix_commits": 2}],
  "contributors": {"gini": 0.749, "bus_factor_50": 3, "top_authors": [], "lorenz": []},
  "churn": {"top_files": [], "coupling": [], "entropy": {}},
  "quality": {"fix_ratio": 0.207, "category_counts": {}},
  "health": {"score": 53.4, "grade": "C", "dimensions": []}
}
```

字段只增不改；读取端通过 `schema_version` 校验，避免旧结果混入。

## 5. 可扩展点

- **新增指标**：在 `metrics/` 添加纯函数，在 `pipeline.analyze_repository` 中挂接，Web 端通过 `/api/repo/<name>/<section>` 直接消费。
- **新增数据源**：实现与 `GitRepository` 相同的最小接口（`info`、`run`、`head_sha`），即可接入 GitLab、Gitee 或裸仓库。
- **新增图表**：在 `web/static/app.js` 中注册渲染函数，模板增加容器即可；ECharts 主题集中在 `COLORS`/`FONT` 常量。
- **报告生成**：`scripts/` 下的脚本直接读取 `data/analysis/*.json`，无需启动 Web 服务。

## 6. 安全与隐私

- 只执行只读 Git 命令，不修改被分析仓库的工作区；
- 不访问网络，不上传代码或提交信息；
- Web 服务默认绑定 `127.0.0.1`，仓库名只作为 JSON 字典键查询，不拼接文件路径，避免路径穿越。
