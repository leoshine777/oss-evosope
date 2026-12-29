"""Reproduce the experiment chapter: timings, identity resolution, JSON outputs.

Usage::

    python scripts/run_experiment.py --repos-dir ../_work/repos
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from evoscope.analysis import analyze_repository, load_analysis_dir, save_analysis  # noqa: E402
from evoscope.mining import GitRepository, load_commits  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repos-dir", default=str(ROOT.parent / "_work" / "repos"))
    parser.add_argument("--out", default=str(ROOT / "data" / "analysis"))
    parser.add_argument("--cache", default=str(ROOT.parent / "_work" / "cache"))
    parser.add_argument("--perf", default=str(ROOT / "report" / "data" / "perf.json"))
    args = parser.parse_args()

    repos_dir = Path(args.repos_dir)
    out_dir = Path(args.out)
    cache_dir = Path(args.cache)
    perf_path = Path(args.perf)
    perf_path.parent.mkdir(parents=True, exist_ok=True)

    repos = sorted(p for p in repos_dir.iterdir() if (p / ".git").exists())
    results = {}
    for repo_path in repos:
        name = repo_path.name
        print(f"[{name}] cold run ...", flush=True)
        started = time.perf_counter()
        cold = analyze_repository(repo_path, name=name, cache_dir=cache_dir, use_cache=False)
        cold_seconds = time.perf_counter() - started

        print(f"[{name}] warm run ...", flush=True)
        started = time.perf_counter()
        warm = analyze_repository(repo_path, name=name, cache_dir=cache_dir, use_cache=True)
        warm_seconds = time.perf_counter() - started

        save_analysis(warm, out_dir)

        repo = GitRepository(repo_path)
        commits = load_commits(repo, cache_dir=cache_dir)
        population = [c for c in commits if not c.is_merge]
        emails = {c.author_email.strip().lower() for c in population if c.author_email}
        names = {c.author_key for c in population if c.author_name}
        results[name] = {
            "cold": round(cold_seconds, 3),
            "warm": round(warm_seconds, 3),
            "commits_total": len(commits),
            "commits_non_merge": len(population),
            "authors_email": len(emails),
            "authors_name": len(names),
            "files_tracked": warm["overview"]["files_tracked"],
            "span_years": warm["overview"]["span_years"],
            "last_commit": warm["overview"]["last_commit"],
            "head": warm["overview"]["head"],
            "health": warm["health"]["score"],
            "grade": warm["health"]["grade"],
        }
        print(
            f"  cold={cold_seconds:.2f}s warm={warm_seconds:.2f}s "
            f"emails={len(emails)} names={len(names)}"
        )

    perf_path.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"wrote {perf_path}")

    analyses = load_analysis_dir(out_dir)
    total_commits = sum(a["overview"]["commits_non_merge"] for a in analyses)
    total_authors = sum(a["overview"]["authors"] for a in analyses)
    total_files = sum(a["overview"]["files_tracked"] for a in analyses)
    print(f"repos={len(analyses)} commits={total_commits} authors={total_authors} files={total_files}")


if __name__ == "__main__":
    main()
