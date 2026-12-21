"""Separate diagnostics of private aggregates and the experimental sample. No deployment."""

import json
import sys
import zipfile
from pathlib import Path

import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, log_loss


def read(prefix, member):
    z = next(Path(sys.argv[1]).rglob("RailAI_" + prefix + "*.zip"))
    with zipfile.ZipFile(z) as archive:
        return pd.read_csv(archive.open(member), dtype={"train_no": str, "station_code": str})


def run():
    results = {}
    raw = read("Experimental", "experimental_journeys.csv")
    for n in [75000, len(raw)]:
        a = raw.head(n).drop_duplicates("journey_id", keep=False)
        features = pd.get_dummies(
            a[
                [
                    "day_of_week",
                    "departure_hour",
                    "distance_km",
                    "num_scheduled_stops",
                    "scheduled_travel_hours",
                    "train_type",
                    "zone_abbr",
                ]
            ],
            dtype=float,
        )
        train = a.departure_date < "2024-01-01"
        fit, test = features[train], features[~train]
        y = a.delay_minutes
        reg = HistGradientBoostingRegressor(
            max_iter=65, max_leaf_nodes=15, random_state=11, early_stopping=False
        ).fit(fit, y[train])
        c = a.primary_delay_cause.fillna("Unknown")
        classifier = HistGradientBoostingClassifier(
            max_iter=32, max_leaf_nodes=15, random_state=11, early_stopping=False
        ).fit(fit, c[train])
        p = classifier.predict(test)
        results[str(n)] = {
            "fit": len(fit),
            "test": len(test),
            "median_mae": float((y[~train] - y[train].median()).abs().mean()),
            "mae": float((y[~train] - reg.predict(test)).abs().mean()),
            "cause_accuracy": float(accuracy_score(c[~train], p)),
            "cause_scores": classification_report(c[~train], p, output_dict=True, zero_division=0),
            "order": classifier.classes_.tolist(),
            "confusion": confusion_matrix(c[~train], p, labels=classifier.classes_).tolist(),
            "log_loss": float(log_loss(c[~train], classifier.predict_proba(test))),
        }
    split = read("12", "train_stop_time_split.csv")
    keys = ["train_no", "station_no", "station_code"]
    split = split[split.n >= 10]
    prior = split[split.period.str.startswith("before")].merge(
        split[split.period.str.startswith("from")][keys + ["mean_delay_min"]],
        on=keys,
        suffixes=("", "_later"),
        validate="1:1",
    )
    keep = (pd.to_numeric(prior.train_no, errors="coerce") % 5) != 0
    x = prior[
        ["mean_delay_min", "min_delay", "max_delay", "n", "pct_delay_15plus", "pct_delay_60plus"]
    ]
    y = prior.mean_delay_min_later
    p = Ridge(alpha=10).fit(x[keep], y[keep]).predict(x[~keep])
    results["period_means"] = {
        "fit": int(keep.sum()),
        "test": int((~keep).sum()),
        "persistence_mae": float((y[~keep] - prior.mean_delay_min[~keep]).abs().mean()),
        "ridge_mae": float((y[~keep] - p).abs().mean()),
    }
    weekday = pd.concat([read(k, "train_stop_weekday.csv") for k in ["13", "14"]])
    total = read("11", "train_stop_history.csv")
    audit = weekday.groupby(keys).n.sum().reset_index().merge(total, on=keys, validate="1:1")
    results["weekday_check"] = {
        "matched": len(audit),
        "mismatched_counts": int((audit.n_x != audit.n_y).sum()),
        "negative_percentages": int((weekday.pct_delay_le_5 < 0).sum()),
    }
    scheduled = read("09", "scheduled_train_stop_features.csv").rename(
        columns={"stop_sequence": "station_no"}
    )
    results["schedule_matches"] = len(
        total.merge(scheduled[keys].drop_duplicates(), on=keys, validate="1:1")
    )
    Path("docs/results/private_checks.json").write_text(json.dumps(results, indent=2))


if __name__ == "__main__":
    run()
