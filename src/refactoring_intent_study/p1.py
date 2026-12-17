from __future__ import annotations

import csv
import hashlib
import json
import random
from collections import defaultdict
from pathlib import Path
from typing import Any

import yaml

from .estimation import STRATA, POSITIVE, agreement, estimate, sensitivity
from .io_utils import read_csv, sha256_file, write_csv, write_json
from .readers import prompt_reader

INTENT_LABELS = {"explicit", "implicit", "mixed", "no", "unclear"}
FIELDS = ["refactoring_intent", "evidence", "operation", "target", "quality_goal",
          "behavior_constraint", "annotator_confidence", "notes"]


def _unique(rows, field):
    indexed = {r[field]: r for r in rows}
    if len(indexed) != len(rows) or any(not k or not k.strip() for k in indexed):
        raise ValueError(f"{field} vazio ou duplicado.")
    return indexed


def _prompt_cells(text):
    # Split only for spreadsheet capacity, never infer turns from blank lines.
    chunks = {}
    for i, start in enumerate(range(0, len(text), 16000)):
        part = text[start:start + 16000]
        name = "developer_prompts_text" + (f"_{i+1:02}" if i else "")
        chunks[name] = part
    return chunks


def sample_p1(project_root: Path, n_a: int, n_b: int, n_c: int, seed: int,
              population_path: Path | None = None, *, out_dir: Path | None = None,
              frozen_sample: Path | None = None) -> Path:
    """Reproduce historical draw order. Only the CLI defaults to paper scope.
    The key and design stay with the coordinator. Release one CSV per rater.
    """
    pop_path = population_path or project_root / "data/derived/population.csv"
    rows = read_csv(pop_path)
    _unique(rows, "conversation_id")
    if not rows or any(r["stratum"] not in set(STRATA) for r in rows):
        raise ValueError("População vazia ou estrato inválido.")
    rng = random.Random(seed)
    requests = dict(zip(STRATA, (n_a, n_b, n_c)))
    sampled, sizes = [], {}
    for h, request in requests.items():
        if request < 0:
            raise ValueError("Tamanho de amostra não pode ser negativo.")
        members = [r for r in rows if r["stratum"] == h]
        N = len(members)
        n = min(request or N, N)
        sizes[h] = {"N_h": N, "n_h": n}
        sampled.extend(rng.sample(members, n) if n < N else members)
    rng.shuffle(sampled)
    if frozen_sample:
        original = read_csv(frozen_sample)
        fields = ("conversation_id", "stratum", "developer_prompts_text")
        if [[r[k] for k in fields] for r in sampled] != [[r[k] for k in fields] for r in original]:
            raise ValueError("Amostra divergente do piloto congelado. Exportação cancelada.")

    out = out_dir or project_root / "data/annotations"
    sample_path = out / "sample_p1.csv"
    forms = [out / f"annotator_{x}_p1.csv" for x in "AB"]
    if any(p.exists() for p in [sample_path, *forms, out / "sampling_design.json"]):
        raise FileExistsError("Destino P1 ocupado. Use --out-dir novo para preservar o piloto.")
    lexicon = project_root / "config/lexicon.yaml"
    if not lexicon.exists():
        lexicon = Path(__file__).resolve().parents[2] / "config/lexicon.yaml"
    families = yaml.safe_load(lexicon.read_text("utf-8"))["candidate_families"]
    key, template = [], []
    for row in sampled:
        cid, h = row["conversation_id"], row["stratum"]
        blind = "P-" + hashlib.sha256(cid.encode()).hexdigest()[:12]
        hits = json.loads(row.get("candidate_family_matches") or "{}")
        constructs = sorted({families[f]["construct"] for f in hits if families[f].get("include_in_union", True)})
        N, n = sizes[h]["N_h"], sizes[h]["n_h"]
        key.append({"blind_id": blind, "conversation_id": cid, "stratum": h,
                    "candidate_family_matches": hits, "candidate_constructs": constructs,
                    "population_N_h": N, "sample_n_h": n, "design_weight": N/n,
                    "inclusion_probability": n/N})
        template.append({"blind_id": blind, **_prompt_cells(row["developer_prompts_text"])})
    _unique(key, "blind_id")
    write_csv(sample_path, key)
    columns = list(max(template, key=len)) + FIELDS
    for form in forms:
        write_csv(form, template, columns)
    prompt_reader(out)
    write_json(out / "sampling_design.json", {
        "seed": seed, "population_file": pop_path.name, "population_sha256": sha256_file(pop_path),
        "key_sha256": sha256_file(sample_path), "lexicon_sha256": sha256_file(lexicon),
        "verified_against_sha256": sha256_file(frozen_sample) if frozen_sample else None,
        "strata": sizes, "requested_sample_sizes": requests, "actual_sample_size": len(key),
        "note": "Pilot SRSWOR. Preserve key separately. Prompt columns concatenate in order.",
    })
    print(f"P1: {len(key)} conversas em {out}. Distribua somente a ficha individual.")
    return sample_path


def _validated(directory, path):
    design = json.loads((directory / "sampling_design.json").read_text("utf-8"))
    key_path = directory / "sample_p1.csv"
    if design.get("key_sha256") != sha256_file(key_path):
        raise ValueError("Chave divergente ou desenho antigo. Reexporte o piloto.")
    keys = read_csv(key_path)
    _unique(keys, "conversation_id")
    expected = _unique(keys, "blind_id")
    N = {}
    for h in STRATA:
        size = design["strata"][h]
        N[h] = size["N_h"]
        n = sum(k["stratum"] == h for k in keys)
        if n != size["n_h"] or not (0 < n <= N[h] or n == N[h] == 0):
            raise ValueError(f"Desenho inconsistente no estrato {h}")
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f, strict=True)
        fields = reader.fieldnames or []
        if len(set(fields)) != len(fields) or not {"blind_id", "refactoring_intent"} <= set(fields):
            raise ValueError("Exige colunas únicas, blind_id e refactoring_intent.")
        rows = list(reader)
    actual = _unique(rows, "blind_id")
    if actual.keys() != expected.keys() or len(keys) != design["actual_sample_size"]:
        raise ValueError(f"IDs não correspondem 1:1 ({len(rows)}/{len(keys)}). "
                         f"Ausentes: {sorted(expected.keys()-actual.keys())}. "
                         f"Extras: {sorted(actual.keys()-expected.keys())}.")
    joined = []
    for ident, key in expected.items():
        row = actual[ident]
        if None in row or None in row.values():
            raise ValueError(f"Linha malformada: {ident}")
        for field in ("conversation_id", "stratum"):
            if field in row and row[field] != key[field]:
                raise ValueError(f"{field} diverge da chave: {ident}")
        label = row["refactoring_intent"].strip().lower()
        if label not in INTENT_LABELS:
            raise ValueError(f"{ident} sem rótulo válido. Use {sorted(INTENT_LABELS)}.")
        joined.append({**key, "label": label})
    return joined, N


def analyze_p1(project_root: Path, annotations_path: Path, bootstrap: int = 2000,
               seed: int = 20261110, *, design_dir: Path | None = None) -> dict[str, Any]:
    """bootstrap and seed retained for old callers. Inference is deterministic."""
    rows, N = _validated(design_dir or project_root / "data/annotations", annotations_path)
    labels = {h: [r["label"] for r in rows if r["stratum"] == h] for h in STRATA}
    results = {
        "rows_received": len(rows), "rows_labeled": len(rows),
        "annotations_sha256": sha256_file(annotations_path),
        "method": "SRSWOR. HT total and precision, recall ratio of HT totals. FPC design SE (Taylor for recall). "
                  "95% CIs project simultaneous exact hypergeometric intervals (Bonferroni). "
                  "zero_upper_95 is marginal one-sided. Null indicates undefined denominator or unavailable SE.",
        "unclear_sensitivity_bounds": {}, "unclear_as_positive": {},
    }
    for scope in POSITIVE:
        low = results[scope] = estimate(labels, N, scope)
        high = results["unclear_as_positive"][scope] = estimate(labels, N, scope, True)
        results["unclear_sensitivity_bounds"][scope] = sensitivity(low, high)

    families = defaultdict(list)
    for row in rows:
        if row["stratum"] == "B":
            for family in json.loads(row["candidate_family_matches"]):
                if family != "generic_contrast":
                    families[family].append(row["label"])
    results["candidate_family_diagnostics"] = [
        {"family": f, "annotated_hits_in_B_sample": len(group),
         "broad_positive": sum(y in POSITIVE["broad"] for y in group),
         "conditional_precision_estimate": sum(y in POSITIVE["broad"] for y in group) / len(group),
         "unclear": group.count("unclear"), "note": "Overlapping families. Unclear counted negative."}
        for f, group in sorted(families.items())
    ]
    out = design_dir or project_root / "outputs/tables"
    write_json(out / "p1_results.json", results)
    lines = ["# P1 — piloto", "", results["method"], "", "Principal com unclear negativo. Sensibilidade no JSON.",
             "", "| Definição | Métrica | Estimativa | IC 95% |", "|---|---|---:|---|"]
    for scope in POSITIVE:
        for metric in ("total_ht", "baseline_precision", "baseline_recall",
                       "expanded_precision_A_plus_B", "expanded_recall_A_plus_B"):
            point, ci = results[scope][metric], results[scope][metric + "_95ci"]
            fmt = lambda x: f"{x:.4f}" if x is not None else "ND"
            limits = " a ".join(map(fmt, ci)) if ci else "ND"
            lines.append(f"| {scope} | {metric} | {fmt(point)} | {limits} |")
    (out / "p1_results.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"Resultados P1 em {out}")
    return results


def agreement_p1(project_root: Path, annotator_a: Path, annotator_b: Path,
                 *, design_dir: Path | None = None) -> dict[str, Any]:
    directory = design_dir or project_root / "data/annotations"
    if annotator_a.samefile(annotator_b):
        raise ValueError("Forneça duas fichas independentes.")
    a, _ = _validated(directory, annotator_a)
    b, _ = _validated(directory, annotator_b)
    # Both arrays are in frozen key order, regardless of sheet sorting.
    pairs = [(x["label"], y["label"]) for x, y in zip(a, b)]
    labels = sorted(INTENT_LABELS)
    result = agreement(pairs, labels)
    result["by_stratum"] = {}
    for h in STRATA:
        subset = [pair for pair, row in zip(pairs, a) if row["stratum"] == h]
        if subset:
            result["by_stratum"][h] = agreement(subset, labels)
    result["note"] = "Acordo nominal pré-adjudicação, 5 categorias fixas, sem pesos. Kappa nulo se marginais constantes idênticas."
    write_json((design_dir or project_root / "outputs/tables") / "p1_interrater_agreement.json", result)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return result
