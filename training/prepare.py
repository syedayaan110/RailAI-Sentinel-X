"""Create the local, indexed research store. Dates per stop are India local time."""

import argparse
import hashlib
import json
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd


def minutes(value, day):
    return (value - day).dt.total_seconds() / 60


def clean(data, number):
    d = data.drop_duplicates().copy()
    for k in ("station_code", "train_no"):
        d[k] = d[k].str.strip().str.upper()
    d["seq"] = pd.to_numeric(d.seq, errors="coerce")
    d["day"] = pd.to_datetime(d.date, errors="coerce", format="%Y-%m-%d")
    d = d[
        d.train_no.eq(number)
        & d.station_code.str.fullmatch("[A-Z0-9]{1,10}", na=False)
        & d.seq.notna()
        & d.day.notna()
        & d.halts_here.eq(1)
    ].copy()
    d = d[~d.duplicated(["date", "seq"], keep=False)].sort_values(["date", "seq"])
    for k, v in {
        "sa": "sch_arrival",
        "sd": "sch_departure",
        "aa": "act_arrival",
        "ad": "act_departure",
    }.items():
        dt = pd.to_datetime(d[v + "_date"] + " " + d[v], format="%d %b %Y %H:%M", errors="coerce")
        m = minutes(dt, d.day)
        d[k] = m.where(m.between(-120, 6 * 1440))
    d["arr"] = d.aa - d.sa
    d["dep"] = d.ad - d.sd
    for delay, raw, event in [
        ("arr", "delay_arrival_min", "aa"),
        ("dep", "delay_departure_min", "ad"),
    ]:
        good = (
            (d.reported == 1)
            & d[delay].between(-60, 600)
            & ((d[delay].clip(lower=0) - d[raw]).abs() <= 1)
        )
        if delay == "dep":
            good &= (d.departed == 1) & (d.ad >= d.aa)
        d.loc[~good, [delay, event]] = np.nan
    d["dwell"] = (d.ad - d.aa).where((d.ad - d.aa).between(0, 180))
    d["km"] = pd.to_numeric(d.distance_km, errors="coerce")
    d["pf"] = d.platform.where(
        d.platform.str.fullmatch("[0-9]{1,2}[A-Za-z]?", na=False) & d.arr.notna()
    )
    d["lat"] = d.lat.where(d.lat.between(6, 38))
    d["lng"] = d.lng.where(d.lng.between(67, 98))
    g = d.groupby("date")
    for k in ["station_code", "sd", "ad", "dep", "km"]:
        d["prev_" + k] = g[k].shift()
    d["travel"] = d.sa - d.prev_sd
    d["segment"] = d.km - d.prev_km
    d["hour"] = d.prev_sd.floordiv(60) % 24
    d["weekday"] = d.day.dt.dayofweek
    d["month"] = d.day.dt.month
    d["usable"] = (
        d.prev_dep.notna()
        & d.arr.notna()
        & (d.aa > d.prev_ad)
        & d.travel.between(2, 600)
        & d.segment.between(0.5, 900)
        & (d.segment / d.travel < 4.5)
        & (d.segment / (d.aa - d.prev_ad) < 5)
    )
    return d[
        "date train_no train_name seq station_code prev_station_code sa sd aa ad arr dep km "
        "lat lng pf dwell prev_dep travel segment hour weekday month usable".split()
    ]


def prepare(src, out):
    manifest = {}
    if out.exists():
        raise FileExistsError("Choose a new database path")
    with sqlite3.connect(out) as con:
        for path in sorted(src.glob("*.csv")):
            raw = pd.read_csv(
                path,
                dtype={"station_code": str, "train_no": str, "platform": str},
                low_memory=False,
            )
            d = clean(raw, path.stem)
            manifest[path.name] = dict(
                sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                rows=len(raw),
                duplicates=int(raw.duplicated().sum()),
                unreported=int((raw.reported != 1).sum()),
                observed=int(d.arr.notna().sum()),
                pairs=int(d.usable.sum()),
                start=d.date.min(),
                end=d.date.max(),
            )
            d.to_sql("stops", con, index=False, if_exists="append", chunksize=3000)
        for fields in (
            "train_no,station_code,date",
            "station_code,date",
            "prev_station_code,station_code,date",
            "usable,date",
        ):
            con.execute(
                "create index idx_" + fields.replace(",", "_") + " on stops(" + fields + ")"
            )
    out.with_suffix(".json").write_text(json.dumps(manifest, indent=1))
    print({k: sum(x[k] for x in manifest.values()) for k in ["rows", "observed", "pairs"]})


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    p.add_argument("target", type=Path)
    args = p.parse_args()
    prepare(args.source, args.target)
