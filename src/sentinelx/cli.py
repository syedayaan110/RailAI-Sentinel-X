"""Small command-line interface for local verification and research runs."""

from __future__ import annotations

import argparse
import json

from sentinelx.corridor import random_scenario, simulate
from sentinelx.delay_model import train_default
from sentinelx.drift import run_drift_experiment
from sentinelx.service import benchmark_summary


def main() -> None:
    parser = argparse.ArgumentParser(prog="sentinelx")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("doctor")
    sub.add_parser("benchmark")
    sim = sub.add_parser("simulate")
    sim.add_argument("--seed", type=int, default=17)
    drift = sub.add_parser("drift")
    drift.add_argument("--seed", type=int, default=9)
    args = parser.parse_args()
    if args.command == "doctor":
        model = train_default()
        payload = {"status": "ok", "training_rows": model.training_rows, "metrics": model.metrics}
    elif args.command == "benchmark":
        payload = benchmark_summary()
    elif args.command == "simulate":
        payload = simulate(random_scenario(args.seed))
    else:
        payload = run_drift_experiment(args.seed)
    print(json.dumps(payload, indent=2))


if __name__ == "__main__":
    main()
