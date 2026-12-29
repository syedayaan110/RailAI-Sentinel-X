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


@pytest.mark.parametrize("limits", [{"max_members": 1}, {"max_uncompressed_bytes": 3}])
def test_failed_refresh_preserves_existing_bundle(tmp_path, limits):
    output = tmp_path / "final.zip"
    with zipfile.ZipFile(output, "w") as z:
        z.writestr("previous.csv", "old")
    with zipfile.ZipFile(tmp_path / "fresh.zip", "w") as z:
        z.writestr("a.csv", "abc")
        z.writestr("b.csv", "def")
    with pytest.raises(ValueError, match="exceeds"):
        combine_nested_archives(tmp_path, output, **limits)
    with zipfile.ZipFile(output) as previous:
        assert previous.read("previous.csv") == b"old"
    assert not list(tmp_path.glob("railai-nested-*"))


def test_bundle_cli_writes_github_output_after_success(tmp_path, monkeypatch, capsys):
    import json

    from sentinelx.archive_bundle import main

    destination = tmp_path / "result.zip"
    receipt = tmp_path / "receipt.txt"
    with zipfile.ZipFile(tmp_path / "data.zip", "w") as z:
        z.writestr("folder/", b"")
        z.writestr("folder/sample.csv", b"value\n1")
    monkeypatch.setattr(
        "sys.argv",
        [
            "sentinelx-archive-bundle",
            str(tmp_path),
            str(destination),
            "--github-output",
            str(receipt),
        ],
    )
    main()
    assert json.loads(capsys.readouterr().out)["files_written"] == 1
    assert receipt.read_text().strip() == f"archive={destination.resolve()}"


def test_invalid_bundle_inputs_leave_no_output(tmp_path):
    output = tmp_path / "bundle.zip"
    for folder, options in [
        (tmp_path / "missing", {}),
        (tmp_path, {"max_members": 0}),
        (tmp_path, {}),
    ]:
        with pytest.raises(ValueError):
            combine_nested_archives(folder, output, **options)
    with zipfile.ZipFile(tmp_path / "empty.zip", "w") as archive:
        archive.writestr("empty/", b"")
    with pytest.raises(ValueError, match="no files"):
        combine_nested_archives(tmp_path, output)
    assert not output.exists()
