"""Figuras vetoriais de P1 e P2. Execute com Python 3.11+ de qualquer diretório.

    python paper/figures/gerar_figuras.py

Preferência: Matplotlib >= 3.8. Alternativa offline: --motor reportlab
(ReportLab 4, Times New Roman e Segoe UI Symbol do Windows, pdftoppm
do Poppler no PATH). A geometria em pontos e as fontes têm o mesmo
tamanho nos dois motores. O programa só grava os seis arquivos de figura.
"""
from __future__ import annotations

import argparse
import importlib.util
import csv
import json
import math
import os
import subprocess
from collections import Counter
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

OUT = Path(__file__).resolve().parent
TABLES = OUT.parents[1] / "outputs" / "tables"
P1, P2 = TABLES / "p1_pilot_results", TABLES / "p2_pilot_results"
W, H = 7.16 * 72, 3.1 * 72
INK, NAVY, TEAL, GOLD = "#162E41", "#194E78", "#006E69", "#E6AB43"
MUTED, GRAY, GRID, LIGHT = "#445969", "#D8E0E5", "#C5D2DA", "#F1F5F7"
WHITE, OCHRE = "#FFFFFF", "#875000"


def rows(file):
    with file.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def number(value, places=1):
    step = Decimal(1).scaleb(-places)
    return str(Decimal(str(value)).quantize(step, rounding=ROUND_HALF_UP)).replace(".", ",")


def pct(value, places=1):
    return number(100 * float(value), places) + "%"


def projection(s, expanded, metric):
    """Projeção monótona da caixa simultânea hipergeométrica de P1."""
    hit, miss = ("AB", "C") if expanded else ("A", "BC")
    strata = s["strata"]
    n = sum(strata[h]["N_h"] for h in hit)

    def total(group, side):
        return sum(strata[h]["simultaneous_95ci"][side] for h in group)

    def ratio(x, y):
        return x / (n if metric == "precision" else x + y)

    point = ratio(sum(strata[h]["ht"] for h in hit), sum(strata[h]["ht"] for h in miss))
    bounds = [ratio(total(hit, i), total(miss, 1-i)) for i in (0, 1)]
    key = "expanded_" + metric + "_A_plus_B" if expanded else "baseline_" + metric
    recorded = s.get(key + "_95ci", bounds)
    if not all(math.isclose(a, b, abs_tol=1e-12) for a, b in
               zip([point, *bounds], [s[key], *recorded], strict=True)):
        raise ValueError(f"Projeção divergente em {key}")
    return point, *recorded


class Matplotlib:
    def __init__(self, stem):
        import matplotlib as mpl
        mpl.use("Agg")
        mpl.rcParams["pdf.fonttype"] = 42
        mpl.rcParams["ps.fonttype"] = 42
        mpl.rcParams.update({"font.family": "serif", "font.size": 8.5,
                             "savefig.bbox": None, "text.usetex": False,
                             "pdf.use14corefonts": False})
        from matplotlib import pyplot as plt, font_manager, patches
        self.plt, self.patches = plt, patches
        self.stem = stem
        names = {f.name for f in font_manager.fontManager.ttflist}
        self.font = next(f for f in ("Times New Roman", "Liberation Serif", "STIXGeneral")
                         if f in names)
        self.fonts = [self.font, "DejaVu Serif"]
        self.fig = plt.figure(figsize=(W/72, H/72), dpi=300, layout="none")
        self.ax = self.fig.add_axes([0, 0, 1, 1], xlim=(0, W), ylim=(H, 0))
        self.ax.set_axis_off()

    def text(self, x, y, s, size=8.5, color=INK, bold=False, align="left"):
        self.ax.text(x, y, str(s), ha=align, va="center", fontsize=size,
                     color=color, fontfamily=self.fonts, weight="bold" if bold else "normal",
                     parse_math=False, zorder=4)

    def rect(self, x, y, w, h, c):
        self.ax.add_patch(self.patches.Rectangle((x, y), w, h, fc=c, ec="none"))

    def line(self, x1, y1, x2, y2, c=GRID, lw=.55):
        self.ax.plot([x1, x2], [y1, y2], lw=lw, color=c, solid_capstyle="butt", zorder=2)

    def poly(self, pts, c):
        self.ax.add_patch(self.patches.Polygon(pts, fc=c, ec="none", zorder=3))

    def dot(self, x, y, r, c):
        self.ax.add_patch(self.patches.Circle((x, y), r, fc=c, ec="none", zorder=3))

    def save(self):
        self.fig.savefig(self.stem.with_suffix(".pdf"), metadata={"CreationDate": None})
        self.fig.savefig(self.stem.with_suffix(".png"), dpi=300)
        self.plt.close(self.fig)


class ReportLab:
    """Motor alternativo em pontos tipográficos, com fontes TrueType."""
    def __init__(self, stem):
        from reportlab.pdfgen.canvas import Canvas
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFont
        self.stem = stem
        fonts = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
        for name, file in [("T", "times"), ("B", "timesbd"), ("U", "seguisym")]:
            pdfmetrics.registerFont(TTFont(name, str(fonts / (file + ".ttf"))))
        self.cv = Canvas(str(stem.with_suffix(".pdf")), pagesize=(W, H), invariant=1,
                         initialFontName="T", initialFontSize=8.5, pageCompression=1)
        self.cv.setTitle(stem.name)
        self.cv.setAuthor("")

    def text(self, x, y, s, size=8.5, color=INK, bold=False, align="left"):
        cv = self.cv
        font = "B" if bold else "T"
        runs = []
        for i, part in enumerate(str(s).split("∪")):
            if i:
                runs.append(("U", "∪"))
            runs.append((font, part))
        width = sum(cv.stringWidth(t, f, size) for f, t in runs)
        x -= {"left": 0, "center": .5, "right": 1}[align] * width
        if x < -0.1 or x + width > W + .1:
            raise ValueError(f"Texto fora da página: {s}")
        cv.setFillColor(color)
        for f, t in runs:
            cv.setFont(f, size)
            cv.drawString(x, H-y-size*(.32 if f != "U" else .37), t)
            x += cv.stringWidth(t, f, size)

    def rect(self, x, y, w, h, c):
        self.cv.setFillColor(c)
        self.cv.rect(x, H-y-h, w, h, stroke=0, fill=1)

    def line(self, x1, y1, x2, y2, c=GRID, lw=.55):
        self.cv.setStrokeColor(c)
        self.cv.setLineWidth(lw)
        self.cv.line(x1, H-y1, x2, H-y2)

    def poly(self, pts, c):
        p = self.cv.beginPath()
        p.moveTo(pts[0][0], H-pts[0][1])
        for x, y in pts[1:]:
            p.lineTo(x, H-y)
        p.close()
        self.cv.setFillColor(c)
        self.cv.drawPath(p, stroke=0, fill=1)

    def dot(self, x, y, r, c):
        self.cv.setFillColor(c)
        self.cv.circle(x, H-y, r, stroke=0, fill=1)

    def save(self):
        self.cv.showPage()
        self.cv.save()
        subprocess.run(["pdftoppm", "-singlefile", "-png", "-r", "300",
                        str(self.stem.with_suffix(".pdf")), str(self.stem)], check=True)


def panels(g, split, a, b):
    g.line(split, 5, split, H-5)
    for x, label in [(6, "(a)  " + a), (split+11, "(b)  " + b)]:
        g.text(x, 10, label, 9, INK, True)


def mark(g, x, y, typ, c):
    if typ == 0:
        g.dot(x, y, 2.8, c)
    elif typ == 1:
        g.poly([(x-3.4,y), (x,y-3.4), (x+3.4,y), (x,y+3.4)], c)
    else:
        g.poly([(x-2.6,y-2.1), (x+2.6,y-2.1), (x,y+2.2)], c)


def ticks(g, x, end, top, base):
    g.line(x, base, end, base, MUTED)
    for i in range(5):
        xx = x + (end-x)*i/4
        if top is not None:
            g.line(xx, top, xx, base, GRID, .4)
        g.line(xx, base, xx, base+2.4, MUTED)
        align = ("left" if i == 0 else "right") if i in (0, 4) and top is None else "center"
        g.text(xx, base+10, f"{25*i}%", 8, MUTED, align=align)


def performance(g, p):
    panels(g, 271, "Desempenho dos filtros", "Composição observada por estrato")
    for j, (x, label, c) in enumerate([(10, "refactor* (A)", NAVY),
                                       (81, "Expandido (A ∪ B)", TEAL),
                                       (181, "Somente Humano A", MUTED)]):
        mark(g, x, 28, j, c)
        g.text(x+6, 28, label, 8.3, c)
    estimates = p["exact_projected_estimates"]
    ticks(g, 68, 218, 41, 187)
    for i, (metric, scope) in enumerate([("precision","ampla"), ("precision","estrita"),
                                          ("recall","ampla"), ("recall","estrita")]):
        y = 59 + i*36
        g.text(6, y-5, "Precisão" if i < 2 else "Revocação", 8.5, INK, True)
        g.text(6, y+5, scope, 8.5, MUTED)
        for j, c in enumerate((NAVY, TEAL)):
            yy = y + 7*j*2 - 6
            point, lo, hi = projection(estimates["consenso"][scope]["primary"], j, metric)
            human = projection(estimates["humano A"][scope]["primary"], j, metric)[0]
            xl, xh = 68+150*lo, 68+150*hi
            g.line(xl, yy, xh, yy, c, 1.0)
            for xx in (xl, xh):
                g.line(xx, yy-2.6, xx, yy+2.6, c, .95)
            mark(g, 68+150*point, yy, j, c)
            mark(g, 68+150*human, yy-5.3, 2, MUTED)
            g.text(261, yy, pct(point), 8.5, c, True, "right")
        if i < 3:
            g.line(6, y+17, 262, y+17, GRAY, .4)
    g.text(6, 214, "Barras de erro indicam ICs simultâneos de 95% (Bonferroni).", 8, MUTED)

    categories = [("explicit", NAVY), ("mixed", TEAL), ("implicit", GOLD), ("no", GRAY)]
    for x, (label, c) in zip([283, 346, 402, 469], categories):
        g.rect(x, 25, 8, 7, c)
        g.text(x+12, 28, label)
    dist = [r for r in p["tables"]["distribuicao"] if r["source"] == "consenso"]
    for i, r in enumerate(dist):
        y = 52 + i*49
        g.text(283, y, f"Estrato {r['stratum']}  (n={r['n']})", 8.5, INK, True)
        g.text(508, y, pct(1-r["no"]/r["n"]) + " positivos amplos", 8.5, MUTED, align="right")
        x = 283
        for label, c in categories:
            n = r[label]
            if not n:
                continue
            dx = 225*n/r["n"]
            g.rect(x, y+8, dx, 22, c)
            g.text(x+dx/2, y+19, n, 8 if n == 1 else 9,
                   WHITE if c in (NAVY, TEAL) else INK, True, "center")
            x += dx
        assert math.isclose(x, 508) and r["unclear"] == 0
    ticks(g, 283, 508, None, 187)
    g.text(283, 214, "Os números nos segmentos são contagens de conversas.", 8, MUTED)
    g.save()


def noise(g, p):
    tables = p["tables"]
    contexts = tables["rq2_ruido"]
    count = sum(c["fp_n"] for c in contexts)
    panels(g, 248, f"Contextos dos {count} falsos positivos amplos de B",
           "Composição ponderada dos positivos")
    g.text(6, 29, "Contexto principal", 8.3, MUTED)
    g.text(189, 29, "Obs.", 8.3, MUTED, align="right")
    g.text(239, 29, "Total HT", 8.3, MUTED, align="right")
    g.line(6, 37, 239, 37)
    maximum = max(c["fp_ht"] for c in contexts)
    for i, row in enumerate(contexts):
        y = 48+i*24
        g.text(6, y, row["context"], 8.2)
        g.rect(6, y+6, 155, 4.4, LIGHT)
        g.rect(6, y+6, 155*row["fp_ht"]/maximum, 4.4, NAVY)
        g.text(189, y+2, row["fp_n"], 8.5, NAVY, True, "right")
        g.text(239, y+2, number(row["fp_ht"], 2), 8.5, INK, True, "right")
    g.line(6, 163, 239, 163)
    g.text(6, 174, "Total", 8.5, INK, True)
    g.text(189, 174, count, 8.5, NAVY, True, "right")
    g.text(239, 174, number(sum(c["fp_ht"] for c in contexts), 2), 8.5, INK, True, "right")
    top = [f"{r['domain']}={r['fp_n']}" for r in tables["rq2_termos_top3"]]
    g.text(6, 195, "Termos mais frequentes entre os FP (com sobreposição)", 8, MUTED)
    g.text(6, 209, "   ".join(top), 8.2, NAVY, True)

    comp = {(r["scope"], r["group"], r["category"]):r for r in tables["rq3_composicao"]}
    for i, scope in enumerate(("ampla", "estrita")):
        y = 31 + i*81
        g.text(259, y, scope.capitalize(), 9, INK, True)
        for j, (group, label, x, c) in enumerate([("A", "A", 411, NAVY), ("BC", "B ∪ C", 462, TEAL)]):
            n = comp[scope, group, "explicit"]["n_positive"]
            mark(g, x-3, y, j, c)
            g.text(x+3, y, f"{label} (n={n})", 8, c, True)
        g.line(259, y+8, 509, y+8)
        for j, (cat, label) in enumerate([("explicit","explicit"), ("implicit","implicit"),
                                          ("presente","quality_goal")]):
            yy = y+20+18*j
            g.text(259, yy, label, 8.5)
            a, b = [comp[scope, gr, cat]["fraction"] for gr in ("A", "BC")]
            xa, xb = 323+75*a, 323+75*b
            g.line(323, yy, 398, yy, GRAY, .8)
            g.line(xa, yy, xb, yy, "#8DA3AE", 1.3)
            mark(g, xa, yy, 0, NAVY)
            mark(g, xb, yy, 1, TEAL)
            g.text(449, yy, pct(a), 8.5, NAVY, True, "right")
            g.text(506, yy, pct(b), 8.5, TEAL, True, "right")
    g.text(323, 181, "0%", 8, MUTED, align="center")
    g.text(398, 181, "100%", 8, MUTED, align="center")
    c = comp["estrita", "C", "implicit"]
    bc = comp["estrita", "BC", "implicit"]
    share = c["weighted_positive"]/bc["weighted_positive"]
    assert c["n_positive"] == 1
    g.text(259, 196, "quality_goal indica a presença de um objetivo de qualidade.", 8, MUTED)
    g.text(259, 209, f"Na definição estrita, 1 caso de C reúne {pct(share, 2)} do peso de B ∪ C.", 8, MUTED)
    g.save()


def arrow(g, x1, y1, x2, y2, color):
    g.line(x1, y1, x2, y2, color, 1)
    g.poly([(x2-2.7,y2-4), (x2+2.7,y2-4), (x2,y2+1)], color)


def alignment(g, p2=P2):
    data = {(r["stratum"],r["repository_group"]):r for r in rows(p2/"p2_table1_population.csv")}
    cases = rows(p2/"p2_table2_cases.csv")
    total = int(data["Total","Total"]["pairs"])
    panels(g, 244, f"Distribuição dos {total} pares conversa–commit",
           f"Piloto em {len(cases)} commits (1 por repositório)")
    groups = ["tisztamo/Junior", "Demais Repositórios"]
    for j, (group, c) in enumerate(zip(groups, [NAVY, GOLD])):
        rec = data["Total",group]
        n = int(rec["pairs"])
        y = 29+j*15
        g.rect(6, y-3.5, 9, 7, c)
        g.text(21, y, group if not j else f"Demais {rec['distinct_repositories']} projetos", 8.5)
        g.text(235, y, f"{n}  ({pct(n/total)})", 8.5, INK, True, "right")
    g.line(6, 55, 235, 55)
    g.text(6, 66, "Estrato", 8, MUTED)
    for x, lab, c in [(168, "Junior", NAVY), (205, "Demais", OCHRE), (235, "Total", INK)]:
        g.text(x, 66, lab, 8, c, True, "right")
    strata = ["A","B","C","Sem estrato P1"]
    scale = 94 / max(int(data[h,"Total"]["pairs"]) for h in strata)
    for i, h in enumerate(strata):
        y = 86 + i*28
        one, two = [int(data[h,k]["pairs"]) for k in groups]
        assert one + two == int(data[h,"Total"]["pairs"])
        g.text(6, y, h if i != 3 else "Sem estrato", 8 if i == 3 else 9, INK, i != 3)
        g.rect(49, y-7, one*scale, 14, NAVY)
        g.rect(49+one*scale, y-7, two*scale, 14, GOLD)
        for x, value, c in [(168,one,NAVY), (205,two,OCHRE), (235,one+two,INK)]:
            g.text(x, y, value, 8.5, c, True, "right")
    g.line(49, 185, 49+94, 185, MUTED)
    for n in range(0, 401, 100):
        x = 49+n*scale
        g.line(x, 185, x, 188, MUTED)
        g.text(x, 195, n, 8, MUTED, align="center")
    g.text(6, 212, "Cada par vincula uma conversa a um commit.", 8, MUTED)

    a = Counter(r["class_A"] for r in cases)
    b = Counter(r["L1"] for r in cases)
    extra = [r["case_id"] for r in cases if r["L2_group"] == "oportunista_extra_chat"]
    model = [r["case_id"] for r in cases if r["L2_group"] == "somente_S_llm"]
    revised = [r["case_id"] for r in cases if r["L1"] != r["L1_from_A"]]
    assert len({r["repo"] for r in cases}) == len(cases) == 18
    assert revised == ["C015"] and model == ["C008"] and len(extra) == 3
    assert a["mixed"] == b["yes"]+1 and b["no"] == a["behavioral"]+1 and not a["pure"]
    g.text(255, 30, "Passagem A cega", 8.5, MUTED, True)
    for x, w, k, lab in [(255,54,"pure","puros"), (314,70,"mixed","mistos"),
                          (389,120,"behavioral","comportamentais")]:
        g.rect(x, 41, w, 23, LIGHT)
        g.text(x+w/2, 52, f"{a[k]} {lab}", 8.5, INK, True, "center")
    arrow(g, 333, 64, 333, 99, TEAL)
    arrow(g, 457, 64, 457, 99, MUTED)
    g.line(366, 64, 366, 82, OCHRE, 1)
    g.line(366, 82, 411, 82, OCHRE, 1)
    arrow(g, 411, 82, 411, 99, OCHRE)
    g.text(388, 74, revised[0], 8, OCHRE, True, "center")
    g.text(255, 77, "Passagem B", 8.5, MUTED, True)
    g.text(255, 89, "confirmada", 8.5, MUTED, True)
    for x, k, c, lab in [(255,"yes",TEAL,"Sim"), (385,"no",NAVY,"Não")]:
        g.rect(x, 101, 124, 20, c)
        g.text(x+62, 111, f"{b[k]}  L1 = {lab}", 9, WHITE, True, "center")
    for x, lines in [
        (317, [f"{len(extra)} oportunistas extra-chat", " · ".join(extra),
               "1 sugestão do modelo", model[0] + "  (L2 incerto, L3 sim)"]),
        (447, [f"{a['behavioral']} comportamentais", "mantidos na revisão",
               "1 retificação de misto", revised[0] + "  (L1, L2 e L3 não)"])]:
        for j, label in enumerate(lines):
            if j == 2:
                g.line(x-60, 155, x+60, 155)
            g.text(x, [132,144,167,179][j], label, 8.3,
                   OCHRE if x == 447 and j >= 2 else INK, j in (0,2), "center")
    g.line(255, 192, 509, 192)
    g.text(255, 206, "C015 acrescenta arquivos e altera documentação e índices.", 8, MUTED)
    g.save()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--motor", choices=["matplotlib", "reportlab"],
                        default="matplotlib" if importlib.util.find_spec("matplotlib") else "reportlab")
    parser.add_argument("--tables-dir", type=Path, default=TABLES)
    parser.add_argument("--out-dir", type=Path, default=OUT)
    args = parser.parse_args()
    args.out_dir.mkdir(parents=True, exist_ok=True)
    engine = Matplotlib if args.motor == "matplotlib" else ReportLab
    print(f"Motor vetorial: {args.motor}")
    p = json.loads((args.tables_dir / "p1_pilot_results/p1_results.json").read_text(encoding="utf-8-sig"))
    performance(engine(args.out_dir / "fig1_p1_desempenho"), p)
    noise(engine(args.out_dir / "fig2_p1_ruido_rq3"), p)
    alignment(engine(args.out_dir / "fig3_p2_concentracao_alinhamento"), args.tables_dir / "p2_pilot_results")


if __name__ == "__main__":
    main()
