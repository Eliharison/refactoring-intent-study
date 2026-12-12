from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .io_utils import read_csv, write_csv, write_json


def prepare_p2(project_root: Path) -> dict[str, Any]:
    pairs_path = project_root / "data" / "derived" / "p2_commit_pairs.csv"
    if not pairs_path.exists():
        raise FileNotFoundError("Execute build-population antes de prepare-p2.")
    pairs = read_csv(pairs_path)
    # Passagem A é verdadeiramente cega: não inclui prompt, resposta, mensagem do commit,
    # URL, SHA ou nome do repositório. O coordenador prepara pacotes de código com case_id.
    blind_fields = [
        "case_id", "code_bundle_id", "local_case_path",
        "Spec_before_L0", "Spec_before_L1", "Spec_before_L2", "Spec_before_L3",
        "Spec_after_L0", "Spec_after_L1", "Spec_after_L2", "Spec_after_L3",
        "responsibility_changes", "structural_events", "test_status", "uncertainty",
        "evidence_refs", "assessor_notes"
    ]
    compare_fields = [
        "case_id", "conversation_id", "repo_name", "repo_language", "commit_sha", "parent_sha",
        "commit_at", "artifact_url", "commit_message", "date_of_conversation", "linkage_evidence",
        "linkage_type", "temporal_order_valid", "temporal_order_unknown", "developer_prompts_text",
        "assistant_answers_text", "D_goal", "D_operation", "D_target", "D_constraints",
        "S_operation", "S_target", "S_rationale", "D_to_S", "S_to_C", "D_to_C",
        "additional_change_class", "adjudication_status", "Spec_before_L0", "Spec_before_L1",
        "Spec_before_L2", "Spec_before_L3", "Spec_after_L0", "Spec_after_L1", "Spec_after_L2",
        "Spec_after_L3", "responsibility_changes", "structural_events", "test_status",
        "uncertainty", "evidence_refs", "assessor_notes"
    ]
    blind_rows = []
    compare_rows = []
    unblinding_rows = []
    for idx, row in enumerate(pairs, 1):
        conv_date = row.get("date_of_conversation", "")
        commit_date = row.get("commit_at", "")
        temporal_valid = bool(conv_date and commit_date and conv_date <= commit_date)
        temporal_unknown = not (conv_date and commit_date)
        case_id = f"CASE_{idx:05d}"
        blind_rows.append({"case_id": case_id, "code_bundle_id": case_id, "local_case_path": ""})
        base = {
            "case_id": case_id,
            "conversation_id": row.get("conversation_id", ""),
            "repo_name": row.get("repo_name", ""),
            "repo_language": row.get("repo_language", ""),
            "commit_sha": row.get("commit_sha", ""),
            "parent_sha": "",
            "commit_at": commit_date,
            "artifact_url": row.get("artifact_url", ""),
            "commit_message": row.get("commit_message", ""),
            "date_of_conversation": conv_date,
            "linkage_evidence": row.get("linkage_evidence", ""),
            "linkage_type": row.get("linkage_type", ""),
            "temporal_order_valid": temporal_valid,
            "temporal_order_unknown": temporal_unknown,
            "developer_prompts_text": row.get("developer_prompts_text", ""),
            "assistant_answers_text": row.get("assistant_answers_text", ""),
        }
        compare_rows.append(base)
        unblinding_rows.append({
            "case_id": case_id,
            "conversation_id": row.get("conversation_id", ""),
            "repo_name": row.get("repo_name", ""),
            "repo_language": row.get("repo_language", ""),
            "commit_sha": row.get("commit_sha", ""),
            "parent_sha": "",
            "commit_at": commit_date,
            "artifact_url": row.get("artifact_url", ""),
            "commit_message": row.get("commit_message", ""),
            "date_of_conversation": conv_date,
            "linkage_evidence": row.get("linkage_evidence", ""),
            "temporal_order_valid": temporal_valid,
            "temporal_order_unknown": temporal_unknown,
        })
    out = project_root / "data" / "annotations"
    out.mkdir(parents=True, exist_ok=True)
    write_csv(out / "stepwise_blind_p2.csv", blind_rows, blind_fields)
    write_csv(out / "stepwise_compare_p2.csv", compare_rows, compare_fields)
    write_csv(out / "p2_unblinding_key.csv", unblinding_rows)
    summary = {
        "pairs": len(pairs),
        "temporal_order_valid": sum(1 for r in compare_rows if r["temporal_order_valid"]),
        "temporal_order_unknown": sum(1 for r in compare_rows if r["temporal_order_unknown"]),
        "temporal_order_invalid": sum(1 for r in compare_rows if not r["temporal_order_valid"] and not r["temporal_order_unknown"]),
        "note": "P2 pairs are extracted from explicit DevGPT commit source records; documentary linkage is not proof of causal use. P2 is not filtered by the lexical baseline.",
        "blinding": "stepwise_blind_p2.csv omits conversation and commit metadata; keep p2_unblinding_key.csv and stepwise_compare_p2.csv under coordinator control until Pass A is frozen.",
    }
    write_json(project_root / "data" / "derived" / "p2_summary.json", summary)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print("Fichas exportadas. A Passagem A não contém conversa nem mensagem de commit; o coordenador deve preparar pacotes de código pseudonimizados.")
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
    blind_path = project_root / "data" / "annotations" / "stepwise_blind_p2.csv"
    if blind_path.exists():
        blind_rows = read_csv(blind_path)
        for blind_row in blind_rows:
            if blind_row.get("case_id") == case_id:
                blind_row["local_case_path"] = str(case_dir)
        write_csv(blind_path, blind_rows)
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
