"""Run one checkout with a fixed benchmark harness."""

from __future__ import annotations

import json
import math
import os
import platform
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
COMPONENT_TOPICS = ("hover", "search", "catalog", "files", "applets")
NATIVE_TOPICS = ("hover", "startup", "idle", "popups", "search", "applets")
TOPICS = ("all", *dict.fromkeys((*COMPONENT_TOPICS, *NATIVE_TOPICS)))
PUBLIC_PYPERF_METADATA = {
    "aslr",
    "cpu_affinity",
    "cpu_config",
    "cpu_count",
    "cpu_freq",
    "cpu_machine",
    "cpu_model_name",
    "date",
    "duration",
    "inner_loops",
    "loops",
    "name",
    "perf_version",
    "platform",
    "python_compiler",
    "python_implementation",
    "python_version",
    "tags",
    "timer",
    "unit",
}


def revision(checkout: Path) -> str:
    return subprocess.check_output(
        ["git", "-C", str(checkout), "rev-parse", "HEAD"], text=True
    ).strip()


def public_pyperf(source: Path, destination: Path) -> None:
    payload = json.loads(source.read_text())
    for parent in (
        payload,
        *payload["benchmarks"],
        *(run for benchmark in payload["benchmarks"] for run in benchmark["runs"]),
    ):
        if "metadata" in parent:
            parent["metadata"] = {
                key: value
                for key, value in parent["metadata"].items()
                if key in PUBLIC_PYPERF_METADATA
            }
    destination.write_text(json.dumps(payload, indent=2) + "\n")


def run(
    target: Path,
    output: Path,
    host: str,
    suite: str,
    quick: bool,
    topic: str = "all",
    *,
    paired: bool = False,
    idle_seconds: float | None = None,
) -> int:
    components = suite in {"all", "components"} and topic in ("all", *COMPONENT_TOPICS)
    native = suite in {"all", "native"} and topic in ("all", *NATIVE_TOPICS)
    if not (components or native):
        raise ValueError(f"The {topic} topic has no {suite} workloads")
    long_idle = idle_seconds is not None
    if idle_seconds is not None and (
        topic != "idle" or quick or not math.isfinite(idle_seconds) or idle_seconds <= 0
    ):
        raise ValueError(
            "--idle-seconds needs a regular idle run and a positive duration"
        )
    trials = (
        1 if quick or long_idle or (paired and topic == "idle") else 3 if paired else 6
    )
    if idle_seconds is None:
        idle_seconds = 0.25 if quick else 10.0 if topic == "idle" else 2.0
    target = target.resolve()
    output = output.resolve()
    if not (target / "docking" / "launcher.py").is_file():
        raise ValueError("--target must point to a Docking source checkout")
    commits = {"docking_commit": revision(target), "harness_commit": revision(ROOT)}
    output.mkdir(parents=True, exist_ok=True)
    if any(output.iterdir()):
        raise ValueError("--output must be empty; use a new directory for each run")
    manifest = {
        **commits,
        "host": host,
        "suite": suite,
        "topic": topic,
        "quick": quick,
        "native_trials": trials if native else None,
        "architecture": platform.machine(),
        "os": platform.platform(),
        "python": platform.python_version(),
    }
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    env.pop("DISPLAY", None)
    env.pop("WAYLAND_DISPLAY", None)
    result = 0
    with tempfile.TemporaryDirectory(prefix="docking-benchmark-") as directory:
        scratch = Path(directory)
        if components:
            raw = scratch / "components.json"
            command = [
                sys.executable,
                "-m",
                "tools.benchmarks.components",
                "--target",
                str(target),
                "--topic",
                topic,
                "--output",
                str(raw),
            ]
            if quick:
                command.extend(("--debug-single-value", "--quiet"))
            else:
                command.extend(("--processes", "6", "--values", "4"))
            subprocess.run(command, cwd=ROOT, env=env, check=True)
            public_pyperf(raw, output / "components.json")
        if native:
            observer = [
                sys.executable,
                "-c",
                (
                    "import os, runpy, sys; from pathlib import Path; "
                    "os.environ['DOCKING_LOG_LEVEL'] = 'WARNING'; "
                    "from tools.benchmarks.components import select_checkout; "
                    "select_checkout(Path(sys.argv.pop(1))); "
                    "runpy.run_module('tools.benchmarks.native', run_name='__main__')"
                ),
                str(target),
                "--target",
                str(target),
                "--result",
                str(output / "native.json"),
                "--scratch",
                str(scratch),
                "--host",
                host,
                "--topic",
                topic,
                "--trials",
                str(trials),
                "--idle-seconds",
                str(idle_seconds),
            ]
            outcome = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "tests.visual.backends.x11.run",
                    "--wm",
                    "metacity --composite --sm-disable",
                    "--output",
                    str(scratch / "x11"),
                    "--observer-command",
                    shlex.join(observer),
                ],
                cwd=ROOT,
                env=env,
                check=False,
            )
            if not (output / "native.json").is_file():
                log = scratch / "x11" / "observer.log"
                detail = log.read_text() if log.is_file() else "Observer did not start."
                raise RuntimeError(f"Private X11 benchmark failed to start.\n{detail}")
            result = outcome.returncode
            if result:
                log = scratch / "x11" / "observer.log"
                if log.is_file():
                    print(log.read_text(), file=sys.stderr)
                print(
                    "Native benchmark reported incomplete observations.",
                    file=sys.stderr,
                )
    return result
