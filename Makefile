.PHONY: help install demo test serve analyze clean docker

help:
	@echo "make install  - 安装运行依赖（pip install -e .）"
	@echo "make demo     - 生成合成仓库并分析"
	@echo "make test     - 运行全部单元测试"
	@echo "make serve    - 启动 Web 仪表盘 (http://127.0.0.1:8000)"
	@echo "make analyze  - 重新分析 data/raw 下的仓库"
	@echo "make docker   - 构建 Docker 镜像"

install:
	python -m pip install -e ".[dev]"

demo:
	python -m evoscope demo

test:
	python -m unittest discover -s tests -t . -v

serve:
	python -m evoscope serve --data data/analysis --port 8000

analyze:
	python -m evoscope batch --repos-dir data/raw --out data/analysis

docker:
	docker build -t oss-evosope:1.0.0 .

clean:
	python -c "import shutil, pathlib; [shutil.rmtree(p, ignore_errors=True) for p in pathlib.Path('.').rglob('__pycache__')]"
