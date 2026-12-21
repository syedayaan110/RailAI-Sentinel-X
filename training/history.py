"""Summarize published records for a small server bundle, leaving raw tables local."""

import base64
import json
import sqlite3
import sys
import zlib
from pathlib import Path

import numpy as np
import pandas as pd


def run(db):
    con = sqlite3.connect(db)
    trains = {}
    preds = []
    survival = []
    for (number,) in con.execute("select distinct train_no from stops order by train_no"):
        d = pd.read_sql(
            "select * from stops where train_no=? order by date,seq", con, params=[number]
        )
        d = d[d.arr.notna()].copy()
        if d.empty:
            continue
        d["delta"] = pd.to_datetime(d.date)
        end = d.delta.max()
        output = {
            "name": d.train_name.dropna().iloc[-1],
            "start": d.date.min(),
            "end": d.date.max(),
            "stops": {},
        }
        for code, f in d.groupby("station_code"):
            if len(f) < 5:
                continue
            row = f.iloc[-1]
            platforms = f.pf.value_counts()
            hist = f[f.date < "2026-01-01"]
            test = f[f.date >= "2026-01-01"]
            ranks = hist.pf.value_counts()
            if ranks.sum() >= 20:
                for pf in test.pf.dropna():
                    preds.append(
                        [
                            int(pf == ranks.index[0]),
                            int(pf in ranks.index[:3]),
                            ranks.iloc[0] / ranks.sum(),
                        ]
                    )
            dwell = hist.dwell.dropna().values
            if len(dwell) >= 30:
                for t in (1, 3, 5):
                    exits = dwell[dwell > t]
                    if len(exits) < 15:
                        continue
                    actual = test.dwell[test.dwell > t].values
                    if len(actual):
                        lo, median, hi = np.quantile(exits, [0.1, 0.5, 0.9])
                        survival.extend(
                            zip(
                                abs(actual - median),
                                abs(actual - np.median(dwell)),
                                (actual >= lo) & (actual <= hi),
                            )
                        )

            def stat(a):
                if len(a) == 0:
                    return None
                return [
                    len(a),
                    round(a.mean(), 2),
                    round(a.median(), 1),
                    int(a.max()),
                    round(100 * (a <= 5).mean(), 1),
                    int(a.quantile(0.9)),
                ]

            windows = {
                str(w): stat(f.arr[f.delta > end - pd.Timedelta(days=w)]) for w in [7, 30, 90, 365]
            }
            windows["all"] = stat(f.arr)
            h = f.tail(6)[["date", "sa", "aa", "sd", "ad", "arr", "dwell", "pf"]].to_json(
                orient="values"
            )
            dwell = f.dwell.dropna()
            output["stops"][code] = dict(
                seq=int(row.seq),
                prev=row.prev_station_code if isinstance(row.prev_station_code, str) else None,
                lat=round(f.lat.median(), 4) if f.lat.notna().any() else None,
                lng=round(f.lng.median(), 4) if f.lng.notna().any() else None,
                first=f.date.iloc[0],
                last=row.date,
                windows=windows,
                records=json.loads(h),
                platforms=platforms.head(4).to_dict(),
                pf_count=int(platforms.sum()),
                dwell={str(int(k)): int(v) for k, v in dwell.value_counts().items()},
                segment=stat(
                    (f.arr - f.prev_dep)[
                        (f.usable == 1) & (f.prev_station_code == row.prev_station_code)
                    ].dropna()
                ),
            )
        trains[number] = output
    print(len(trains), sum(len(t["stops"]) for t in trains.values()))
    results = {
        "platform_test_rows": len(preds),
        "platform_top1_top3_mean_confidence": np.mean(preds, axis=0).tolist(),
        "platform_top1_brier": float(np.mean((np.array(preds)[:, 2] - np.array(preds)[:, 0]) ** 2)),
        "halt_test_landmarks": len(survival),
        "halt_conditional_mae_unconditional_mae_coverage": np.mean(survival, axis=0).tolist(),
    }
    print(results)
    Path("docs/results/halts.json").write_text(json.dumps(results, indent=2))
    out = Path("src/sentinelx/bundle/history.b64")
    out.write_text(
        base64.b64encode(
            zlib.compress(json.dumps(trains, separators=(",", ":"), allow_nan=False).encode(), 9)
        ).decode()
    )


if __name__ == "__main__":
    run(sys.argv[1])
