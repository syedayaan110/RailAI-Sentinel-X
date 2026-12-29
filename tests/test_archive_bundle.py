from __future__ import annotations

import io
import zipfile

import pytest

from sentinelx.archive_bundle import combine_nested_archives


def test_combines_download_zip_and_nested_user_zip(tmp_path):
    downloads = tmp_path / "downloads"
    downloads.mkdir()
    inner_buffer = io.BytesIO()
    with zipfile.ZipFile(inner_buffer, "w", compression=zipfile.ZIP_DEFLATED) as inner:
        inner.writestr(
            "data/train_delay.csv",
            "distance_km,weather,day_of_week,time_of_day,train_type,congestion,delay_min\n10,Clear,Monday,Day,Express,Low,4\n",
        )
        inner.writestr("notes/metadata.txt", "reference material")
    with zipfile.ZipFile(downloads / "kaggle_dataset.zip", "w") as outer:
        outer.writestr("uploaded/ir_train data.zip", inner_buffer.getvalue())
        outer.writestr("readme.txt", "Kaggle dataset wrapper")

    output = downloads / "combined.zip"
    report = combine_nested_archives(downloads, output)
    assert report["nested_archives_expanded"] == 1
    assert report["files_written"] == 3
    with zipfile.ZipFile(output) as bundle:
        names = set(bundle.namelist())
        assert "kaggle_dataset/uploaded/ir_train data/data/train_delay.csv" in names
        assert "kaggle_dataset/uploaded/ir_train data/notes/metadata.txt" in names
        assert "kaggle_dataset/readme.txt" in names
        assert bundle.testzip() is None


def test_rejects_unsafe_path_inside_nested_archive(tmp_path):
    downloads = tmp_path / "downloads"
    downloads.mkdir()
    inner_buffer = io.BytesIO()
    with zipfile.ZipFile(inner_buffer, "w") as inner:
        inner.writestr("../escape.csv", "x,y\n1,2\n")
    with zipfile.ZipFile(downloads / "outer.zip", "w") as outer:
        outer.writestr("nested.zip", inner_buffer.getvalue())

    with pytest.raises(ValueError, match="Unsafe ZIP member path"):
        combine_nested_archives(downloads, downloads / "combined.zip")


def test_rejects_excessive_nested_archive_depth(tmp_path):
    downloads = tmp_path / "downloads"
    downloads.mkdir()
    content = io.BytesIO()
    with zipfile.ZipFile(content, "w") as z:
        z.writestr("data.csv", "x,y\n1,2\n")
    for level in range(3):
        outer = io.BytesIO()
        with zipfile.ZipFile(outer, "w") as z:
            z.writestr(f"nested-{level}.zip", content.getvalue())
        content = outer
    with zipfile.ZipFile(downloads / "outer.zip", "w") as outer:
        outer.writestr("payload.zip", content.getvalue())

    with pytest.raises(ValueError, match="Nested ZIP depth exceeds"):
        combine_nested_archives(downloads, downloads / "combined.zip", max_nesting=1)
