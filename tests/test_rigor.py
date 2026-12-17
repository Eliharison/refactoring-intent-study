import json
from collections import Counter
from datetime import date
from math import comb
from pathlib import Path

import pytest

from refactoring_intent_study.estimation import agreement, estimate, hypergeom_upper
from refactoring_intent_study.ingest import build_population
from refactoring_intent_study.io_utils import read_csv, write_csv, write_json
from refactoring_intent_study.p1 import agreement_p1, analyze_p1, sample_p1
from refactoring_intent_study.p2 import prepare_p2, timing, utc_day
from refactoring_intent_study.stepwise import draw, parse_hunks

LEXICON = Path(__file__).resolve().parents[1] / "config/lexicon.yaml"


@pytest.fixture
def pilot(tmp_path):
    path = tmp_path / "frame.csv"
    rows = [{"conversation_id": f"devgpt_{h}{i}", "stratum": h,
             "developer_prompts_text": f"First {i}\n\nLast", "assistant_answers_text": "SECRET",
             "matched_terms": "SECRET", "lexical_families": "SECRET"}
            for h in "ABC" for i in range(60)]
    write_csv(path, rows)
    out = tmp_path / "pilot"
    sample_p1(tmp_path, 30, 40, 30, 20261110, path, out_dir=out)
    return out


def test_blind_whitelist_and_frozen_order(pilot):
    key = read_csv(pilot / "sample_p1.csv")
    assert Counter(r["stratum"] for r in key) == {"A": 30, "B": 40, "C": 30}
    for name in "AB":
        form = read_csv(pilot / f"annotator_{name}_p1.csv")
        assert len(form) == len({r["blind_id"] for r in form}) == 100
        for row, internal in zip(form, key):
            assert {f for f, v in row.items() if v} == {"blind_id", "developer_prompts_text"}
            assert set(row) == {"blind_id", "developer_prompts_text", "refactoring_intent", "evidence",
                                "operation", "target", "quality_goal", "behavior_constraint",
                                "annotator_confidence", "notes"}
            assert row["blind_id"] == internal["blind_id"]
            assert row["developer_prompts_text"] == "First " + internal["conversation_id"][8:] + "\n\nLast"
            assert "devgpt_" not in str(row) and "SECRET" not in str(row)


@pytest.mark.parametrize("defect", ["missing", "duplicate", "foreign", "stratum", "extra"])
def test_reject_non_bijective_inputs_for_both_commands(pilot, defect):
    a, b = (pilot / f"annotator_{x}_p1.csv" for x in "AB")
    rows = [dict(r, refactoring_intent="no") for r in read_csv(a)]
    write_csv(a, rows)
    if defect == "missing":
        rows.pop()
    elif defect == "duplicate":
        rows[-1] = rows[0]
    elif defect == "foreign":
        rows[0]["blind_id"] = "unknown"
    elif defect == "stratum":
        rows[0]["stratum"] = "D"
    else:
        rows.append(dict(rows[0], blind_id="unknown"))
    write_csv(b, rows)
    for fn, args in [(analyze_p1, (b,)), (agreement_p1, (a, b))]:
        with pytest.raises(ValueError, match="99/100" if defect == "missing" else None):
            fn(pilot.parent, *args, design_dir=pilot)


def test_snapshot_collapse_precedes_scope_and_preserves_order(tmp_path):
    source = tmp_path / "input"
    for i in range(9):
        sharing = {"URL": f"https://chatgpt.com/share/123456789012?i={i}",
                   "Conversations": [{"Prompt": "extract method", "Answer": "refactor"}]}
        if i in (7, 8):
            sharing["Conversations"].append({"Prompt": f"simplify {i}", "Answer": "refactor"})
        write_json(source / f"{i}.json", [{"Type": "issue" if not i else "pr", "ChatgptSharing": [sharing]}])
    summary = build_population(source, tmp_path, LEXICON)
    assert summary["unique_conversations"] == 1
    frame = tmp_path / "data/derived/population_paper_scope.csv"
    row, = read_csv(frame)
    assert row["stratum"] == "B" and row["source_count"] == "9"
    assert json.loads(row["candidate_constructs"]) == ["quality_goal", "structural_operation"]
    sample_p1(tmp_path, 0, 0, 0, 1, frame)
    blind, = read_csv(tmp_path / "data/annotations/annotator_A_p1.csv")
    assert blind["developer_prompts_text"] == "extract method\n\nsimplify 7"
    assert "refactor" not in blind["developer_prompts_text"]


def test_exact_hypergeometric_and_non_degenerate_recall():
    N, n = 2467, 30
    upper = hypergeom_upper(N, n)
    assert upper == 233
    assert 20 * comb(N - upper, n) >= comb(N, n) > 20 * comb(N-upper-1, n)
    assert hypergeom_upper(30, 30) == 0
    report = estimate({"A": ["explicit"] * 30, "B": ["no"] * 40, "C": ["no"] * n},
                      {"A": 116, "B": 591, "C": N}, "strict")
    assert report["strata"]["C"]["zero_upper_95"] == upper
    for metric in ("baseline_recall", "baseline_precision", "expanded_recall_A_plus_B"):
        assert report[metric] == 1
        lo, hi = report[metric + "_95ci"]
        assert 0 < lo < hi == 1


def test_ht_fpc_unequal_weights_unclear_and_undefined_recall():
    labels = {"A": ["explicit", "no"], "B": ["implicit", "unclear"], "C": ["no"]}
    N = {"A": 10, "B": 20, "C": 1}
    report = estimate(labels, N, "broad")
    assert report["total_ht"] == 15
    assert report["strata"]["A"]["variance_ht"] == pytest.approx(20)
    assert report["total_ht_se"] ** 2 == pytest.approx(110)
    assert report["baseline_recall"] == pytest.approx(1/3)
    assert report["expanded_precision_A_plus_B"] == .5
    assert estimate(labels, N, "broad", True)["total_ht"] == 25
    assert estimate(labels, N, "strict")["total_ht"] == 5
    empty = estimate({h: ["no"] for h in N}, N, "strict")
    assert empty["baseline_recall"] is None
    json.dumps(empty, allow_nan=False)


def test_gwet_and_degenerate_kappa(pilot):
    result = agreement([("y", "y"), ("n", "y"), ("n", "n"), ("n", "n")], ["y", "n"])
    assert result["gwet_ac1"] == pytest.approx((.75 - 2*.375*.625)/(1-2*.375*.625))
    assert result["cohen_kappa"] == pytest.approx(.5)
    a, b = (pilot / f"annotator_{x}_p1.csv" for x in "AB")
    rows = [dict(r, refactoring_intent="no") for r in read_csv(a)]
    rows[0]["refactoring_intent"] = "unclear"
    write_csv(a, rows)
    write_csv(b, reversed(rows))
    result = agreement_p1(pilot.parent, a, b, design_dir=pilot)
    assert result["gwet_ac1"] == result["cohen_kappa"] == 1
    assert any(v["cohen_kappa"] is None and v["gwet_ac1"] == 1 for v in result["by_stratum"].values())


@pytest.mark.parametrize("raw", ["August 21, 2023", "Name•August 21, 2023", "2023-08-21",
                                 "2023-08-22T01:00:00+02:00", "2023-08-20T23:00:00-03:00"])
def test_utc_day(raw):
    assert utc_day(raw) == date(2023, 8, 21)
    info = timing({"DateOfConversation": raw, "CommitAt": "bad", "AuthorAt": "2023-08-21T05:01:00Z"})
    assert info["temporal_order_valid"] and info["same_utc_day"] and info["date_source"] == "author_at"


def test_unknown_invalid_and_precedence():
    assert utc_day("February 29, 2023") is None
    assert timing({"commit_at": "2023-01-01"})["temporal_order_unknown"]
    r = timing({"DateOfConversation": "August 21, 2023", "CommitAt": "2023-08-21T00:05:00+01:00"})
    assert r["temporal_order_invalid"] and not r["same_utc_day"]
    assert timing({"DateOfConversation": "July 31, 2023", "CommitAt": "2023-08-01T00:00:00Z"})["temporal_order_valid"]


def test_p2_full_export_and_repository_cap(tmp_path):
    rows, evidence, parents = [], {}, {}
    for i in range(30):
        repo = f"owner/project{i%10}"
        sha, parent = f"{i+1:040x}", "f"*40
        rows.append({"repo_name": repo, "commit_sha": sha, "conversation_id": f"secret{i}",
                     "date_of_conversation": "August 21, 2023", "commit_at": "2023-08-22T00:00:00Z",
                     "developer_prompts_text": "hidden prompt", "assistant_answers_text": "hidden answer"})
        parents[sha] = [parent]
        evidence[sha] = {"repo": repo, "parents": [parent], "total": 2,
                         "files": [{"filename": "secret.py", "additions": 1, "deletions": 1,
                                    "patch": f"@@ -1 +1 @@ hidden\\n-x = 1\\n+x = 2 # {repo} {sha}".replace("\\n", "\n")}]}
    rows.extend(dict(rows[0], conversation_id=f"other{i}") for i in range(40))
    write_csv(tmp_path / "data/derived/p2_commit_pairs.csv", rows)
    path = tmp_path / "github.json"
    write_json(path, {"parents": parents, "evidence": evidence})
    out = tmp_path / "result"
    summary = prepare_p2(tmp_path, evidence_path=path, out_dir=out)
    assert summary["groups"]["dominant"]["all"]["pairs"] == 43
    assert summary["unique_valid_sha_parent"] == 30
    assert summary["pilot"]["commits"] == 18
    assert max(summary["pilot"]["by_repository"].values()) <= 2
    assert len({r["commit_sha"] for r in read_csv(out / "internal/pilot_key.csv")}) == 18
    blind = out / "passagem_A"
    assert len(read_csv(blind / "hunks.csv")) == 18
    for p in blind.iterdir():
        text = p.read_text("utf-8")
        assert not any(token in text for token in ["owner", "secret", "hidden", "RefactoringMiner", "00000000"])
    assert "hidden prompt" in (out / "internal/passagem_B.csv").read_text("utf-8")
    with pytest.raises(ValueError, match="insuficiente"):
        draw(rows, {}, 123, 15)
    evidence[sha]["files"][0]["patch"] = "@@ -1 +1,2 @@\n-a\n+b"
    assert not parse_hunks(dict(rows[29], parent_sha=parent), evidence[sha])
