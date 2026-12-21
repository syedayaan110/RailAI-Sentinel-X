"""Check spatial scope and a small weather join separately from operational features."""

import base64
import json
import sqlite3
import sys
import zipfile
import zlib
from pathlib import Path

import pandas as pd
from matplotlib.path import Path as Polygon


def run(uploads, database, poly, weather):
    root = Path("src/sentinelx/bundle")
    hist = json.loads(zlib.decompress(base64.b64decode((root / "history.b64").read_bytes())))
    codes = {k for t in hist.values() for k in t["stops"]}
    with zipfile.ZipFile(next(Path(uploads).rglob("RailAI_Core*.zip"))) as z:
        names = pd.read_csv(
            z.open("cleaned/india_railway_stations.csv"), dtype=str
        ).drop_duplicates("station_code", keep=False)
    names = {
        row.station_code: row.station_name.title()
        for row in names.itertuples()
        if row.station_code in codes and isinstance(row.station_name, str)
    }
    (root / "stations.json").write_text(json.dumps(names, ensure_ascii=False))
    p = []
    polygons = []
    for line in Path(poly).read_text().splitlines():
        if line.strip() == "END":
            if len(p) > 2:
                polygons.append(Polygon(p))
            p = []
        elif len(line.split()) == 2:
            p.append(tuple(map(float, line.split())))
    points = {
        (s["lng"], s["lat"])
        for t in hist.values()
        for s in t["stops"].values()
        if s["lat"] and s["lng"]
    }
    inside = sum(any(poly.contains_point(ll) for poly in polygons) for ll in points)
    db = sqlite3.connect(database)
    df = pd.read_sql(
        "select date,sa,arr from stops where "
        "station_code='NDLS' and date like '2025-%' and arr is not null",
        db,
    )
    df["time"] = (pd.to_datetime(df.date) + pd.to_timedelta(df.sa, unit="min")).dt.strftime(
        "%Y-%m-%dT%H:00"
    )
    data = pd.DataFrame(json.loads(Path(weather).read_text())["hourly"])
    joined = df.merge(data, on="time", validate="m:1")
    results = {
        "name_matches": len(names),
        "coordinates": len(points),
        "in_geofabrik_extract": inside,
        "NDLS_arrivals": len(df),
        "matched_IST_hours_rows": len(joined),
        "rain_rows": int((joined.precipitation > 0).sum()),
    }
    Path("docs/results/context.json").write_text(json.dumps(results, indent=2))


if __name__ == "__main__":
    run(*sys.argv[1:])
