"""Offline, text-only companions for large CSV cells and multi-file diffs."""
from html import escape
from pathlib import Path

from .io_utils import read_csv

STYLE = """
body{margin:3em auto;padding:0 4%;max-width:78rem;color:#172936;background:#f6f8fa;font:16px/1.5 system-ui}
h1{font-size:1.55rem}summary{cursor:pointer;font-weight:650;padding:.85em 1em;color:#155568}
details{background:white;margin:.5em 0;border:1px solid #d2dfe4;border-radius:.4rem}
pre{font:14px/1.55 Consolas,monospace;white-space:pre-wrap;overflow-wrap:anywhere;
margin:0;padding:1em;border-top:1px solid #edf1f4;tab-size:4}
span{display:block;min-height:1.5em}.del{background:#ffede9}.add{background:#e0f7eb}
.hunk{background:#e3eff8;color:#184c66;font-weight:bold;margin:1em 0 .3em}
"""


def _write(path, title, hint, sections):
    with path.open("w", encoding="utf-8", newline="\n") as f:
        f.write('<!doctype html><html lang="pt-BR"><meta charset="utf-8">'
                '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'">'
                '<meta name="viewport" content="width=device-width,initial-scale=1">'
                f"<title>{title}</title><style>{STYLE}</style><body><h1>{title}</h1><p>{hint}</p>")
        for ident, body in sections:
            f.write(f"<details><summary>{escape(ident)}</summary><pre>{body}</pre></details>\n")
        f.write("</body></html>")


def prompt_reader(out: Path):
    rows = read_csv(out / "annotator_A_p1.csv")
    sections = ((r["blind_id"], escape("".join(v for k, v in r.items() if k.startswith("developer_prompts_text"))))
                for r in rows)
    _write(out / "prompts.html", "P1 · Pedidos do desenvolvedor",
           "Abra cada ID para ler o texto contínuo. Registre a decisão na sua planilha.", sections)


def diff_reader(public: Path):
    def sections():
        for row in read_csv(public / "stepwise_blind_p2.csv"):
            case = row["case_id"]
            lines = (public / f"{case}.diff").read_text("utf-8").split("\n")
            body = []
            for line in lines:
                kind = {"-": "del", "+": "add", "@": "hunk"}.get(line[:1], "")
                body.append(f'<span class="{kind}">{escape(line)}</span>')
            yield case, "".join(body)
    _write(public / "diffs.html", "P2 · Passagem A",
           "− antes · + depois · espaço para contexto comum. Registre cada bloco em hunks.csv e cada caso na ficha de commits.",
           sections())
