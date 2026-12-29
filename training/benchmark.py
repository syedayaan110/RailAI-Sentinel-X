"""Run from repository root. No target-derived statistics in serving features."""

import json
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import (
    GradientBoostingRegressor,
    HistGradientBoostingRegressor,
    RandomForestRegressor,
)
from sklearn.linear_model import LinearRegression, Ridge
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    r2_score,
    recall_score,
)

features = ["prev_dep", "travel", "segment", "hour", "weekday", "month"]


def score(y, p):
    a = np.abs(y - p)
    return {
        k: round(float(v), 4)
        for k, v in dict(
            mae=a.mean(),
            median=np.median(a),
            rmse=np.sqrt((a * a).mean()),
            p90=np.quantile(a, 0.9),
            p95=np.quantile(a, 0.95),
            r2=r2_score(y, p),
        ).items()
    }


def export(m):
    def tree(t):
        if "leaf_value" in t:
            return round(float(t["leaf_value"]), 8)
        assert t["decision_type"] == "<="
        return [t["split_feature"], t["threshold"], tree(t["left_child"]), tree(t["right_child"])]

    if hasattr(m, "booster_"):
        return {"trees": [tree(t["tree_structure"]) for t in m.booster_.dump_model()["tree_info"]]}
    if hasattr(m, "coef_"):
        return {"weights": m.coef_.tolist(), "bias": m.intercept_}
    if hasattr(m, "_predictors"):

        def node(a, i):
            r = a[i]
            if r["is_leaf"]:
                return float(r["value"])
            return [
                int(r["feature_idx"]),
                float(r["num_threshold"]),
                node(a, r["left"]),
                node(a, r["right"]),
            ]

        return {
            "trees": [node(t[0].nodes, 0) for t in m._predictors],
            "bias": float(m._baseline_prediction[0, 0]),
        }
    raise ValueError("not portable")


def cohorts(d):
    """Split by origin date. Keep reserved services out of all fitting stages."""
    columns = ["train_no", "date", "station_code", "arr", *features]
    if d[columns].isna().any().any() or not np.isfinite(d[["arr", *features]]).all().all():
        raise ValueError("Missing or non-finite benchmark data")
    if not d.date.str.fullmatch(r"\d{4}-\d{2}-\d{2}").all():
        raise ValueError("Use ISO origin dates")
    pd.to_datetime(d.date, format="%Y-%m-%d", errors="raise")
    if d.duplicated(["train_no", "date", "seq"]).any():
        raise ValueError("Duplicate train visit")
    hold = d.train_no.isin(sorted(d.train_no.unique())[::10])
    fit = d[(d.date < "2025-01-01") & ~hold]
    valid = d[(d.date >= "2025-01-01") & (d.date < "2025-10-01") & ~hold]
    calibration = d[(d.date >= "2025-10-01") & (d.date < "2026-01-01") & ~hold]
    test = d[d.date >= "2026-01-01"]
    if any(group.empty for group in (fit, valid, calibration, test)):
        raise ValueError("All four chronological cohorts are required")
    return fit, valid, calibration, test, hold


def baseline_scores(arrival, departure):
    """Compare rules on the same observations, without fitting on the test rows."""
    return {
        "persistence": score(arrival, departure),
        "on_time": score(arrival, np.zeros(len(arrival))),
        "half_delay": score(arrival, departure * 0.5),
        "recover_five": score(arrival, np.maximum(departure - 5, 0)),
    }


def run(path):
    from catboost import CatBoostRegressor
    from lightgbm import LGBMRegressor
    from xgboost import XGBRegressor

    with closing(sqlite3.connect(path)) as db:
        d = pd.read_sql(
            "select train_no,station_code,prev_station_code,seq,date,arr,"
            + ",".join(features)
            + " from stops where usable=1 order by date,train_no,seq",
            db,
        )
    fit, valid, calibration, test, hold = cohorts(d)
    report = {
        "sizes": {
            n: len(x)
            for n, x in zip(
                ["train", "validation", "calibration", "test"], [fit, valid, calibration, test]
            )
        },
        "models": {},
        "held_out_trains": sorted(d.train_no[hold].unique().tolist()),
    }
    print(report, flush=True)
    models = dict(
        Linear=LinearRegression(),
        Ridge=Ridge(alpha=10),
        HistGradient=HistGradientBoostingRegressor(
            max_iter=65,
            max_leaf_nodes=15,
            early_stopping=False,
            loss="absolute_error",
            random_state=11,
        ),
        LightGBM=LGBMRegressor(
            n_estimators=75, num_leaves=15, objective="mae", verbosity=-1, random_state=11, n_jobs=2
        ),
        CatBoost=CatBoostRegressor(
            iterations=75,
            depth=6,
            loss_function="MAE",
            thread_count=2,
            verbose=False,
            random_seed=11,
            allow_writing_files=False,
        ),
        XGBoost=XGBRegressor(
            n_estimators=70, max_depth=5, objective="reg:absoluteerror", random_state=11, n_jobs=2
        ),
        Forest=RandomForestRegressor(
            n_estimators=28, max_depth=11, min_samples_leaf=12, n_jobs=2, random_state=11
        ),
        Gradient=GradientBoostingRegressor(n_estimators=48, loss="absolute_error", random_state=11),
    )
    for name, m in models.items():
        small = name in ("Gradient", "Forest")
        df = fit.sample(min(80000, len(fit)), random_state=11) if small else fit
        m.fit(df[features], df.arr - df.prev_dep)
        p = valid.prev_dep + m.predict(valid[features])
        report["models"][name] = {"fit": len(df), "validation": score(valid.arr, p)}
        print(name, report["models"][name], flush=True)
    winner = min(
        ["Linear", "Ridge", "HistGradient", "LightGBM"],
        key=lambda k: report["models"][k]["validation"]["mae"],
    )
    champion = models[winner]
    model = export(champion)
    model.update(features=features, version="7.0.0", name=winner)
    cal = np.abs(calibration.arr - calibration.prev_dep - champion.predict(calibration[features]))
    q = float(np.quantile(cal, min(1, 0.8 * (len(cal) + 1) / len(cal)), method="higher"))
    model["radius"] = q
    report["winner"] = winner
    for n, m in models.items():
        report["models"][n]["test"] = score(test.arr, test.prev_dep + m.predict(test[features]))
    report["median"] = score(test.arr, fit.arr.median() + np.zeros(len(test)))
    report.update(baseline_scores(test.arr, test.prev_dep))
    p = test.prev_dep + champion.predict(test[features])
    a = (test.arr - p).abs()
    report["interval"] = {"radius": q, "coverage": float((a <= q).mean())}
    report["unseen"] = score(test.arr[hold.loc[test.index]], p[hold.loc[test.index]])
    report["breakdowns"] = {}
    for name, key in [
        ("train", test.train_no),
        ("station", test.station_code),
        ("route", test.prev_station_code + "–" + test.station_code),
        ("initial_delay", pd.cut(test.prev_dep, [-100, 5, 15, 60, 601])),
    ]:
        grouped = (
            a.groupby(key, observed=True)
            .agg(["size", "mean"])
            .sort_values("size", ascending=False)
            .head(12)
        )
        report["breakdowns"][name] = {
            str(i): [int(r["size"]), round(r["mean"], 3)] for i, r in grouped.iterrows()
        }
    target = np.sign(np.where(abs(test.arr - test.prev_dep) >= 5, test.arr - test.prev_dep, 0))
    pred = np.sign(np.where(abs(p - test.prev_dep) >= 5, p - test.prev_dep, 0))
    report["recovery"] = {
        "accuracy": float(accuracy_score(target, pred)),
        "macro_f1": float(f1_score(target, pred, average="macro")),
        "weighted_f1": float(f1_score(target, pred, average="weighted")),
        "precision": precision_score(target, pred, average=None, zero_division=0).tolist(),
        "recall": recall_score(target, pred, average=None).tolist(),
        "confusion": confusion_matrix(target, pred).tolist(),
    }
    model["checks"] = [
        (row.tolist(), float(yp))
        for row, yp in zip(test[features].values[:10], (p - test.prev_dep).values[:10])
    ]
    model["test"] = report["models"][winner]["test"]
    model["coverage"] = report["interval"]["coverage"]
    Path("src/sentinelx/bundle/model.json").write_text(json.dumps(model, separators=(",", ":")))
    Path("docs/results/runs.json").write_text(json.dumps(report, indent=2))
    print(winner, model["test"], report["interval"])


def archive_baselines(services):
    """Pair recent stop reports on the same service and origin day, for diagnostics only."""
    pairs = []
    for service in services.values():
        stops = service["stops"]
        for stop in stops.values():
            previous = stops.get(stop["prev"])
            if not previous or previous["seq"] >= stop["seq"]:
                continue
            departures = {
                r[0]: r for r in previous["records"] if r[3] is not None and r[4] is not None
            }
            for row in stop["records"]:
                prior = departures.get(row[0])
                if prior is None or any(row[i] is None for i in (1, 2, 5)):
                    continue
                if prior[3] < row[1] and prior[4] <= row[2]:
                    pairs.append((row[5], prior[4] - prior[3]))
    if len(pairs) < 2:
        raise ValueError("Too few matched archived visits")
    arrival, departure = np.asarray(pairs, dtype=float).T
    return {"pairs": len(pairs), "baselines": baseline_scores(arrival, departure)}


if __name__ == "__main__":
    if sys.argv[1:] == ["--archive"]:
        from sentinelx.passenger import archives

        print(json.dumps(archive_baselines(archives()), indent=2, allow_nan=False))
    else:
        run(sys.argv[1])
