"""Execute the reference workflow in a fresh directory on the host or in Docker."""
import argparse
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run(*args):
    subprocess.run([sys.executable, *args], cwd=ROOT, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=Path, default=ROOT / "runs")
    parser.add_argument("--input", type=Path, default=ROOT / "input")
    parser.add_argument("--motor", choices=("matplotlib", "reportlab"), default="matplotlib")
    args = parser.parse_args()
    if not __debug__:
        parser.error("Execute sem -O para preservar as verificações.")
    archive = args.input.resolve() / "DevGPT.zip"
    source = ["--archive", archive] if archive.is_file() else []
    out = args.runs.resolve() / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    print(f"Destino da execução: {out}", flush=True)
    run("-m", "pytest", "-q", "-p", "no:cacheprovider")
    run("scripts/reproduzir_estudo.py", "--out-dir", out, *source)
    run("paper/figures/gerar_figuras.py", "--motor", args.motor,
        "--tables-dir", out / "outputs/tables", "--out-dir", out / "figuras")
    run("paper/suplementar_estratoA/extrair_estratoA.py", "--offline",
        "--run-dir", out, "--out-dir", out / "suplementar")
    print(f"Execução concluída em {out}")


if __name__ == "__main__":
    main()
