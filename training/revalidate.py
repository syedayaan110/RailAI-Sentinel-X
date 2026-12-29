"""Bounded, offline-after-download challenger study. Never deploy or change the serving model."""

import hashlib
import io
import json
import re
import time
from pathlib import Path

import httpx
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor

from sentinelx.passenger import gain
from training.benchmark import features, score
from training.prepare import clean

DATASET = "yadavsaurabh/indian-railways-runs"
LIMIT = 25_000_000


def candidates(paths, known):
    available = {p[7:12] for p in paths if re.fullmatch(r"trains/[0-9]{5}\.csv", p)}
    extra = sorted(
        (n for n in available - known if "11000" <= n <= "22999"),
        key=lambda n: hashlib.sha256(n.encode()).digest(),
    )
    return sorted(known & available) + extra[:36]


def evaluate(data):
    # Exclude the last incomplete day. Split by origin date so a trip cannot span splits.
    last = pd.Timestamp(data.date.max())
    cutoff = (last - pd.Timedelta(days=60)).date().isoformat()
    earlier = data[data.date < cutoff]
    later = data[(data.date >= cutoff) & (data.date < last.date().isoformat())]
    fit = earlier[earlier.usable]
    test = later[later.usable]
    if len(fit) < 1000 or len(test) < 100:
        raise ValueError("Insufficient data for a prospective split")
    model = HistGradientBoostingRegressor(
        max_iter=75, max_leaf_nodes=15, loss="absolute_error", random_state=7, early_stopping=False
    )
    model.fit(fit[features], fit.arr - fit.prev_dep)
    y = test.arr.to_numpy()
    prev = test.prev_dep.to_numpy()
    new = prev + model.predict(test[features])
    old = prev + np.asarray([gain(row) for row in test[features].to_numpy()])
    # Rank platforms from earlier observations only, never from serving summaries.
    groups = ["train_no", "station_code"]
    counts = earlier.dropna(subset=["pf"]).groupby([*groups, "pf"]).size().reset_index(name="n")
    counts = counts.sort_values("n", ascending=False, kind="stable")
    ranks = counts.groupby(groups).pf.agg(lambda x: list(x.iloc[:3])).rename("ranks")
    visits = later.dropna(subset=["pf"]).join(ranks, on=groups, how="inner")
    matches = [row.pf in row.ranks for row in visits.itertuples()]
    first = [row.pf == row.ranks[0] for row in visits.itertuples()]
    return {
        "first_test_date": cutoff,
        "excluded_from": last.date().isoformat(),
        "fit_pairs": len(fit),
        "test_pairs": len(test),
        "services": int(data.train_no.nunique()),
        "test_services": int(test.train_no.nunique()),
        "persistence": score(y, prev),
        "incumbent": score(y, old),
        "challenger": score(y, new),
        "platform_rows": len(first),
        "platform_top_one": round(float(np.mean(first)), 4) if first else None,
        "platform_top_three": round(float(np.mean(matches)), 4) if matches else None,
        "deployment": "evaluation only",
    }


def run():
    known = {Path(k).stem for k in json.loads(Path("training/sources.json").read_text())}
    frames, hashes = [], {}
    total = 0
    with httpx.Client(timeout=50, follow_redirects=True) as client:
        r = client.get(f"https://huggingface.co/api/datasets/{DATASET}")
        r.raise_for_status()
        meta = r.json()
        revision = meta["sha"]
        if not re.fullmatch("[0-9a-f]{40}", revision):
            raise ValueError("Expected an immutable revision")
        numbers = candidates([x["rfilename"] for x in meta["siblings"]], known)
        print("Revision", revision, "requested services", len(numbers), flush=True)
        for number in numbers:
            if total >= 950_000_000:
                break
            path = (
                f"https://huggingface.co/datasets/{DATASET}/resolve/{revision}/trains/{number}.csv"
            )
            try:
                with client.stream("GET", path) as resp:
                    resp.raise_for_status()
                    raw = bytearray()
                    for chunk in resp.iter_bytes(65536):
                        total += len(chunk)
                        raw.extend(chunk)
                        if len(raw) > LIMIT:
                            break
                if len(raw) > LIMIT:
                    continue
                data = pd.read_csv(
                    io.BytesIO(raw),
                    dtype={"station_code": str, "train_no": str, "platform": str},
                    low_memory=False,
                )
                rows = clean(data, number)
                if rows.usable.any():
                    frames.append(
                        rows[["train_no", "date", "station_code", "arr", "pf", "usable", *features]]
                    )
                    hashes[number] = hashlib.sha256(raw).hexdigest()
                print(number, int(rows.usable.sum()), flush=True)
            except (httpx.HTTPError, pd.errors.ParserError) as exc:
                print("Excluded", number, type(exc).__name__, flush=True)
            time.sleep(0.35)
    if not frames:
        raise ValueError("No usable services")
    result = evaluate(pd.concat(frames, ignore_index=True))
    result["revision"] = revision
    result["additional_services"] = len(set(hashes) - known)
    print(json.dumps(result, indent=2, allow_nan=False))
    Path("comparison.json").write_text(
        json.dumps({**result, "sha256": hashes}, indent=2, allow_nan=False)
    )
    if len(hashes) <= len(known) or not result["additional_services"]:
        raise ValueError("Archive did not expand beyond the existing service set")


if __name__ == "__main__":
    run()
