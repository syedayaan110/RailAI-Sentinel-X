"""Small single-track corridor scheduling simulator for policy comparison."""

from __future__ import annotations

from itertools import permutations
from random import Random
from typing import Any

POLICIES = ("FCFS", "Priority", "Smith", "Look-ahead")


def random_scenario(seed: int = 17, count: int = 6) -> list[dict[str, Any]]:
    rng = Random(seed)
    types = ["Express", "Passenger", "Freight", "Local"]
    weights = {"Express": 3.0, "Passenger": 2.2, "Local": 1.5, "Freight": 1.0}
    return [
        {
            "train_id": f"T{i + 1}",
            "train_type": (kind := rng.choice(types)),
            "arrival_min": round(rng.uniform(0, 70), 1),
            "run_min": round(rng.uniform(12, 45), 1),
            "weight": weights[kind],
        }
        for i in range(count)
    ]


def _timeline(order: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], float, float]:
    clock = 0.0
    total_weighted_wait = 0.0
    freight_wait = 0.0
    items = []
    for train in order:
        start = max(clock, float(train["arrival_min"]))
        wait = start - float(train["arrival_min"])
        finish = start + float(train["run_min"])
        total_weighted_wait += wait * float(train["weight"])
        if train["train_type"] == "Freight":
            freight_wait += wait
        items.append(
            {
                "train_id": train["train_id"],
                "train_type": train["train_type"],
                "arrival_min": round(float(train["arrival_min"]), 1),
                "start_min": round(start, 1),
                "finish_min": round(finish, 1),
                "wait_min": round(wait, 1),
            }
        )
        clock = finish
    return items, total_weighted_wait, freight_wait


def _choose_order(trains: list[dict[str, Any]], policy: str) -> list[dict[str, Any]]:
    if policy == "FCFS":
        return sorted(trains, key=lambda x: (x["arrival_min"], x["train_id"]))
    if policy == "Priority":
        # Age-adjusted priority prevents an old request from being permanently ignored.
        return sorted(
            trains, key=lambda x: (-(x["weight"] + x["arrival_min"] * 0.012), x["arrival_min"])
        )
    if policy == "Smith":
        return sorted(
            trains, key=lambda x: (x["run_min"] / max(x["weight"], 0.1), x["arrival_min"])
        )
    if policy == "Look-ahead":
        if len(trains) > 8:
            raise ValueError("Look-ahead supports at most 8 trains per scenario")
        best: tuple[float, tuple[str, ...], list[dict[str, Any]]] | None = None
        by_id = {x["train_id"]: x for x in trains}
        for candidate_ids in permutations(by_id):
            candidate = [by_id[x] for x in candidate_ids]
            timeline, weighted_wait, freight_wait = _timeline(candidate)
            # Small fairness regularizer; not an operational safety or timetable constraint.
            objective = weighted_wait + 1.1 * freight_wait
            key = (objective, candidate_ids, candidate)
            if best is None or key[:2] < best[:2]:
                best = key
        return best[2] if best else []
    raise ValueError(f"Unknown policy: {policy}")


def simulate(trains: list[dict[str, Any]], policies: tuple[str, ...] = POLICIES) -> dict[str, Any]:
    if not trains:
        raise ValueError("At least one train is required")
    if len(trains) > 8:
        raise ValueError("The demo simulator supports at most 8 trains")
    ids = [str(x["train_id"]) for x in trains]
    if len(set(ids)) != len(ids):
        raise ValueError("train_id values must be unique")
    results = []
    for policy in policies:
        order = _choose_order(trains, policy)
        timeline, weighted_wait, freight_wait = _timeline(order)
        total_wait = sum(x["wait_min"] for x in timeline)
        results.append(
            {
                "policy": policy,
                "timeline": timeline,
                "total_wait_min": round(total_wait, 1),
                "weighted_wait_min": round(weighted_wait, 1),
                "freight_wait_min": round(freight_wait, 1),
                "max_wait_min": round(max(x["wait_min"] for x in timeline), 1),
            }
        )
    return {
        "notice": (
            "Toy single-track scenario only; no interlocking, "
            "signalling, timetable or capacity constraints."
        ),
        "results": results,
    }
