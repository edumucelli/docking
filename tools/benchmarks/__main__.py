"""Run or compare Docking benchmarks from the source checkout."""

from __future__ import annotations

import argparse
import subprocess
from pathlib import Path

from tools.benchmarks.experiment import experiment
from tools.benchmarks.report import compare
from tools.benchmarks.runner import ROOT, TOPICS, run


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    execution = commands.add_parser("run", help="Measure a Docking checkout.")
    execution.add_argument("--target", type=Path, default=ROOT)
    paired = commands.add_parser(
        "experiment", help="Measure fresh baseline/candidate pairs."
    )
    paired.add_argument("--baseline", type=Path, required=True)
    paired.add_argument(
        "--candidate", type=Path, help="Omit for a same-revision control."
    )
    paired.add_argument("--pairs", type=int, default=4)
    for command in (execution, paired):
        command.add_argument("--output", type=Path, required=True)
        command.add_argument(
            "--host", choices=("primary", "secondary", "ci"), required=True
        )
        command.add_argument(
            "--suite", choices=("all", "components", "native"), default="all"
        )
        command.add_argument(
            "--topic", choices=TOPICS, default="all", required=command is paired
        )
        command.add_argument(
            "--quick", action="store_true", help="Smoke-check each workload."
        )
        command.add_argument(
            "--idle-seconds", type=float, help="Override each idle window."
        )
    comparison = commands.add_parser("compare", help="Compare two run directories.")
    comparison.add_argument("baseline", type=Path)
    comparison.add_argument("candidate", type=Path)
    comparison.add_argument("--baseline-repeat", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "run":
            return run(
                args.target,
                args.output,
                args.host,
                args.suite,
                args.quick,
                args.topic,
                idle_seconds=args.idle_seconds,
            )
        if args.command == "experiment":
            return experiment(
                args.baseline,
                args.candidate,
                args.output,
                args.host,
                args.topic,
                args.pairs,
                args.quick,
                args.suite,
                idle_seconds=args.idle_seconds,
            )
        print(compare(args.baseline, args.candidate, args.baseline_repeat))
    except (ValueError, RuntimeError, subprocess.CalledProcessError) as error:
        parser.error(str(error))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
