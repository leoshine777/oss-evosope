"""Command line interface for OSS-EvoScope."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .analysis import (
    analyze_repository,
    compare_analyses,
    load_analysis_dir,
    save_analysis,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="evoscope",
        description="OSS-EvoScope · 开源软件仓库演化规律分析平台",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    scan = sub.add_parser("scan", help="分析单个 Git 仓库")
    scan.add_argument("--repo", required=True, help="本地 Git 仓库路径")
    scan.add_argument("--name", help="展示名称（默认使用目录名）")
    scan.add_argument("--out", default="data/analysis", help="分析结果输出目录")
    scan.add_argument("--cache", help="历史解析缓存目录（默认为 .git/evoscope-cache）")
    scan.add_argument("--meta-only", action="store_true", help="只读取提交元数据，不统计行变更")
    scan.add_argument("--no-cache", action="store_true", help="忽略并重建缓存")
    scan.add_argument("--quiet", action="store_true", help="不打印摘要")

    batch = sub.add_parser("batch", help="批量分析目录下的所有 Git 仓库")
    batch.add_argument("--repos-dir", required=True, help="包含多个仓库的父目录")
    batch.add_argument("--out", default="data/analysis", help="分析结果输出目录")
    batch.add_argument("--cache", help="历史解析缓存目录")
    batch.add_argument("--meta-only", action="store_true", help="只读取提交元数据")
    batch.add_argument("--include", nargs="*", help="仅分析这些目录名")
    batch.add_argument("--exclude", nargs="*", default=[], help="跳过这些目录名")
    batch.add_argument("--continue-on-error", action="store_true", help="单个仓库失败后继续")

    serve = sub.add_parser("serve", help="启动 Web 仪表盘")
    serve.add_argument("--data", default="data/analysis", help="分析结果目录")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8000)
    serve.add_argument("--debug", action="store_true")

    compare = sub.add_parser("compare", help="打印多仓库对比表")
    compare.add_argument("--data", default="data/analysis", help="分析结果目录")
    compare.add_argument("--format", choices=["table", "json", "markdown"], default="table")

    demo = sub.add_parser("demo", help="生成一个合成仓库并完成一次演示分析")
    demo.add_argument("--dest", default="examples/demo-repo", help="合成仓库目录")
    demo.add_argument("--out", default="data/analysis", help="分析结果输出目录")

    return parser


def _print_summary(result: dict) -> None:
    overview = result["overview"]
    health = result["health"]
    print(
        f"  {result['repo']['name']}: {overview['commits_non_merge']} commits, "
        f"{overview['authors']} authors, {overview['span_years']} years, "
        f"health {health['score']} ({health['grade']})"
    )


def cmd_scan(args: argparse.Namespace) -> int:
    result = analyze_repository(
        args.repo,
        name=args.name,
        cache_dir=args.cache,
        with_stats=not args.meta_only,
        use_cache=not args.no_cache,
    )
    target = save_analysis(result, args.out)
    if not args.quiet:
        print(f"分析完成，用时 {result['elapsed_seconds']}s")
        _print_summary(result)
        print(f"结果已写入 {target}")
    return 0


def cmd_batch(args: argparse.Namespace) -> int:
    root = Path(args.repos_dir)
    if not root.exists():
        print(f"目录不存在: {root}", file=sys.stderr)
        return 1
    candidates = [
        p
        for p in sorted(root.iterdir())
        if p.is_dir() and (p / ".git").exists() and not p.name.startswith(".")
    ]
    if args.include:
        wanted = set(args.include)
        candidates = [p for p in candidates if p.name in wanted]
    if args.exclude:
        blocked = set(args.exclude)
        candidates = [p for p in candidates if p.name not in blocked]
    if not candidates:
        print(f"在 {root} 下未找到 Git 仓库", file=sys.stderr)
        return 1

    failures = 0
    for path in candidates:
        print(f"[{path.name}] 分析中 ...", flush=True)
        try:
            result = analyze_repository(
                path,
                name=path.name,
                cache_dir=args.cache,
                with_stats=not args.meta_only,
            )
            target = save_analysis(result, args.out)
            _print_summary(result)
            print(f"  -> {target}")
        except Exception as exc:  # noqa: BLE001 - CLI boundary
            failures += 1
            print(f"  失败: {exc}", file=sys.stderr)
            if not args.continue_on_error:
                return 1
    return 0 if failures == 0 else 2


def cmd_serve(args: argparse.Namespace) -> int:
    from .web import create_app

    app = create_app(args.data)
    print(f"OSS-EvoScope 仪表盘: http://{args.host}:{args.port}")
    app.run(host=args.host, port=args.port, debug=args.debug)
    return 0


def cmd_compare(args: argparse.Namespace) -> int:
    results = load_analysis_dir(args.data)
    rows = compare_analyses(results)
    if not rows:
        print(f"在 {args.data} 下没有可用分析结果", file=sys.stderr)
        return 1
    if args.format == "json":
        print(json.dumps(rows, ensure_ascii=False, indent=2))
        return 0
    if args.format == "markdown":
        headers = ["仓库", "提交", "贡献者", "巴士因子", "基尼", "修复占比", "健康度", "等级"]
        print("| " + " | ".join(headers) + " |")
        print("|" + "|".join(["---"] * len(headers)) + "|")
        for row in rows:
            print(
                f"| {row['name']} | {row['commits']} | {row['authors']} | {row['bus_factor']} | "
                f"{row['gini']} | {row['fix_ratio']:.1%} | {row['health']} | {row['grade']} |"
            )
        return 0

    headers = ["repo", "commits", "authors", "bf50", "gini", "fix%", "health", "grade"]
    print(f"{headers[0]:<16}{headers[1]:>9}{headers[2]:>9}{headers[3]:>7}{headers[4]:>8}{headers[5]:>8}{headers[6]:>9}{headers[7]:>7}")
    print("-" * 73)
    for row in rows:
        print(
            f"{row['name']:<16}{row['commits']:>9}{row['authors']:>9}{row['bus_factor']:>7}"
            f"{row['gini']:>8.3f}{row['fix_ratio'] * 100:>7.1f}%{row['health']:>9}{row['grade']:>7}"
        )
    return 0


def cmd_demo(args: argparse.Namespace) -> int:
    from .demo import create_demo_repo

    path = create_demo_repo(args.dest)
    print(f"合成仓库已生成: {path}")
    return cmd_scan(
        argparse.Namespace(
            repo=str(path),
            name="demo-repo",
            out=args.out,
            cache=None,
            meta_only=False,
            no_cache=True,
            quiet=False,
        )
    )


HANDLERS = {
    "scan": cmd_scan,
    "batch": cmd_batch,
    "serve": cmd_serve,
    "compare": cmd_compare,
    "demo": cmd_demo,
}


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return HANDLERS[args.command](args)
    except KeyboardInterrupt:
        print("已中断", file=sys.stderr)
        return 130
    except Exception as exc:  # noqa: BLE001 - CLI boundary
        print(f"错误: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
