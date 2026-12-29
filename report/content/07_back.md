# 参 考 文 献

[[REFS]]
[1] HASSAN A E. The road ahead for mining software repositories[C]//2008 Frontiers of Software Maintenance. Beijing: IEEE, 2008: 48-57.
[2] GOUSIOS G, SPINELLIS D. GHTorrent: GitHub's data from a firehose[C]//Proceedings of the 9th IEEE Working Conference on Mining Software Repositories. Zurich: IEEE, 2012: 12-21.
[3] KALLIAMVAKOU E, GOUSIOS G, BLINCOE K, et al. The promises and perils of mining GitHub[C]//Proceedings of the 11th Working Conference on Mining Software Repositories. Hyderabad: ACM, 2014: 92-101.
[4] MOCKUS A, FIELDING R T, HERBSLEB J D. Two case studies of open source software development: Apache and Mozilla[J]. ACM Transactions on Software Engineering and Methodology, 2002, 11(3): 309-346.
[5] HASSAN A E. Predicting faults using the complexity of code changes[C]//Proceedings of the 31st International Conference on Software Engineering. Vancouver: IEEE, 2009: 78-88.
[6] BIRD C, NAGAPPAN N, MURPHY B, et al. Don't touch my code! Examining the effects of ownership on software quality[C]//Proceedings of the 19th ACM SIGSOFT Symposium on the Foundations of Software Engineering. Szeged: ACM, 2011: 4-14.
[7] DABBISH L, STUART C, TSAY J, et al. Social coding in GitHub: transparency and collaboration in an open software repository[C]//Proceedings of the ACM 2012 Conference on Computer Supported Cooperative Work. Seattle: ACM, 2012: 1277-1286.
[8] RAY B, POSNETT D, DEVANBU P, et al. A large scale study of programming languages and code quality in GitHub[C]//Proceedings of the 22nd ACM SIGSOFT International Symposium on the Foundations of Software Engineering. Hong Kong: ACM, 2014: 155-165.
[9] COELHO J, VALENTE M T. Why modern open source projects fail[C]//Proceedings of the 2017 11th Joint Meeting on Foundations of Software Engineering. Paderborn: ACM, 2017: 186-196.
[10] DUEÑAS S, COSENTINO V, ROBLES G, et al. GrimoireLab: a toolset for software development analytics[J]. PeerJ Preprints, 2017, 5: e3096v1.
[11] The Linux Foundation. CHAOSS: community health analytics open source software[EB/OL]. (2026-10-01)[2026-11-20]. https://chaoss.community/metrics/.
[12] 梅宏, 王千祥, 张路, 等. 软件分析技术进展[J]. 计算机学报, 2009, 32(9): 1697-1710.
[13] Git. Git documentation[EB/OL]. (2026-10-01)[2026-11-20]. https://git-scm.com/doc.
[14] Pallets Projects. Flask documentation[EB/OL]. (2026-10-01)[2026-11-20]. https://flask.palletsprojects.com/.
[15] Apache Software Foundation. Apache ECharts[EB/OL]. (2026-10-01)[2026-11-20]. https://echarts.apache.org/.
[16] Python Software Foundation. unittest — unit testing framework[EB/OL]. (2026-10-01)[2026-11-20]. https://docs.python.org/3/library/unittest.html.
[17] GitHub. GitHub Actions documentation[EB/OL]. (2026-10-01)[2026-11-20]. https://docs.github.com/actions.
[18] Docker. Docker documentation[EB/OL]. (2026-10-01)[2026-11-20]. https://docs.docker.com/.
[19] GONZÁLEZ-BARAHONA J M, ROBLES G, HERRAIZ I, et al. Studying the laws of software evolution in a long-lived FLOSS project[J]. Journal of Software: Evolution and Process, 2014, 26(7): 589-612.
[20] ZHOU M, MOCKUS A. Who will stay in the FLOSS community? Modeling participant's initial behavior[J]. IEEE Transactions on Software Engineering, 2015, 41(1): 82-99.
[21] KOCH S. Software evolution in open source projects—a large-scale investigation[J]. Journal of Software Maintenance and Evolution: Research and Practice, 2007, 19(6): 361-382.
[[ENDREFS]]

# 附录A  源程序目录与运行说明

## A.1  目录结构

项目采用 Python 包结构，核心代码、测试、脚本与文档相互独立，便于按模块阅读和维护。主要目录如下：

[[CODEBLOCK:附录代码A.1  源程序目录结构]]
oss-evosope/
├── evoscope/                 # 核心 Python 包
│   ├── models.py             # Commit / FileChange / RepoInfo 等数据模型
│   ├── mining/               # Git 访问、历史解析与缓存
│   │   ├── gitrepo.py
│   │   └── history.py
│   ├── metrics/              # 活跃度、贡献者、变更、质量与健康度
│   │   ├── statistics.py
│   │   ├── activity.py
│   │   ├── contributors.py
│   │   ├── churn.py
│   │   └── quality.py
│   ├── analysis/             # 流水线编排、JSON 持久化与对比
│   │   └── pipeline.py
│   ├── web/                  # Flask 应用、模板与静态资源
│   │   ├── app.py
│   │   ├── templates/
│   │   └── static/
│   ├── cli.py                # 命令行入口
│   └── demo.py               # 合成演示仓库生成器
├── tests/                    # 66 个单元测试
│   ├── test_statistics.py
│   ├── test_history.py
│   ├── test_metrics.py
│   ├── test_pipeline.py
│   ├── test_web.py
│   └── test_cli.py
├── scripts/                  # 实验、图表与截图脚本
├── docs/                     # 架构、指标、协作规范与界面截图
├── data/analysis/            # 五个真实仓库的预置分析结果
├── .github/workflows/ci.yml  # GitHub Actions 持续集成
├── Dockerfile
├── Makefile
├── pyproject.toml
├── requirements.txt
├── README.md
└── LICENSE
[[ENDCODE]]

[[PAGEBREAK]]

## A.2  运行与复现

系统要求 Python 3.9 及以上版本与 Git 2.28 及以上版本。安装与运行命令如下：

[[CODEBLOCK:附录代码A.2  安装、分析与启动命令]]
# 1. 安装（建议使用虚拟环境）
python -m venv .venv
.venv\Scripts\activate            # Windows
source .venv/bin/activate          # Linux / macOS
pip install -e .

# 2. 生成合成仓库并完成一次演示分析
python -m evoscope demo

# 3. 分析单个仓库
python -m evoscope scan --repo D:\repos\flask --name flask --out data/analysis

# 4. 批量分析
python -m evoscope batch --repos-dir D:\repos --out data/analysis

# 5. 启动仪表盘
python -m evoscope serve --data data/analysis --port 8000

# 6. 运行测试
python -m unittest discover -s tests -t . -v

# 7. 复现实验图表
python scripts/run_experiment.py --repos-dir D:\repos
python scripts/make_figures.py
[[ENDCODE]]

## A.3  依赖清单

运行时依赖仅包含 Flask（版本不低于 2.2）；图表脚本额外依赖 matplotlib（版本不低于 3.6）；Issue 数据扩展可选依赖 requests。测试使用 Python 标准库 `unittest`，不引入额外框架。完整依赖见 `pyproject.toml` 与 `requirements.txt`。

# 致    谢

本课题的完成离不开《开源软件基础》课程各位老师的指导。课程对 Git、开源协作、许可证与社区治理的系统讲解，使我们能够从“会使用开源软件”走向“理解并分析开源软件”。感谢老师在选题、指标设计与报告规范方面提出的宝贵意见。

感谢小组四位成员在需求分析、编码实现、测试与报告撰写中的通力合作。从最初的需求讨论，到接口约定的反复修改，再到实验数据的交叉复核，每一次争论都让方案更清晰。感谢在开发过程中提供帮助的同学，他们试用仪表盘并反馈了许多界面与交互问题。

感谢 Flask、ECharts、Git、Python 等开源项目的维护者。本课题的每一行代码都建立在他们的工作之上；也正是这些项目的提交历史，构成了本文实验的数据基础。

最后，感谢家人与朋友在课程学习期间的理解与支持。



