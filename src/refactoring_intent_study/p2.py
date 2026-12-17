from __future__ import annotations

import json
import re
from collections import Counter
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

from .io_utils import read_csv, sha256_file, write_csv, write_json
from .stepwise import REPO, draw, export_passages, parse_hunks, repository_order, valid_sha

MONTHS = "january february march april may june july august september october november december".split()


def utc_day(value: str | None) -> date | None:
    """English date-only labels are calendar days by convention, never instants.
    DevGPT sometimes prefixes the date with a display name and a bullet.
    """
    value = (value or "").rsplit("•", 1)[-1].strip()
    match = re.fullmatch(r"([a-zA-Z]+)\s+(\d{1,2}),\s*(\d{4})", value)
    try:
        if match:
            month, day, year = match.groups()
            return date(int(year), MONTHS.index(month.lower()) + 1, int(day))
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
            return date.fromisoformat(value)
        stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return stamp.astimezone(timezone.utc).date() if stamp.tzinfo else None
    except (ValueError, OverflowError):
        return None


def timing(row):
    conv = utc_day(row.get("date_of_conversation") or row.get("DateOfConversation"))
    commit = utc_day(row.get("commit_at") or row.get("CommitAt"))
    source = "commit_at"
    if not commit:
        commit = utc_day(row.get("author_at") or row.get("AuthorAt"))
        source = "author_at"
    known = bool(conv and commit)
    return {
        "conversation_day_utc": str(conv) if conv else "",
        "commit_day_utc": str(commit) if commit else "",
        "date_source": source if commit else "unknown",
        "temporal_order_valid": known and conv <= commit,
        "same_utc_day": known and conv == commit,
        "temporal_order_unknown": not known,
        "temporal_order_invalid": known and conv > commit,
    }


def _lineage(row, parents):
    sha = row.get("commit_sha", "").lower()
    row["commit_sha"] = sha
    supplied = (row.get("parent_sha") or "").lower()
    lineage = parents.get(sha, [supplied] if supplied else None)
    if not valid_sha(sha):
        return "invalid_sha"
    if lineage is None:
        return "unverified"
    if not lineage:
        return "root"
    if len(lineage) != 1:
        return "merge"
    parent = lineage[0].lower()
    if not valid_sha(parent) or parent == sha or (supplied and supplied != parent):
        return "invalid_parent"
    row["parent_sha"] = parent
    return "single_parent"


def _counts(rows):
    unique = {}
    for r in rows:
        if valid_sha(r["commit_sha"]):
            unique.setdefault(r["commit_sha"], r)
    single = [r for r in unique.values() if r["parent_status"] == "single_parent"]
    return {
        "pairs": len(rows), "unique_conversations": len({r["conversation_id"] for r in rows}),
        "repositories": len({r["repo_name"].casefold() for r in rows}),
        "unique_valid_sha": len(unique), "unique_valid_sha_parent": len(single),
        "parent_status_by_sha": dict(Counter(r["parent_status"] for r in unique.values())),
        "pair_languages": dict(Counter(r.get("repo_language") or "unknown" for r in rows)),
        "single_parent_commit_languages": dict(Counter(r.get("repo_language") or "unknown" for r in single)),
        **{k: sum(r[k] for r in rows) for k in ("temporal_order_valid", "same_utc_day",
                                                "temporal_order_unknown", "temporal_order_invalid")},
    }


def prepare_p2(project_root: Path, *, evidence_path: Path | None = None,
               out_dir: Path | None = None, target: int = 18, seed: int = 20261110) -> dict[str, Any]:
    """No lexical gate. Same-day links are compatible but cannot establish precedence.
    Parent and patch coverage are distinct. Never impute unavailable Git objects.
    """
    path = project_root / "data/derived/p2_commit_pairs.csv"
    pairs = read_csv(path)
    if not pairs:
        raise ValueError("Nenhum par P2.")
    source = json.loads(evidence_path.read_text("utf-8")) if evidence_path else {}
    parents = source.get("parents", {})
    for i, row in enumerate(pairs, 1):
        row["case_id"] = f"CASE_{i:05d}"
        row.update(timing(row))
        row["parent_status"] = _lineage(row, parents)
        row.setdefault("parent_sha", "")
    volume = Counter(r["repo_name"].casefold() for r in pairs)
    top, n = volume.most_common(1)[0]
    dominant = top if n > len(pairs) / 2 else None
    compatible = [r for r in pairs if r["temporal_order_valid"] and r.get("developer_prompts_text", "").strip()
                  and REPO.fullmatch(r["repo_name"]) and valid_sha(r["commit_sha"])]
    candidates = [r for r in compatible if r["parent_status"] == "single_parent"]
    available = {}
    for row in candidates:
        repo, sha = row["repo_name"], row["commit_sha"]
        record = source.get("evidence", {}).get(sha)
        if record and repo.casefold() == record["repo"].casefold():
            hunks = parse_hunks(row, record)
            if hunks:
                available[repo, sha] = hunks
    ready = [r for r in candidates if (r["repo_name"], r["commit_sha"]) in available]

    def funnel(group):
        return {stage: _counts([r for r in subset if (r["repo_name"].casefold() == dominant) == group])
                for stage, subset in [("all", pairs), ("dated_prompt_sha", compatible),
                                      ("single_parent", candidates), ("complete_code_patch", ready)]}

    summary = {
        **_counts(pairs), "pairs_sha256": sha256_file(path),
        "evidence_sha256": sha256_file(evidence_path) if evidence_path else None,
        "dominant_repository": next((r["repo_name"] for r in pairs if r["repo_name"].casefold() == dominant), None),
        "dominant_share": n / len(pairs) if dominant else None,
        "groups": {"dominant": funnel(True), "others": funnel(False)},
        "criteria": [
            "Dominant = strict majority of all pairs. Repository names are clusters, not proof of independence.",
            "Count SHA once across forks. Language = RepoLanguage, first observation per SHA, not hunk language.",
            "Require observable prompt, valid repo and SHA, conversation day <= commit day UTC. Same day unresolved.",
            "Require one distinct 40-hex parent. No missing, root or merge cases in the pilot.",
            "Patch coverage is partial. Require full textual diff, source code and 1–500 changed lines for manual review.",
            "Shuffle repositories then SHAs with seed, one per round, skip unavailable cases, cap two per repo.",
            "No lexical filter. Links do not establish causality. Do not infer prevalence from this pilot.",
        ],
        "strictly_earlier_single_parent": _counts([r for r in candidates if not r["same_utc_day"]]),
    }
    if not out_dir and not evidence_path:
        # Historical checkout index. No paths to identifiable worktrees in blind forms.
        out = project_root / "data/annotations"
        fields = ["case_id", "conversation_id", "repo_name", "repo_language", "commit_sha", "parent_sha",
                  "parent_status", "artifact_url", "commit_message", "date_of_conversation", "commit_at",
                  "author_at", "linkage_evidence", "linkage_type", *timing({})]
        write_csv(out / "p2_unblinding_key.csv", pairs, fields)
        write_csv(out / "stepwise_compare_p2.csv", pairs, fields + [
            "developer_prompts_text", "assistant_answers_text", "I_dev", "S_llm", "L1_goal", "L2_operation", "L3_target"])
        if not (out / "stepwise_blind_p2.csv").exists():
            write_csv(out / "stepwise_blind_p2.csv", [], ["case_id", "functional_equivalence", "commit_class"])
    dest = out_dir or project_root / ("data/manifests/pilotos/p2" if evidence_path else "data/derived")
    if evidence_path:
        ranks = {k: i for i, k in enumerate(repository_order(compatible, seed), 1)}
        audit = []
        for r in pairs:
            sha = r["commit_sha"]
            k = r["repo_name"], sha
            audit.append({**{f: r.get(f, "") for f in (
                "pair_id", "conversation_id", "repo_name", "repo_language", "commit_sha", "parent_sha",
                "parent_status", "conversation_day_utc", "commit_day_utc", "same_utc_day",
                "temporal_order_valid", "temporal_order_unknown", "temporal_order_invalid")},
                "draw_rank": ranks.get(k, ""), "usable_code_diff": k in available,
                "patch_status": source.get("log", {}).get(sha, "not_collected")})
        if (dest / "passagem_A").exists():
            raise FileExistsError("Passagem A já existe. Escolha outro destino.")
        write_csv(dest / "internal/eligibility.csv", audit)
        write_json(dest / "p2_summary.json", summary)
        selected = draw(compatible, available, seed, target)
        summary["pilot"] = {"seed": seed, "target": target,
                            **export_passages(dest, selected, available, candidates)}
        summary["pilot"]["by_repository"] = dict(Counter(repo for repo, _ in selected))
    write_json(dest / "p2_summary.json", summary)
    print(f"P2: {len(pairs)} pares. Funil em {dest / 'p2_summary.json'}")
    return summary


def checkout_p2_case(project_root: Path, case_id: str, clone_root: Path | None = None) -> dict[str, Any]:
    """Fetch one explicitly linked GitHub repo/commit and build before/after worktrees."""
    import re
    import subprocess
    import shutil

    if not re.fullmatch(r"CASE_[0-9]{5}", case_id):
        raise ValueError("case_id deve seguir o formato CASE_00001 gerado pelo pipeline.")
    key_path = project_root / "data" / "annotations" / "p2_unblinding_key.csv"
    if not key_path.exists():
        raise FileNotFoundError("Execute `prepare-p2` antes de `checkout-p2`.")
    keys = read_csv(key_path)
    matches = [r for r in keys if r.get("case_id") == case_id]
    if not matches:
        raise ValueError(f"case_id não encontrado: {case_id}")
    row = matches[0]
    repo_name = row.get("repo_name", "")
    sha = row.get("commit_sha", "")
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo_name):
        raise ValueError(f"Nome de repositório GitHub inválido/ausente: {repo_name!r}")
    if not re.fullmatch(r"[0-9a-fA-F]{7,40}", sha):
        raise ValueError(f"SHA de commit inválido/ausente: {sha!r}")
    git = shutil.which("git")
    if not git:
        raise RuntimeError("Git não encontrado no PATH. Instale Git for Windows / Git e tente novamente.")

    root = clone_root or (project_root / "data" / "raw" / "repos")
    root.mkdir(parents=True, exist_ok=True)
    slug = repo_name.replace("/", "__")
    repo_dir = root / slug
    repo_url = f"https://github.com/{repo_name}.git"

    def run(cmd: list[str], timeout: int = 900) -> str:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=False)
        if proc.returncode != 0:
            raise RuntimeError(
                f"Comando falhou ({proc.returncode}): {' '.join(cmd)}\n"
                f"STDOUT:\n{proc.stdout[-4000:]}\nSTDERR:\n{proc.stderr[-4000:]}"
            )
        return proc.stdout.strip()

    if not (repo_dir / ".git").exists():
        run([git, "clone", "--filter=blob:none", "--no-checkout", repo_url, str(repo_dir)], timeout=1800)
    else:
        # Refresh remote refs, but do not silently change the target SHA.
        run([git, "-C", str(repo_dir), "fetch", "--filter=blob:none", "origin"], timeout=1800)
    run([git, "-C", str(repo_dir), "fetch", "--filter=blob:none", "origin", sha], timeout=1800)
    parent_sha = run([git, "-C", str(repo_dir), "rev-parse", f"{sha}^"], timeout=120)

    case_dir = project_root / "data" / "raw" / "code_bundles" / case_id
    before_dir = case_dir / "before"
    after_dir = case_dir / "after"
    case_dir.mkdir(parents=True, exist_ok=True)
    if before_dir.exists() or after_dir.exists():
        raise FileExistsError(f"Pacote já existe: {case_dir}. Remova manualmente se quiser recriar.")
    run([git, "-C", str(repo_dir), "worktree", "add", "--detach", str(before_dir), parent_sha], timeout=900)
    run([git, "-C", str(repo_dir), "worktree", "add", "--detach", str(after_dir), sha], timeout=900)

    from .io_utils import write_json, write_csv
    manifest = {
        "case_id": case_id,
        "repo_name": repo_name,
        "repo_url": repo_url,
        "repository_cache": str(repo_dir),
        "commit_sha": sha,
        "parent_sha": parent_sha,
        "before_directory": str(before_dir),
        "after_directory": str(after_dir),
        "source": "DevGPT explicit GitHub Commit source record",
        "warning": "This worktree pair is a code evidence bundle. It does not prove that every change was generated by ChatGPT.",
    }
    write_json(case_dir / "case_manifest.json", manifest)
    index_path = project_root / "data" / "derived" / "p2_code_bundles.csv"
    existing = read_csv(index_path) if index_path.exists() else []
    existing = [r for r in existing if r.get("case_id") != case_id]
    existing.append({"case_id": case_id, "repo_name": repo_name, "commit_sha": sha,
                     "parent_sha": parent_sha, "before_directory": str(before_dir),
                     "after_directory": str(after_dir), "manifest": str(case_dir / "case_manifest.json")})
    write_csv(index_path, existing)
    key_path = project_root / "data" / "annotations" / "p2_unblinding_key.csv"
    if key_path.exists():
        key_rows = read_csv(key_path)
        for key_row in key_rows:
            if key_row.get("case_id") == case_id:
                key_row["parent_sha"] = parent_sha
        write_csv(key_path, key_rows)
    compare_path = project_root / "data" / "annotations" / "stepwise_compare_p2.csv"
    if compare_path.exists():
        compare_rows = read_csv(compare_path)
        for compare_row in compare_rows:
            if compare_row.get("case_id") == case_id:
                compare_row["parent_sha"] = parent_sha
        write_csv(compare_path, compare_rows)
    print(json.dumps(manifest, ensure_ascii=False, indent=2))
    return manifest


def detect_p2_refactorings(project_root: Path, binary: Path, timeout: int = 900) -> dict[str, Any]:
    """Run RefactoringMiner at each checked-out commit; preserves raw JSON and logs."""
    import shutil
    import subprocess
    from .io_utils import write_json, write_csv

    index_path = project_root / "data" / "derived" / "p2_code_bundles.csv"
    key_path = project_root / "data" / "annotations" / "p2_unblinding_key.csv"
    if not index_path.exists() or not key_path.exists():
        raise FileNotFoundError("Execute prepare-p2 e checkout-p2 antes de detect-p2.")
    binary_path = str(binary)
    if not (Path(binary_path).exists() or shutil.which(binary_path)):
        raise FileNotFoundError(f"Binário RefactoringMiner não encontrado: {binary_path}")
    bundles = read_csv(index_path)
    keys = {r.get("case_id"): r for r in read_csv(key_path)}
    output_dir = project_root / "outputs" / "refactoring_miner"
    log_dir = project_root / "outputs" / "logs" / "refactoring_miner"
    output_dir.mkdir(parents=True, exist_ok=True)
    log_dir.mkdir(parents=True, exist_ok=True)
    report = []
    for bundle in bundles:
        case_id = bundle.get("case_id", "")
        key = keys.get(case_id, {})
        repo_dir = Path(bundle.get("before_directory", "")).parent.parent.parent / "repos" / (key.get("repo_name", "").replace("/", "__"))
        # Prefer manifest repository cache, which may be outside the standard project directory.
        manifest_path = Path(bundle.get("manifest", ""))
        if manifest_path.exists():
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            repo_dir = Path(manifest["repository_cache"])
        else:
            repo_dir = project_root / "data" / "raw" / "repos" / key.get("repo_name", "").replace("/", "__")
        result_file = output_dir / f"{case_id}.json"
        log_file = log_dir / f"{case_id}.log"
        result_file.unlink(missing_ok=True)
        cmd = [binary_path, "-c", str(repo_dir), key.get("commit_sha", ""), "-json", str(result_file)]
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=False)
            log_file.write_text(
                f"COMMAND: {' '.join(cmd)}\nRETURN_CODE: {proc.returncode}\n\nSTDOUT:\n{proc.stdout}\n\nSTDERR:\n{proc.stderr}",
                encoding="utf-8"
            )
            report.append({"case_id": case_id, "return_code": proc.returncode,
                           "json_output": str(result_file) if result_file.exists() else "",
                           "log": str(log_file), "status": "ok" if proc.returncode == 0 else "failed"})
        except subprocess.TimeoutExpired as exc:
            log_file.write_text(f"TIMEOUT after {timeout}s\n{exc}", encoding="utf-8")
            report.append({"case_id": case_id, "return_code": "timeout", "json_output": "",
                           "log": str(log_file), "status": "timeout"})
        except OSError as exc:
            log_file.write_text(f"EXECUTION ERROR\n{exc}", encoding="utf-8")
            report.append({"case_id": case_id, "return_code": "execution_error", "json_output": "",
                           "log": str(log_file), "status": "failed"})
    write_csv(output_dir / "detector_run_manifest.csv", report)
    summary = {"cases": len(report), "ok": sum(r["status"] == "ok" for r in report),
               "failed": sum(r["status"] == "failed" for r in report),
               "timeout": sum(r["status"] == "timeout" for r in report),
               "warning": "RefactoringMiner is an auxiliary detector, not ground truth. Validate detected and non-detected commits manually."}
    write_json(output_dir / "summary.json", summary)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return summary
