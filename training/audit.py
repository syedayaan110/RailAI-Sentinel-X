"""Inventory inputs in memory. Never load uploaded pickle objects or run notebooks."""

import hashlib
import io
import json
import re
import sys
import zipfile
import zlib
from pathlib import Path

import pandas as pd
import py7zr

seen = {}


def inventory(name, data, depth=0):
    sha = hashlib.sha256(data).hexdigest()
    result = {"bytes": len(data), "sha256": sha}
    if sha in seen:
        result["duplicate_of"] = seen[sha]
        return result
    seen[sha] = name
    if name.endswith(".zip") and depth < 3:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            items = archive.infolist()
            assert len(items) < 10000 and sum(i.file_size for i in items) < 350000000
            result["members"] = {
                i.filename: inventory(name + "/" + i.filename, archive.read(i), depth + 1)
                for i in items
                if not i.is_dir()
            }
    elif name.endswith(".7z"):
        with py7zr.SevenZipFile(io.BytesIO(data)) as a:
            result["contents"] = {i.filename: i.uncompressed for i in a.list()}
    elif name.lower().endswith(".csv"):
        try:
            d = pd.read_csv(io.BytesIO(data), dtype=str, encoding_errors="replace")
            result.update(
                rows=len(d),
                columns=d.columns.tolist(),
                nulls={k: int(v) for k, v in d.isna().sum().items() if v},
                duplicate_rows=int(d.duplicated().sum()),
            )
            for c in ("date", "departure_date", "first_date", "last_date"):
                if c in d:
                    t = pd.to_datetime(d[c], errors="coerce")
                    result[c] = [str(t.min()), str(t.max())]
            if "n" in d and "on_time" in d:
                result["invalid_count"] = int(
                    (
                        (pd.to_numeric(d.on_time) < 0)
                        | (pd.to_numeric(d.on_time) > pd.to_numeric(d.n))
                    ).sum()
                )
        except (ValueError, pd.errors.ParserError) as e:
            result["parse_error"] = type(e).__name__
    elif name.endswith(".ipynb"):
        result["cells"] = len(json.loads(data)["cells"])
    elif name.endswith(".joblib"):
        result["metadata_only"] = [
            s.decode() for s in re.findall(rb"[A-Za-z_]{8,50}", zlib.decompress(data)[-210:])
        ]
    elif name.endswith(".geojson"):
        result["feature_markers"] = len(re.findall(rb'"type"\s*:\s*"Feature"', data))
    return result


if __name__ == "__main__":
    files = sorted(
        (p for p in Path(sys.argv[1]).rglob("*") if p.is_file() and p.suffix != ".txt"),
        key=lambda x: x.name,
    )
    report = {p.name: inventory(p.name, p.read_bytes()) for p in files}
    Path("docs/results/inventory.json").write_text(json.dumps(report, indent=2))
    print(len(report))
