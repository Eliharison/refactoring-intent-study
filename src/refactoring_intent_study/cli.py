from __future__ import annotations

import argparse
from pathlib import Path

from .ingest import build_population
from .p1 import agreement_p1, analyze_p1, sample_p1
from .p2 import prepare_p2, checkout_p2_case, detect_p2_refactorings


def _default_root() -> Path:
    return Path.cwd().resolve()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="refstudy",
        description="Pipeline reprodutível para o estudo DevGPT — P1 (filtro lexical) e P2 (intenção/código).",
    )
    parser.add_argument("--root", type=Path, default=_default_root(), help="Diretório raiz do repositório (padrão: diretório atual).")
    sub = parser.add_subparsers(dest="command", required=True)

    dataset = sub.add_parser("dataset", help="Baixar, extrair e inspecionar o snapshot DevGPT.")
    dataset_sub = dataset.add_subparsers(dest="dataset_command", required=True)
    dload = dataset_sub.add_parser("download", help="Baixa DevGPT v9 do Zenodo e verifica MD5/SHA-256.")
    dload.add_argument("--force", action="store_true", help="Baixa novamente mesmo que o arquivo exista.")
    dextract = dataset_sub.add_parser("extract", help="Extrai DevGPT.zip com proteção contra ZIP path traversal.")
    dextract.add_argument("--archive", type=Path, default=Path("data/raw/DevGPT.zip"))
    dextract.add_argument("--force", action="store_true")
    dinspect = dataset_sub.add_parser("inspect", help="Conta arquivos JSON e registros do snapshot extraído.")
    dinspect.add_argument("--input", type=Path, default=Path("data/raw/extracted"))

    build = sub.add_parser("build-population", help="Constrói população única, estratos A/B/C e pares de commit.")
    build.add_argument("--input", type=Path, default=Path("data/raw/extracted"))
    build.add_argument("--lexicon", type=Path, default=Path("config/lexicon.yaml"))

    sample = sub.add_parser("sample-p1", help="Sorteia amostra P1 e exporta formulários A/B.")
    sample.add_argument("--n-a", type=int, default=30, help="Tamanho piloto no estrato A (0=censo).")
    sample.add_argument("--n-b", type=int, default=40, help="Tamanho piloto no estrato B (0=censo).")
    sample.add_argument("--n-c", type=int, default=30, help="Tamanho piloto no estrato C (0=censo).")
    sample.add_argument("--seed", type=int, default=20261110)
    sample.add_argument("--population", type=Path, default=Path("data/derived/population_paper_scope.csv"))
    sample.add_argument("--frozen-sample", type=Path, help="CSV anterior para conferir IDs, estratos, ordem e prompts.")
    sample.add_argument("--out-dir", type=Path, default=Path("data/manifests/pilotos/p1"))

    agreement = sub.add_parser("agreement-p1", help="Acordo bruto, kappa e AC1 nominal antes da adjudicação.")
    agreement.add_argument("--annotator-a", type=Path)
    agreement.add_argument("--annotator-b", type=Path)

    analyze = sub.add_parser("analyze-p1", help="Calcula estimativas P1 a partir de adjudicated_p1.csv.")
    for command in (agreement, analyze):
        command.add_argument("--design-dir", type=Path, default=Path("data/manifests/pilotos/p1"))
    analyze.add_argument("--annotations", type=Path)
    analyze.add_argument("--bootstrap", type=int, help="Obsoleto. Os ICs são determinísticos.")
    analyze.add_argument("--seed", type=int, help="Obsoleto. Os ICs são determinísticos.")

    p2 = sub.add_parser("prepare-p2", help="Exporta pares explícitos conversa–commit e fichas Stepwise.")
    p2.add_argument("--evidence", type=Path, help="Manifesto GitHub com parents e evidence para o mini-piloto.")
    p2.add_argument("--out-dir", type=Path)
    p2.add_argument("--target", type=int, choices=range(15, 21), default=18)
    p2.add_argument("--seed", type=int, default=20261110)

    checkout = sub.add_parser("checkout-p2", help="Baixa um único repositório/commit P2 e cria worktrees before/after.")
    checkout.add_argument("--case-id", required=True, help="Ex.: CASE_00001 (gerado por prepare-p2).")
    checkout.add_argument("--clone-root", type=Path, default=None)

    detect = sub.add_parser("detect-p2", help="Executa RefactoringMiner nos casos P2 já preparados.")
    detect.add_argument("--binary", type=Path, required=True, help="Caminho para RefactoringMiner/RefactoringMiner.bat.")
    detect.add_argument("--timeout", type=int, default=900)

    return parser


def _resolve(root: Path, path: Path) -> Path:
    return path if path.is_absolute() else (root / path).resolve()


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    root = args.root.resolve()
    if args.command == "dataset":
        from .dataset import download_dataset, extract_dataset, inspect_dataset
        config = root / "config" / "dataset.yaml"
        if args.dataset_command == "download":
            download_dataset(root, config, force=args.force)
        elif args.dataset_command == "extract":
            archive = _resolve(root, args.archive)
            extract_dataset(root, archive, force=args.force)
        elif args.dataset_command == "inspect":
            inspect_dataset(_resolve(root, args.input), root)
    elif args.command == "build-population":
        build_population(_resolve(root, args.input), root, _resolve(root, args.lexicon))
    elif args.command == "sample-p1":
        sample_p1(root, args.n_a, args.n_b, args.n_c, args.seed, _resolve(root, args.population),
                  out_dir=_resolve(root, args.out_dir),
                  frozen_sample=_resolve(root, args.frozen_sample) if args.frozen_sample else None)
    elif args.command == "agreement-p1":
        directory = _resolve(root, args.design_dir)
        agreement_p1(root, _resolve(root, args.annotator_a or directory / "annotator_A_p1.csv"),
                     _resolve(root, args.annotator_b or directory / "annotator_B_p1.csv"), design_dir=directory)
    elif args.command == "analyze-p1":
        directory = _resolve(root, args.design_dir)
        analyze_p1(root, _resolve(root, args.annotations or directory / "adjudicated_p1.csv"), design_dir=directory)
    elif args.command == "prepare-p2":
        evidence = _resolve(root, args.evidence) if args.evidence else None
        out = args.out_dir or (Path("data/manifests/pilotos/p2") if evidence else None)
        prepare_p2(root, evidence_path=evidence, out_dir=_resolve(root, out) if out else None,
                   target=args.target, seed=args.seed)
    elif args.command == "checkout-p2":
        clone_root = _resolve(root, args.clone_root) if args.clone_root else None
        checkout_p2_case(root, args.case_id, clone_root)
    elif args.command == "detect-p2":
        detect_p2_refactorings(root, _resolve(root, args.binary), args.timeout)


if __name__ == "__main__":
    main()
