from __future__ import annotations

import json
import random
import math
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from .io_utils import read_csv, read_jsonl, write_csv, write_json

INTENT_LABELS = {"explicit", "implicit", "mixed", "no", "unclear"}
STRICT_POSITIVE = {"explicit"}
BROAD_POSITIVE = {"explicit", "implicit", "mixed"}


def sample_p1(project_root: Path, n_a: int, n_b: int, n_c: int, seed: int, population_path: Path | None = None) -> Path:
    pop_path = population_path or project_root / "data" / "derived" / "population.csv"
    if not pop_path.exists():
        raise FileNotFoundError("Execute `refstudy build-population` antes de `sample-p1`.")
    rows = read_csv(pop_path)
    rng = random.Random(seed)
    requests = {"A": n_a, "B": n_b, "C": n_c}
    sampled: list[dict[str, Any]] = []
    sizes: dict[str, dict[str, int]] = {}
    for stratum in ("A", "B", "C"):
        members = [r for r in rows if r["stratum"] == stratum]
        n_population = len(members)
        requested = requests[stratum]
        if requested < 0:
            raise ValueError("Tamanho de amostra não pode ser negativo.")
        n_sample = min(requested, n_population) if requested else n_population
        selected = rng.sample(members, n_sample) if n_sample < n_population else members
        sizes[stratum] = {"N_h": n_population, "n_h": n_sample}
        for row in selected:
            item = dict(row)
            item["population_N_h"] = n_population
            item["sample_n_h"] = n_sample
            item["inclusion_probability"] = (n_sample / n_population) if n_population else 0
            item["design_weight"] = (n_population / n_sample) if n_sample else ""
            sampled.append(item)
    rng.shuffle(sampled)
    out_dir = project_root / "data" / "annotations"
    out_dir.mkdir(parents=True, exist_ok=True)

    # Export one shared sample and two independent annotation sheets.
    sample_path = out_dir / "sample_p1.csv"
    write_csv(sample_path, sampled)
    fields = [
        "conversation_id", "stratum", "baseline_match", "candidate_matches", "candidate_family_matches",
        "developer_prompts_text", "assistant_answers_text", "refactoring_intent", "intent_specificity",
        "intent_author", "operation_family", "target_entity_type", "quality_goal", "behavior_constraint",
        "mixed_change", "evidence_turn_index", "annotator_confidence", "notes"
    ]
    for annotator in ("A", "B"):
        template = []
        for row in sampled:
            template.append({k: row.get(k, "") for k in fields})
        write_csv(out_dir / f"annotator_{annotator}_p1.csv", template, fields)
    write_json(out_dir / "sampling_design.json", {
        "seed": seed,
        "population_file": str(pop_path),
        "strata": sizes,
        "requested_sample_sizes": requests,
        "actual_sample_size": len(sampled),
        "note": "Pilot default sizes must not be treated as final inferential sample size. Preserve inclusion probabilities and design weights.",
    })
    print(f"Amostra P1 gerada: {sample_path} ({len(sampled)} conversas)")
    print("Preencha annotator_A_p1.csv e annotator_B_p1.csv separadamente; adjudique em adjudicated_p1.csv.")
    return sample_path


def _label(row: dict[str, str]) -> str:
    return (row.get("refactoring_intent") or "").strip().lower()


def _is_positive(label: str, scope: str) -> bool:
    return label in (STRICT_POSITIVE if scope == "strict" else BROAD_POSITIVE)


def wilson_interval(successes: int, total: int, z: float = 1.959963984540054) -> tuple[float, float]:
    if total <= 0:
        return (float("nan"), float("nan"))
    p = successes / total
    denom = 1 + z * z / total
    centre = (p + z * z / (2 * total)) / denom
    margin = z * math.sqrt((p * (1 - p) / total) + (z * z / (4 * total * total))) / denom
    return max(0.0, centre - margin), min(1.0, centre + margin)


def _percentile(values: list[float], q: float) -> float:
    values = sorted(v for v in values if math.isfinite(v))
    if not values:
        return float("nan")
    pos = (len(values) - 1) * q
    lo = int(math.floor(pos)); hi = int(math.ceil(pos))
    if lo == hi:
        return values[lo]
    return values[lo] + (values[hi] - values[lo]) * (pos - lo)


def _bootstrap_recall(labels_by_stratum: dict[str, list[int]], N: dict[str, int],
                      strict: bool, iterations: int, seed: int) -> tuple[float, float]:
    rng = random.Random(seed)
    sims = []
    for _ in range(iterations):
        ph: dict[str, float] = {}
        for s in ("A", "B", "C"):
            values = labels_by_stratum.get(s, [])
            if not values or N.get(s, 0) == 0:
                ph[s] = 0.0
            else:
                observed = sum(values) / len(values)
                sample = [rng.choice(values) for _ in range(len(values))]
                boot_value = sum(sample) / len(sample)
                # Approximate finite-population correction for SRS without replacement.
                fpc = math.sqrt(max(0.0, 1.0 - (len(values) / N[s])))
                ph[s] = observed + (boot_value - observed) * fpc
        total = sum(N.get(s, 0) * ph[s] for s in ("A", "B", "C"))
        numerator = N.get("A", 0) * ph["A"]
        if total > 0:
            sims.append(numerator / total)
    return _percentile(sims, .025), _percentile(sims, .975)


def _compute_scope(rows: list[dict[str, str]], N: dict[str, int], scope: str, bootstrap: int, seed: int) -> dict[str, Any]:
    by_stratum: dict[str, list[int]] = {"A": [], "B": [], "C": []}
    unknown_by_stratum: Counter[str] = Counter()
    sample_counts: Counter[str] = Counter()
    for row in rows:
        s = row.get("stratum", "")
        if s not in by_stratum:
            continue
        label = _label(row)
        if label not in INTENT_LABELS:
            continue
        sample_counts[s] += 1
        if label == "unclear":
            unknown_by_stratum[s] += 1
            continue
        by_stratum[s].append(1 if _is_positive(label, scope) else 0)
    p: dict[str, float | None] = {}
    relevant_total: dict[str, float] = {}
    for s in ("A", "B", "C"):
        vals = by_stratum[s]
        p[s] = (sum(vals) / len(vals)) if vals else None
        relevant_total[s] = (N.get(s, 0) * p[s]) if p[s] is not None else float("nan")
    if any(p[s] is None for s in ("A", "B", "C")):
        recall = expanded_recall = float("nan")
    else:
        total = sum(relevant_total.values())
        recall = relevant_total["A"] / total if total else float("nan")
        expanded = relevant_total["A"] + relevant_total["B"]
        expanded_recall = expanded / total if total else float("nan")
    ppv = p["A"]
    expanded_ppv = (
        (relevant_total["A"] + relevant_total["B"]) / (N.get("A", 0) + N.get("B", 0))
        if p["A"] is not None and p["B"] is not None and (N.get("A", 0) + N.get("B", 0)) > 0
        else float("nan")
    )
    ci_recall = _bootstrap_recall(by_stratum, N, scope == "strict", bootstrap, seed)
    a_binary = by_stratum["A"]
    ppv_ci = wilson_interval(sum(a_binary), len(a_binary))
    return {
        "scope": scope,
        "N_by_stratum": N,
        "n_annotated_complete_by_stratum": {s: len(by_stratum[s]) for s in by_stratum},
        "n_unclear_by_stratum": dict(unknown_by_stratum),
        "positive_prevalence_by_stratum": p,
        "estimated_relevant_count_by_stratum": relevant_total,
        "baseline_recall": recall,
        "baseline_recall_bootstrap_95ci": ci_recall,
        "baseline_precision": ppv,
        "baseline_precision_wilson_95ci": ppv_ci,
        "expanded_recall_A_plus_B": expanded_recall,
        "expanded_precision_A_plus_B": expanded_ppv,
        "miss_rate": 1 - recall if math.isfinite(recall) else float("nan"),
        "unclear_handling": "unclear excluded from complete-case point estimate; count and lower/upper sensitivity bounds are reported separately",
        "bootstrap_note": "Stratified percentile bootstrap with approximate finite-population correction within each stratum; a census stratum contributes no sampling variance.",
    }


def analyze_p1(project_root: Path, annotations_path: Path, bootstrap: int = 2000, seed: int = 20261110) -> dict[str, Any]:
    rows = read_csv(annotations_path)
    if not rows:
        raise ValueError("Arquivo de anotação vazio.")
    required = {"conversation_id", "stratum", "refactoring_intent"}
    missing = required - set(rows[0].keys())
    if missing:
        raise ValueError(f"Colunas ausentes na anotação: {sorted(missing)}")
    invalid = sorted({ _label(r) for r in rows if _label(r) and _label(r) not in INTENT_LABELS })
    if invalid:
        raise ValueError(f"Rótulos inválidos em refactoring_intent: {invalid}; use {sorted(INTENT_LABELS)}")
    design_path = project_root / "data" / "annotations" / "sampling_design.json"
    if not design_path.exists():
        raise FileNotFoundError("sampling_design.json não encontrado. Execute sample-p1.")
    import json
    design = json.loads(design_path.read_text(encoding="utf-8"))
    N = {s: int(design["strata"][s]["N_h"]) for s in ("A", "B", "C")}
    missing_labels = [r.get("conversation_id", "") for r in rows if _label(r) not in INTENT_LABELS]
    if missing_labels:
        raise ValueError(
            f"Há {len(missing_labels)} linhas sem rótulo válido. Complete todas as linhas com explicit/implicit/mixed/no/unclear; "
            "não descarte silenciosamente não resposta de anotação."
        )
    complete = rows
    results = {
        "annotations_file": str(annotations_path),
        "rows_received": len(rows),
        "rows_labeled": sum(1 for r in rows if _label(r) in INTENT_LABELS),
        "bootstrap_iterations": bootstrap,
        "seed": seed,
        "strict": _compute_scope(complete, N, "strict", bootstrap, seed),
        "broad": _compute_scope(complete, N, "broad", bootstrap, seed + 1),
        "warning": "Resultados preliminares dependem do desenho amostral e da qualidade dos rótulos; interpretar apenas dentro do snapshot DevGPT v9 e da definição de população.",
    }

    # Family-level conditional precision among the annotated B sample.
    family_rows: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row in complete:
        if row.get("stratum") != "B":
            continue
        try:
            fams = json.loads(row.get("candidate_family_matches") or "{}")
        except json.JSONDecodeError:
            fams = {}
        for family in fams:
            if family == "generic_contrast":
                continue
            family_rows[family].append(row)
    family_report = []
    for family, subset in sorted(family_rows.items()):
        known = [r for r in subset if _label(r) != "unclear"]
        positive = sum(1 for r in known if _is_positive(_label(r), "broad"))
        ci = wilson_interval(positive, len(known))
        family_report.append({
            "family": family,
            "annotated_hits_in_B_sample": len(known),
            "broad_positive": positive,
            "conditional_precision_estimate": positive / len(known) if known else None,
            "wilson_95ci": ci,
            "note": "Term families can overlap; do not sum family counts or estimates as if disjoint. Small subgroup n means wide uncertainty.",
        })
    results["candidate_family_diagnostics"] = family_report

    # Bounds for unclear cases: treat all unclear as negative (lower positive prevalence)
    # versus all unclear as positive (upper positive prevalence), separately by stratum.
    unclear_bounds = {}
    for scope in ("strict", "broad"):
        lo_p, hi_p = {}, {}
        for s in ("A", "B", "C"):
            labels_s = [_label(r) for r in rows if r.get("stratum") == s]
            n_s = len(labels_s)
            if n_s == 0:
                lo_p[s] = hi_p[s] = None
                continue
            known_positive = sum(1 for lab in labels_s if lab != "unclear" and _is_positive(lab, scope))
            unclear_n = sum(1 for lab in labels_s if lab == "unclear")
            lo_p[s] = known_positive / n_s
            hi_p[s] = (known_positive + unclear_n) / n_s
        def bound_recall(ph, lower):
            if any(ph[s] is None for s in ("A", "B", "C")):
                return None
            nums = {s: N[s] * ph[s] for s in ("A", "B", "C")}
            total = sum(nums.values())
            return nums["A"] / total if total else None
        # Worst/best ratio bounds: minimise numerator and maximise denominator, and vice versa.
        lower = None
        upper = None
        if all(lo_p[s] is not None for s in ("A", "B", "C")):
            lower_num = N["A"] * lo_p["A"]
            lower_den = lower_num + N["B"] * hi_p["B"] + N["C"] * hi_p["C"]
            upper_num = N["A"] * hi_p["A"]
            upper_den = upper_num + N["B"] * lo_p["B"] + N["C"] * lo_p["C"]
            lower = lower_num / lower_den if lower_den else None
            upper = upper_num / upper_den if upper_den else None
        unclear_bounds[scope] = {
            "positive_prevalence_lower_by_stratum": lo_p,
            "positive_prevalence_upper_by_stratum": hi_p,
            "baseline_recall_lower_bound": lower,
            "baseline_recall_upper_bound": upper,
            "note": "Conservative bounds treat unclear labels as negative/positive in each stratum; report with complete-case point estimate."
        }
    results["unclear_sensitivity_bounds"] = unclear_bounds

    out_dir = project_root / "outputs" / "tables"
    out_dir.mkdir(parents=True, exist_ok=True)
    write_json(out_dir / "p1_results.json", results)
    report_lines = [
        "# Resultados P1 (automáticos)",
        "",
        f"Anotações: {results['rows_labeled']} de {results['rows_received']}",
        "",
        "| Métrica | Estrita | Ampla |",
        "|---|---:|---:|",
        f"| Recall baseline | {results['strict']['baseline_recall']:.4f} | {results['broad']['baseline_recall']:.4f} |",
        f"| Precisão baseline | {results['strict']['baseline_precision']:.4f} | {results['broad']['baseline_precision']:.4f} |",
        f"| Recall filtro expandido A+B | {results['strict']['expanded_recall_A_plus_B']:.4f} | {results['broad']['expanded_recall_A_plus_B']:.4f} |",
        f"| Precisão filtro expandido A+B | {results['strict']['expanded_precision_A_plus_B']:.4f} | {results['broad']['expanded_precision_A_plus_B']:.4f} |",
        "",
        "ICs bootstrap/Wilson estão em `p1_results.json`. `unclear` fica fora da estimativa complete-case principal; reportar frequência e análise de sensibilidade antes de submeter.",
        "Famílias lexicais se sobrepõem: não somar os valores de diagnóstico por família.",
    ]
    (out_dir / "p1_results.md").write_text("\n".join(report_lines), encoding="utf-8")
    print("Resultados gravados em outputs/tables/p1_results.json e p1_results.md")
    return results


def agreement_p1(project_root: Path, annotator_a: Path, annotator_b: Path) -> dict[str, Any]:
    a = {r["conversation_id"]: _label(r) for r in read_csv(annotator_a) if r.get("conversation_id")}
    b = {r["conversation_id"]: _label(r) for r in read_csv(annotator_b) if r.get("conversation_id")}
    common = sorted(set(a) & set(b))
    pairs = [(a[k], b[k]) for k in common if a[k] in INTENT_LABELS and b[k] in INTENT_LABELS]
    n = len(pairs)
    if n == 0:
        raise ValueError("Nenhum caso com rótulos válidos nos dois avaliadores.")
    observed = sum(1 for x, y in pairs if x == y) / n
    labels = sorted(INTENT_LABELS)
    row_counts = Counter(x for x, _ in pairs)
    col_counts = Counter(y for _, y in pairs)
    expected = sum(row_counts[l] * col_counts[l] for l in labels) / (n * n)
    kappa = (observed - expected) / (1 - expected) if expected < 1 else 1.0
    matrix = {x: {y: sum(1 for a1, b1 in pairs if a1 == x and b1 == y) for y in labels} for x in labels}
    result = {"n_common": n, "raw_agreement": observed, "cohen_kappa": kappa, "labels": labels, "confusion_matrix": matrix,
              "warning": "Reportar distribuição/prevalência junto a Kappa; o coeficiente pode ser afetado por prevalência. Adjudicação não substitui os rótulos originais."}
    from .io_utils import write_json
    write_json(project_root / "outputs" / "tables" / "p1_interrater_agreement.json", result)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return result
