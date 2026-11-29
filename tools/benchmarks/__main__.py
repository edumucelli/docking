"""Run or compare Docking benchmarks from the source checkout."""

from __future__ import annotations

import argparse
import subprocess
from pathlib import Path

from tools.benchmarks.report import compare
from tools.benchmarks.runner import ROOT, run


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    execution = commands.add_parser("run", help="Measure a Docking checkout.")
    execution.add_argument("--target", type=Path, default=ROOT)
    execution.add_argument("--output", type=Path, required=True)
    execution.add_argument(
        "--host", choices=("primary", "secondary", "ci"), required=True
    )
    execution.add_argument(
        "--suite", choices=("all", "components", "native"), default="all"
    )
    execution.add_argument(
        "--quick", action="store_true", help="Smoke-check each workload."
    )
    comparison = commands.add_parser("compare", help="Compare two run directories.")
    comparison.add_argument("baseline", type=Path)
    comparison.add_argument("candidate", type=Path)
    comparison.add_argument("--baseline-repeat", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "run":
            return run(args.target, args.output, args.host, args.suite, args.quick)
        print(compare(args.baseline, args.candidate, args.baseline_repeat))
    except (ValueError, RuntimeError, subprocess.CalledProcessError) as error:
        parser.error(str(error))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
