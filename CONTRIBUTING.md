# 贡献指南

感谢参与 OSS-EvoScope！本文说明本地开发、测试与提交的约定。完整的分支与提交规范见 [docs/Git协作规范.md](docs/Git协作规范.md)。

## 开发环境

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
```

要求 Python 3.9+、Git 2.28+。

## 常用命令

```bash
# 运行全部单元测试
python -m unittest discover -s tests -t . -v

# 生成演示仓库并分析
python -m evoscope demo

# 启动开发服务器
python -m evoscope serve --data data/analysis --debug

# 静态检查（可选）
python -m compileall -q evoscope
```

## 提交前检查

1. 新增功能附带单元测试，且全部测试通过；
2. `python -m compileall -q evoscope` 无语法错误；
3. 公开 JSON 字段变化时同步更新 `docs/architecture.md` 与 `schema_version`；
4. 界面改动附带截图；
5. 提交信息符合 `<type>(<scope>): <subject>`。

## 新增指标的步骤

1. 在 `evoscope/metrics/` 下实现纯函数，输入 `Iterable[Commit]`，输出可 JSON 序列化的 dict；
2. 在 `evoscope/metrics/__init__.py` 导出；
3. 在 `evoscope/analysis/pipeline.py` 挂接到结果文档；
4. 在 `tests/test_metrics.py` 增加边界用例；
5. 更新 `docs/metrics.md` 的定义与公式。

## 报告问题

请使用 GitHub Issue 模板，附上操作系统、Python 版本、复现命令与完整错误信息。涉及被分析仓库的问题时，请说明是否为浅克隆（`git rev-parse --is-shallow-repository`）。

## 许可证

提交代码即表示同意以 [MIT License](LICENSE) 授权。
