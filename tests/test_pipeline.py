import json
from pathlib import Path

from refactoring_intent_study.ingest import build_population
from refactoring_intent_study.p1 import sample_p1, analyze_p1
from refactoring_intent_study.p2 import prepare_p2

PROJECT = Path(__file__).resolve().parents[1]
FIXTURE = PROJECT / "tests" / "fixtures" / "devgpt_sample"


def _copy_fixture(tmp_path):
    import shutil
    extracted = tmp_path / "data" / "raw" / "extracted"
    shutil.copytree(FIXTURE, extracted)
    for d in ["derived", "annotations", "manifests", "raw"]:
        (tmp_path / "data" / d).mkdir(parents=True, exist_ok=True)
    (tmp_path / "outputs" / "tables").mkdir(parents=True, exist_ok=True)
    return extracted


def test_build_population_builds_strata_and_p2_without_lexical_filter(tmp_path):
    extracted = _copy_fixture(tmp_path)
    summary = build_population(extracted, tmp_path, PROJECT / "config" / "lexicon.yaml")
    assert summary["unique_conversations"] == 3
    assert summary["population_strata"] == {"A": 1, "B": 1, "C": 1}
    assert summary["p2_explicit_commit_pairs"] == 1
    assert summary["paper_scope"]["strata_with_observable_prompt"] == {"A": 1, "B": 1, "C": 0}
    assert summary["paper_scope"]["unique_artifact_urls_with_baseline"] == {"commit": 1, "issue": 0, "file": 0}
    from refactoring_intent_study.io_utils import read_csv
    assert len(read_csv(tmp_path / "data/derived/population_paper_scope.csv")) == 2
    pairs = (tmp_path / "data" / "derived" / "p2_commit_pairs.csv").read_text(encoding="utf-8-sig")
    assert "aaaaaaaaaaaaaaaa" in pairs


def test_paper_scope_excludes_missing_prompt(tmp_path):
    extracted = _copy_fixture(tmp_path)
    path = next(extracted.glob("*.json"))
    records = json.loads(path.read_text(encoding="utf-8"))
    records[0]["ChatgptSharing"][0]["Conversations"] = []
    path.write_text(json.dumps({"Sources": records}), encoding="utf-8")
    summary = build_population(extracted, tmp_path, PROJECT / "config" / "lexicon.yaml")
    assert summary["paper_scope"]["without_observable_prompt"] == 1
    assert summary["paper_scope"]["with_observable_prompt"] == 1


def test_paper_scope_includes_devgpt_code_file_type(tmp_path):
    extracted = _copy_fixture(tmp_path)
    path = next(extracted.glob("*.json"))
    records = json.loads(path.read_text(encoding="utf-8"))
    records[2]["Type"] = "code file"
    path.write_text(json.dumps({"Sources": records}), encoding="utf-8")
    summary = build_population(extracted, tmp_path, PROJECT / "config" / "lexicon.yaml")
    assert summary["paper_scope"]["strata_with_observable_prompt"] == {"A": 1, "B": 1, "C": 1}


def test_sample_p1_exports_two_annotator_sheets(tmp_path):
    extracted = _copy_fixture(tmp_path)
    build_population(extracted, tmp_path, PROJECT / "config" / "lexicon.yaml")
    sample_p1(tmp_path, 30, 40, 30, 7)
    assert (tmp_path / "data/annotations/annotator_A_p1.csv").exists()
    assert (tmp_path / "data/annotations/annotator_B_p1.csv").exists()
    design = json.loads((tmp_path / "data/annotations/sampling_design.json").read_text())
    assert design["actual_sample_size"] == 3


def test_prepare_p2_exports_blind_and_comparison_forms(tmp_path):
    extracted = _copy_fixture(tmp_path)
    build_population(extracted, tmp_path, PROJECT / "config" / "lexicon.yaml")
    summary = prepare_p2(tmp_path)
    assert summary["pairs"] == 1
    blind = (tmp_path / "data/annotations/stepwise_blind_p2.csv").read_text(encoding="utf-8-sig")
    compare = (tmp_path / "data/annotations/stepwise_compare_p2.csv").read_text(encoding="utf-8-sig")
    assert "developer_prompts_text" not in blind.splitlines()[0]
    assert "developer_prompts_text" in compare.splitlines()[0]


def test_analyze_p1_estimators(tmp_path):
    extracted = _copy_fixture(tmp_path)
    build_population(extracted, tmp_path, PROJECT / "config" / "lexicon.yaml")
    sample_p1(tmp_path, 0, 0, 0, 7)
    sample_path = tmp_path / "data/annotations/sample_p1.csv"
    import csv
    rows=[]
    with sample_path.open(encoding="utf-8-sig", newline="") as f:
        rows=list(csv.DictReader(f))
    labels = {"A":"explicit", "B":"mixed", "C":"no"}
    for row in rows:
        row["refactoring_intent"] = labels[row["stratum"]]
    out=tmp_path / "data/annotations/adjudicated_p1.csv"
    with out.open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    result = analyze_p1(tmp_path, out, bootstrap=100, seed=7)
    assert result["strict"]["baseline_recall"] == 1.0
    assert result["broad"]["expanded_recall_A_plus_B"] == 1.0


def test_analyze_p1_reports_unclear_bounds(tmp_path):
    extracted = _copy_fixture(tmp_path)
    build_population(extracted, tmp_path, PROJECT / "config" / "lexicon.yaml")
    sample_p1(tmp_path, 0, 0, 0, 9)
    import csv
    sample_path = tmp_path / "data/annotations/sample_p1.csv"
    with sample_path.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    labels = {"A": "explicit", "B": "unclear", "C": "no"}
    for row in rows:
        row["refactoring_intent"] = labels[row["stratum"]]
    out = tmp_path / "data/annotations/adjudicated_p1.csv"
    with out.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    result = analyze_p1(tmp_path, out, bootstrap=50, seed=9)
    bounds = result["unclear_sensitivity_bounds"]["broad"]
    assert bounds["baseline_recall_lower_bound"] is not None
    assert bounds["baseline_recall_upper_bound"] is not None


def test_analyze_p1_refuses_missing_labels(tmp_path):
    extracted = _copy_fixture(tmp_path)
    build_population(extracted, tmp_path, PROJECT / "config" / "lexicon.yaml")
    sample_p1(tmp_path, 0, 0, 0, 10)
    import csv
    sample_path = tmp_path / "data/annotations/sample_p1.csv"
    with sample_path.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    rows[0]["refactoring_intent"] = ""
    out = tmp_path / "data/annotations/adjudicated_p1.csv"
    with out.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    import pytest
    with pytest.raises(ValueError, match="sem rótulo válido"):
        analyze_p1(tmp_path, out, bootstrap=20, seed=10)
