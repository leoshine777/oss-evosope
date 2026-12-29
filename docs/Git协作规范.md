# Git 协作规范

本规范面向四人小组，目标是在保证 `main` 随时可演示的前提下，让每一次提交都能清楚追溯到“谁、为什么、改了什么”。

## 1. 分支模型

```text
main        ●────────●────────────●────────●   （保护分支，只接受 PR）
             \      /              \      /
dev           ●────●────●────●──────●────●     （集成分支，每日构建）
               \       /     \        /
feature/*       ●─────●       ●──────●          （功能分支，短生命周期）
hotfix/*                         ●────●         （紧急修复，直接合入 main 后回合并 dev）
```

- `main`：可演示、可交付；每次合并打 tag。
- `dev`：集成分支，CI 必须通过。
- `feature/<scope>-<topic>`：如 `feature/metrics-bus-factor`，生命周期不超过 1 周。
- `fix/<issue>-<topic>`：如 `fix/12-empty-history`。

命名全部小写，单词用连字符，禁止中文与空格。

## 2. 提交信息

格式：

```text
<type>(<scope>): <subject>

<body 可选，说明动机与影响>

<footer 可选，如 Closes #12>
```

`type` 取值：

| type | 含义 | 示例 |
| --- | --- | --- |
| feat | 新功能 | `feat(web): add repository comparison page` |
| fix | 缺陷修复 | `fix(mining): handle empty repositories` |
| docs | 文档 | `docs(metrics): define bus factor` |
| test | 测试 | `test(metrics): cover gini edge cases` |
| refactor | 重构（不改行为） | `refactor(analysis): extract cache writer` |
| perf | 性能 | `perf(history): cache parsed commits` |
| build | 构建/依赖 | `build: pin flask to 3.x` |
| ci | 持续集成 | `ci: add python 3.12 to matrix` |
| chore | 杂务 | `chore: ignore local analysis cache` |
| revert | 回滚 | `revert: revert feat(web) ...` |

要求：

1. 主题行不超过 72 个字符，使用祈使句，结尾不加句号；
2. 一个提交只做一件事；格式化、重命名与逻辑修改分开提交；
3. 禁止 `update`、`fix bug`、`123` 之类的无信息提交；
4. 正文说明“为什么”，必要时给出复现步骤或性能数据。

## 3. 日常流程

```bash
# 1. 同步集成分支
git switch dev
git pull --rebase origin dev

# 2. 开功能分支
git switch -c feature/metrics-bus-factor

# 3. 开发并小步提交
git add evoscope/metrics/statistics.py tests/test_statistics.py
git commit -m "feat(metrics): add bus factor calculation"

# 4. 推送并创建 PR（目标 dev）
git push -u origin feature/metrics-bus-factor

# 5. 评审通过后 squash merge，删除远端分支
```

PR 描述模板要求填写：变更内容、关联 Issue、验证方式、截图（界面变更）、风险与回滚方案。

## 4. 代码评审清单

- [ ] 是否有对应的 Issue / 需求？
- [ ] 新增逻辑是否有单元测试？边界条件（空仓库、单作者、全零序列）是否覆盖？
- [ ] 是否修改了公开的 JSON 字段？若修改，`schema_version` 是否升级？
- [ ] 是否引入新的第三方依赖？是否必要、许可证是否兼容？
- [ ] 是否有硬编码路径、调试输出、密钥？
- [ ] 文档与注释是否同步？
- [ ] CI 是否全绿？

## 5. Issue 规范

- 标题：`[模块] 简述`，如 `[web] 仓库卡片在 720px 下溢出`。
- 内容：现象、复现步骤、期望行为、环境信息、截图。
- 标签：`bug` / `enhancement` / `docs` / `good first issue`。
- 关闭：PR 中使用 `Closes #<id>` 自动关闭。

## 6. 版本与发布

采用语义化版本 `MAJOR.MINOR.PATCH`：

- `v0.x`：课程开发阶段；
- `v1.0.0`：功能完整、CI 全绿、报告定稿；
- 发布时在 GitHub Releases 填写变更摘要与升级说明。

## 7. 冲突与回滚

- 冲突：功能分支作者先 `git rebase origin/dev`，逐块解决后 `git rebase --continue`；不得直接 force push 到 `main`/`dev`。
- 回滚：优先 `git revert <sha>` 生成可追溯的反向提交；禁止对已推送的公共分支执行 `reset --hard`。
- 事故处理：在 Issue 中记录时间线、影响范围、根因与改进项。

## 8. 大文件与敏感信息

- 不提交虚拟环境、缓存、分析中间产物（见 `.gitignore`）。
- 不提交 token、邮箱密码、个人隐私数据。
- 预置的 `data/analysis/*.json` 只包含公开仓库的提交统计，不含源码内容。
