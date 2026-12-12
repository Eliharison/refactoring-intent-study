import json
from pathlib import Path
import pytest
from refactoring_intent_study.io_utils import iter_json_records, normalise_share_url, safe_extract_zip, read_csv, write_csv
import zipfile


def test_iter_json_records(tmp_path):
    path = tmp_path / "rows.json"
    path.write_text(json.dumps([{"a": 1}, {"a": 2}]))
    assert list(iter_json_records(path)) == [{"a": 1}, {"a": 2}]


def test_iter_devgpt_sources(tmp_path, monkeypatch):
    path = tmp_path / "snapshot.json"
    path.write_text(json.dumps({"Sources": [{"Type": "commit"}, {"Type": "issue"}], "Count": 2}))
    expected = [{"Type": "commit"}, {"Type": "issue"}]
    assert list(iter_json_records(path)) == expected
    monkeypatch.setattr("refactoring_intent_study.io_utils.ijson", None)
    assert list(iter_json_records(path)) == expected


def test_csv_accepts_long_prompt(tmp_path):
    path = tmp_path / "sample.csv"
    prompt = "x" * 150000
    write_csv(path, [{"prompt": prompt}])
    assert read_csv(path)[0]["prompt"] == prompt


def test_normalise_share_url():
    assert normalise_share_url("https://chat.openai.com/share/12345678-abcd-1234-abcd-123456789abc") == "share:12345678-abcd-1234-abcd-123456789abc"


def test_zip_path_traversal_rejected(tmp_path):
    zpath = tmp_path / "bad.zip"
    with zipfile.ZipFile(zpath, "w") as z:
        z.writestr("../escape.txt", "no")
    with pytest.raises(ValueError):
        safe_extract_zip(zpath, tmp_path / "extract")
