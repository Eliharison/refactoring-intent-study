"""Reproduce the historical DevGPT v9 results in a new directory."""
import argparse
import csv
import json
import os
import subprocess
import sys
from pathlib import Path
from shutil import copyfile

from refactoring_intent_study.dataset import download_dataset, extract_dataset, inspect_dataset
from refactoring_intent_study.ingest import build_population
from refactoring_intent_study.io_utils import frozen_blob, read_csv, sha256_file, write_json
from refactoring_intent_study.p1 import agreement_p1, sample_p1
from refactoring_intent_study.p2 import prepare_p2

from reproducao_p2 import reproduce_p2, require


ROOT = Path(__file__).resolve().parents[1]
PILOTS = ROOT / "data/manifests/pilotos"
REFERENCES = ROOT / "outputs/tables"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def script(path, cwd, *args):
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT / "src")
    env["PYTHONUTF8"] = "1"
    subprocess.run([sys.executable, str(ROOT / path), *map(str, args)],
                   cwd=cwd, env=env, check=True)


def verify_hash(path, expected):
    require(sha256_file(path) == expected, f"SHA-256 divergente: {path}")


def historical_csv(source, target, omitted):
    """Restore the original transport schema, preserving already escaped cells."""
    rows = read_csv(source)
    if source.name == "population_paper_scope.csv":
        for row in rows:
            files = json.loads(row["source_files"])
            row["source_files"] = json.dumps([name.replace("/", chr(92)) for name in files],
                                             ensure_ascii=False)
    else:
        # This pair had no RepoLanguage in the pilot export. Current ingestion
        # also looks up Language, yielding Jupyter Notebook for this pair.
        old_pair = next(row for row in rows if row["pair_id"] == "11a9d4d0712aa51e1d7d")
        require(old_pair["repo_language"] == "Jupyter Notebook", "Metadado historico P2 inesperado")
        old_pair["repo_language"] = ""
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=[key for key in rows[0] if key not in omitted],
                                extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def verify_outputs(results, p2_reference):
    checked = {}
    for name in ("p1_pilot_results", "p2_pilot_results"):
        directory = results / name
        expected_names = {path.name for path in (REFERENCES / name).glob("*.csv")}
        generated_paths = sorted(directory.glob("*.csv"))
        require({path.name for path in generated_paths} == expected_names,
                f"Lista de tabelas divergente: {name}")
        for generated in generated_paths:
            expected = REFERENCES / name / generated.name
            require(read_csv(generated) == read_csv(expected), f"Tabela divergente: {generated}")
            checked[f"{name}/{generated.name}"] = sha256_file(generated)
    p1_file = results / "p1_pilot_results/p1_results.json"
    p1_result = read_json(p1_file)
    frozen = read_json(REFERENCES / "p1_pilot_results/p1_results.json")
    require({k: v for k, v in p1_result.items() if k != "provenance"} ==
            {k: v for k, v in frozen.items() if k != "provenance"}, "Resultados JSON P1 divergentes")
    require((p1_file.parent / "p1_results.md").read_text("utf-8") ==
            (REFERENCES / "p1_pilot_results/p1_results.md").read_text("utf-8"),
            "Relatorio Markdown P1 divergente")
    p2_file = results / "p2_pilot_results/p2_final_results.json"
    p2_result = read_json(p2_file)
    require(p2_result == {key: value for key, value in p2_reference.items() if key != "integrity"},
            "Resultados substantivos P2 divergentes")
    return checked


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, help="ZIP DevGPT v9 local. Omitir para baixar do Zenodo.")
    parser.add_argument("--out-dir", type=Path, required=True, help="Diretorio de trabalho novo.")
    args = parser.parse_args()
    out = args.out_dir.resolve()
    out.mkdir(parents=True, exist_ok=False)

    archive = args.archive.resolve() if args.archive else download_dataset(out, ROOT / "config/dataset.yaml")
    verify_hash(archive, read_json(ROOT / "data/manifests/dataset_download.json")["sha256"])
    extracted = extract_dataset(out, archive)
    inspect_dataset(extracted, out)
    build_population(extracted, out, ROOT / "config/lexicon.yaml")

    p1 = PILOTS / "p1"
    design = read_json(p1 / "sampling_design.json")
    p2 = PILOTS / "p2"
    p2_reference = read_json(REFERENCES / "p2_pilot_results/p2_final_results.json")
    integrity = p2_reference["integrity"]
    derived = out / "data/derived"
    historical_root = out / "historical"
    historical = historical_root / "data/derived"
    pop_name = design["population_file"]
    pair_name = "p2_commit_pairs.csv"
    historical_csv(derived / pop_name, historical / pop_name, {"candidate_constructs"})
    historical_csv(derived / pair_name, historical / pair_name, {"author_at", "parent_sha"})
    verify_hash(historical / pop_name, design["population_sha256"])
    verify_hash(historical / pair_name, integrity["inputs"]["pairs"]["sha256"])

    sample = sample_p1(ROOT, *(design["requested_sample_sizes"][h] for h in ("A", "B", "C")),
                       design["seed"], historical / pop_name, out_dir=out / "draw_p1")
    verify_hash(sample, design["key_sha256"])
    p1_review = out / "review_p1"
    p1_review.mkdir()
    for name in ("sample_p1.csv", "sampling_design.json", "annotator_A_p1.csv", "annotator_B_p1.csv"):
        copyfile(p1 / name, p1_review / name)
    agreement_p1(out, p1_review / "annotator_A_p1.csv", p1_review / "annotator_B_p1.csv",
                 design_dir=p1_review)

    draw = out / "draw_p2"
    cache = p2 / "internal/github.json"
    verify_hash(cache, read_json(REFERENCES / "p2_pilot_results/p2_passagem_A_unblinded_summary.json")
                ["sources_sha256"][cache.relative_to(ROOT).as_posix()])
    prepare_p2(historical_root, evidence_path=cache, out_dir=draw, seed=design["seed"])
    for case, expected in integrity["diff_sha256_by_case"].items():
        verify_hash(draw / "passagem_A" / f"{case}.diff", expected)
    for name in ("key", "eligibility"):
        entry = integrity["inputs"][name]
        verify_hash(draw / "internal" / Path(entry["path"]).name, entry["sha256"])
    verify_hash(p2 / "passagem_B/unblinded_pairs_p2.csv", integrity["inputs"]["unblinded"]["sha256"])
    for name, entry in integrity["frozen"].items():
        path = integrity["inputs"][name]["path"]
        actual_blob = frozen_blob(ROOT / path)
        require(actual_blob == entry["blob"], f"Ficha P2 congelada divergente: {path}")

    results = out / "outputs/tables"
    script("scripts/phase0_audit/reconstruir_selecao.py", out)
    require(read_json(results / "reconstrucao_selecao.json") ==
            read_json(REFERENCES / "reconstrucao_selecao.json"), "Reconstrucao literal divergente")
    script("outputs/tables/p1_pilot_results/reproduzir_p1.py", ROOT,
           "--derived", historical, "--out-dir", results / "p1_pilot_results")
    reproduce_p2(historical, p2, draw, results / "p2_pilot_results")
    checked = verify_outputs(results, p2_reference)
    write_json(out / "verificacao.json", {
        "reference_commit": "c5134b8",
        "archive_sha256": sha256_file(archive),
        "counts": {"conversations_P1": 3174, "pairs_P2": 698, "cases_P2": 18, "hunks_P2": 132},
        "historical_inputs_sha256": {name: sha256_file(historical / name) for name in (pop_name, pair_name)},
        "p2_diffs_sha256": integrity["diff_sha256_by_case"],
        "tables_sha256": checked,
        "checked_json": ["reconstrucao_selecao.json", "p1_results.json sem proveniencia",
                         "p2_final_results.json sem envelope de integridade"],
    })
    print(f"Resultados conferidos: {out / 'verificacao.json'}", flush=True)


if __name__ == "__main__":
    main()
