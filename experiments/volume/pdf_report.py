"""Builds the PDF report of the volume test from results.json and the run after the fixes.

Usage, from the project root (reportlab and matplotlib are not project dependencies):
  uv run --no-project --with reportlab --with matplotlib python experiments/volume/pdf_report.py \
      --out experiments/volume/relatorio-volume.pdf
"""
import argparse
import io
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from reportlab.lib import colors  # noqa: E402
from reportlab.lib.enums import TA_LEFT  # noqa: E402
from reportlab.lib.pagesizes import A4  # noqa: E402
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet  # noqa: E402
from reportlab.lib.units import cm  # noqa: E402
from reportlab.pdfbase import pdfmetrics  # noqa: E402
from reportlab.pdfbase.ttfonts import TTFont  # noqa: E402
from reportlab.platypus import (Image, KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table,  # noqa: E402
                                TableStyle)

HERE = Path(__file__).resolve().parent
FONTS = Path("/usr/share/fonts/truetype/dejavu")
INK, MUTED, ACCENT, LINE, SOFT = (colors.HexColor(c) for c in ("#1f2328", "#57606a", "#0b5cad", "#d0d7de", "#f3f6f9"))


def fonts():
    pdfmetrics.registerFont(TTFont("Sans", str(FONTS / "DejaVuSans.ttf")))
    pdfmetrics.registerFont(TTFont("Sans-Bold", str(FONTS / "DejaVuSans-Bold.ttf")))
    pdfmetrics.registerFont(TTFont("Mono", str(FONTS / "DejaVuSansMono.ttf")))
    pdfmetrics.registerFontFamily("Sans", normal="Sans", bold="Sans-Bold", italic="Sans", boldItalic="Sans-Bold")


def styles():
    base = getSampleStyleSheet()
    s = {
        "title": ParagraphStyle("t", parent=base["Title"], fontName="Sans-Bold", fontSize=20, leading=24,
                                textColor=INK, alignment=TA_LEFT, spaceAfter=4),
        "sub": ParagraphStyle("s", fontName="Sans", fontSize=10, leading=14, textColor=MUTED, spaceAfter=14),
        "h1": ParagraphStyle("h1", fontName="Sans-Bold", fontSize=13.5, leading=17, textColor=INK,
                             spaceBefore=14, spaceAfter=6),
        "h2": ParagraphStyle("h2", fontName="Sans-Bold", fontSize=11, leading=14, textColor=INK,
                             spaceBefore=10, spaceAfter=4, keepWithNext=1),
        "body": ParagraphStyle("b", fontName="Sans", fontSize=9.5, leading=13.5, textColor=INK, spaceAfter=6),
        "bullet": ParagraphStyle("bl", fontName="Sans", fontSize=9.5, leading=13.5, textColor=INK,
                                 leftIndent=12, bulletIndent=2, spaceAfter=3),
        "cell": ParagraphStyle("c", fontName="Sans", fontSize=8.5, leading=11, textColor=INK),
        "cellb": ParagraphStyle("cb", fontName="Sans-Bold", fontSize=8.5, leading=11, textColor=INK),
        "caption": ParagraphStyle("cap", fontName="Sans", fontSize=8.5, leading=11.5, textColor=MUTED,
                                  spaceAfter=10),
    }
    return s


def n(x, d=0):
    """Brazilian number format."""
    text = f"{x:,.{d}f}"
    return text.replace(",", "X").replace(".", ",").replace("X", ".")


def sec(x):
    return f"{n(x, 2 if x < 1 else 1)} s"


def table(rows, widths, s, highlight_rows=()):
    data = [[Paragraph(str(c), s["cellb"] if i == 0 or j == 0 else s["cell"]) for j, c in enumerate(r)]
            for i, r in enumerate(rows)]
    t = Table(data, colWidths=widths, repeatRows=1)
    style = [
        ("LINEBELOW", (0, 0), (-1, 0), 0.8, INK),
        ("LINEBELOW", (0, 1), (-1, -1), 0.3, LINE),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 3.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
    ]
    for r in highlight_rows:
        style.append(("BACKGROUND", (0, r), (-1, r), SOFT))
    t.setStyle(TableStyle(style))
    return t


def chart(base):
    """Seconds by scale (log-log): what starts from an entity stays flat, what reads everything grows."""
    xs = [r["copies"] for r in base]
    series = [
        ("Carga completa", [r["load"]["seconds"] for r in base], "#0b5cad", "-"),
        ("Descoberta", [r["discovery"]["seconds"] for r in base], "#8250df", "-"),
        ("Defeitos do grafo (portal)", [r["portal"]["defects"]["seconds"] for r in base], "#cf222e", "-"),
        ("Investigação do IP", [r["investigation"]["copy_0"]["seconds"] for r in base], "#1a7f37", "--"),
        ("MCP search_facts", [r["mcp_tools"]["search_facts"] for r in base], "#9a6700", "--"),
    ]
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 8.5})
    fig, ax = plt.subplots(figsize=(6.6, 3.3), dpi=200)
    for label, ys, color, style in series:
        ax.plot(xs, ys, style, marker="o", markersize=3.5, color=color, linewidth=1.6)
        ax.annotate(label, (xs[-1], ys[-1]), xytext=(6, 0), textcoords="offset points", va="center",
                    color=color, fontsize=8)
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xticks(xs)
    ax.set_xticklabels([f"x{x}" for x in xs])
    ax.set_xlim(0.7, 1000 * 9)
    ax.set_ylabel("segundos (escala log)")
    ax.set_xlabel("cópias do cenário (escala log)")
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.grid(True, which="major", axis="y", color="#e5e7eb", linewidth=0.6)
    fig.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format="png")
    plt.close(fig)
    buf.seek(0)
    return Image(buf, width=16.5 * cm, height=8.25 * cm)


def footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("Sans", 7.5)
    canvas.setFillColor(MUTED)
    canvas.drawString(2 * cm, 1.2 * cm, "Teste de volume e de correlação dos fatos")
    canvas.drawRightString(A4[0] - 2 * cm, 1.2 * cm, f"página {doc.page}")
    canvas.restoreState()


def build(results, after, out):
    fonts()
    s = styles()
    base = sorted((r for r in results if r["findings_factor"] == 1), key=lambda r: r["copies"])
    dense_before = next(r for r in results if r["findings_factor"] > 1)
    dense_after = next(r for r in after if r["copies"] == dense_before["copies"]
                       and r["findings_factor"] == dense_before["findings_factor"])
    x1_dense = next((r for r in after if r["copies"] == 1 and r["findings_factor"] > 1), None)
    biggest = base[-1]
    story = []
    P = lambda text, style="body": story.append(Paragraph(text, s[style]))  # noqa: E731

    def bullets(items):
        for item in items:
            story.append(Paragraph(item, s["bullet"], bulletText="•"))

    P("Teste de volume e de correlação dos fatos", "title")
    P("Neo4j e Elasticsearch locais (28 núcleos, 46 GB de RAM; heap de 2 GB e 1 GB). "
      "Medições de 29/11/2026; correções de <b>search_facts</b> e da descoberta medidas de novo em 30/11/2026.",
      "sub")

    P("Resumo", "h1")
    bullets([
        f"O conjunto sintético foi replicado até <b>{n(biggest['copies'])} empresas</b>: "
        f"{n(biggest['load']['neo4j']['nodes'])} nós, {n(biggest['load']['neo4j']['edges'])} arestas e "
        f"{n(sum(biggest['load']['elasticsearch'].values()))} documentos. A carga ficou consistente e sem defeitos "
        f"em todas as escalas.",
        "O que parte de uma entidade não cresce com o grafo: a investigação do IP fica em torno de "
        "0,1 a 0,2 s, e as ferramentas do MCP abaixo de 0,1 s, de x1 a x1000.",
        "O que lê o grafo inteiro cresce com ele: a carga (84 s), a descoberta (38 s) e os defeitos do "
        "grafo no portal (12 s) na escala de 1.000.",
        f"Correlação dos fatos: <b>nenhum achado com alvo errado</b> em até "
        f"{n(dense_after['facts']['findings_in_index'])} achados. Os 7,1% sem alvo são VMs do GCP com o mesmo "
        f"nome em projetos diferentes.",
        "Três problemas foram corrigidos e commitados: a carga em lotes, a ordem e o total de "
        "<b>search_facts</b> e o limite da descoberta que dependia do volume.",
    ])

    P("Como foi feito", "h1")
    P("O <b>scale.py</b> replica o cenário sintético N vezes. Cada cópia é como outra empresa do mesmo grupo, com "
      "contas AWS, organização, IDs de instância EC2, nomes de bucket S3, projetos GCP, redes, escopos, digests de "
      "imagem e IDs de fatos próprios. As unidades de negócio e os donos são compartilhados, e os nomes de VM do GCP "
      "se repetem entre projetos, como na vida real. A cópia 0 é idêntica ao original, então o cenário do IP e o "
      "gabarito continuam valendo. A opção <b>--findings-factor</b> multiplica os achados de cada recurso, para "
      "testar muitos fatos por entidade.")
    P("O <b>measure.py</b> carrega cada escala e mede a investigação, as ferramentas do MCP, os endpoints do portal, "
      "a descoberta e a correlação de cada achado contra o gabarito. Ao fim, restaura a carga normal.")

    heading = Paragraph("Volume", s["h1"])
    head = ["", *[f"x{n(r['copies'])}" for r in base]]
    rows = [
        head,
        ["Nós / arestas", *[f"{n(r['load']['neo4j']['nodes'])} / {n(r['load']['neo4j']['edges'])}" for r in base]],
        ["Documentos no Elasticsearch", *[n(sum(r["load"]["elasticsearch"].values())) for r in base]],
        ["Carga completa", *[sec(r["load"]["seconds"]) for r in base]],
        ["Investigação do IP (12 consultas ao grafo, 6 ao ES)",
         *[sec(r["investigation"]["copy_0"]["seconds"]) for r in base]],
        ["Identidade e alcance certos", *["sim" if all(v.get("identity_ok", True) and v.get("reach_ok", True)
                                                     for v in r["investigation"].values()) else "não" for r in base]],
        ["IP sem rede: candidatos", *[n(r["investigation"]["ambiguous_ip"]["candidates"]) for r in base]],
        ["MCP: resolve + traverse + search_facts",
         *[sec(r["mcp_tools"]["resolve_observable"] + r["mcp_tools"]["traverse"] + r["mcp_tools"]["search_facts"])
           for r in base]],
        ["Portal: busca de entidade", *[sec(r["portal"]["search"]["seconds"]) for r in base]],
        ["Portal: vizinhança e travessia",
         *[f"{sec(r['portal']['neighbors']['seconds'])} e {sec(r['portal']['traversal']['seconds'])}" for r in base]],
        ["Portal: defeitos do grafo", *[sec(r["portal"]["defects"]["seconds"]) for r in base]],
        ["Descoberta", *[sec(r["discovery"]["seconds"]) for r in base]],
        ["Propostas da descoberta", *[str(r["discovery"]["proposals"]) for r in base]],
        ["Memória do processo (pico)", *[f"{n(r['peak_mb'])} MB" for r in base]],
    ]
    story.append(KeepTogether([heading, table(rows, [5.4 * cm] + [2.9 * cm] * len(base), s, highlight_rows=(10, 11))]))
    story.append(Spacer(1, 8))
    story.append(KeepTogether([
        chart(base),
        Paragraph("Tempo por escala. As linhas tracejadas (investigação e MCP) partem de uma entidade e ficam "
                  "planas; as contínuas leem o grafo inteiro e crescem com ele.", s["caption"]),
    ]))

    heading = Paragraph("Fatos: correlação no Elasticsearch", s["h1"])
    cols = base + [dense_after]
    head = ["", *[f"x{n(r['copies'])}" for r in base],
                f"x{dense_after['copies']}, {dense_after['findings_factor']} achados por original"]
    f = lambda r, k: n(r["facts"][k])  # noqa: E731
    rows = [
        head,
        ["Achados no índice", *[f(r, "findings_in_index") for r in cols]],
        ["Com o alvo certo", *[f(r, "target_right") for r in cols]],
        ["Com o alvo errado", *[f(r, "target_wrong") for r in cols]],
        ["Sem alvo", *[f(r, "without_target") for r in cols]],
        ["Com BU", *[f(r, "with_business_unit") for r in cols]],
        ["Agregação dos abertos por BU", *[f"{n(r['facts']['aggregation_seconds'] * 1000)} ms" for r in cols]],
        ["Ler o índice inteiro", *[sec(r["facts"]["read_all_seconds"]) for r in cols]],
    ]
    story.append(KeepTogether([heading, table(rows, [4.4 * cm] + [2.3 * cm] * len(base) + [3.2 * cm], s, highlight_rows=(3,))]))
    story.append(Spacer(1, 6))
    bu = dense_after["facts"]["open_by_bu"]
    P("Nenhum achado ganhou alvo errado. Os achados sem alvo são todos de VM do GCP. Abertos por BU no teste "
      "denso: " + ", ".join(f"{k} {n(v)}" for k, v in sorted(bu.items(), key=lambda kv: -kv[1])) + ".")

    heading = Paragraph("Correções e o efeito medido", s["h1"])
    rb, ra = dense_before["mcp_tools"]["truncated"], dense_after["mcp_tools"]["truncated"]
    rows = [
        ["Teste denso (x10, 100 achados por original)", "Antes", "Depois"],
        ["Total informado pelo MCP, achados do repositório",
         n(rb["repository_findings"]["total"]), n(ra["repository_findings"]["total"])],
        ["Total informado, achados da imagem", n(rb["image_findings"]["total"]), n(ra["image_findings"]["total"])],
        ["Ordem por gravidade", "depois do limite, em Python", "no Elasticsearch, antes do limite"],
        ["Propostas da descoberta", str(dense_before["discovery"]["proposals"]),
         str(dense_after["discovery"]["proposals"])],
        ["Tempo da descoberta", sec(dense_before["discovery"]["seconds"]), sec(dense_after["discovery"]["seconds"])],
        ["Carga (168.000 achados)", sec(dense_before["load"]["seconds"]), sec(dense_after["load"]["seconds"])],
        ["search_facts no MCP", sec(dense_before["mcp_tools"]["search_facts"]),
         sec(dense_after["mcp_tools"]["search_facts"])],
    ]
    story.append(KeepTogether([heading, table(rows, [7.6 * cm, 4.6 * cm, 4.6 * cm], s, highlight_rows=(1, 4))]))
    story.append(Spacer(1, 6))
    P("1. search_facts podia deixar de fora os achados mais graves", "h2")
    P("A busca pedia os 200 achados mais recentes de cada grupo e só depois ordenava por gravidade; um crítico mais "
      "antigo podia nem entrar. O total informado era esse teto de 200. Agora o Elasticsearch ordena por gravidade "
      "e depois pela data, antes do limite, com um script sobre <b>vulnerability.severity</b> (a carga não mudou), e "
      "a busca pede <b>track_total_hits</b>. Um teste novo confere que, com limite 1, fica o mais grave e o total "
      "conta todos.")
    P("2. A descoberta descartava os mapeamentos de conta com muitos achados", "h2")
    P("O limite <b>min_distinct_ratio</b> (distintos sobre documentos) caía abaixo de 5% quando cada conta tinha "
      "muitos achados, e o campo de conta passava a ser tratado como de baixa cardinalidade: as propostas caíam de 7 "
      "para 3. Ficou só o mínimo absoluto de 3 valores distintos. Enumerações como gravidade e estado continuam de "
      "fora pela taxa de casamento, e as armadilhas do gabarito continuam classificadas como antes.")
    if x1_dense:
        P(f"Também em x1 com 100 achados por original a descoberta deu {x1_dense['discovery']['proposals']} "
          f"propostas, em {sec(x1_dense['discovery']['seconds'])}.")
    P("3. A carga mandava cada índice numa requisição só", "h2")
    P("Com 1.000 cópias, os 168.000 achados numa única requisição <b>_bulk</b> derrubavam a conexão. A carga agora "
      "envia em lotes de até 10 MB, pedindo refresh só no último.")

    P("Problemas que continuam abertos", "h1")
    bullets([
        "<b>Correlação por nome de VM do GCP.</b> O nome só é único dentro do projeto, e o adaptador do Tenable não "
        "tem como desambiguar pela conta: 7,1% dos achados ficam sem alvo. Proposta: um <b>scope_field</b> no "
        "adaptador da COGL, numa change própria.",
        "<b>Defeitos do grafo e descoberta lentos com o grafo grande</b> (12 s e 38 s na escala de 1.000). Para o "
        "portal, calcular os defeitos em segundo plano depois de cada carga e guardar o resultado.",
        "<b>Listas sem limite.</b> O IP sem rede devolve 2.000 candidatos na escala de 1.000, e o endpoint de "
        "travessia do portal devolve todos.",
        "<b>Memória da carga.</b> 1,7 GB de pico na escala de 1.000; para dez vezes mais, a carga precisa ler e "
        "gravar por fonte, em fluxo.",
    ])

    P("O que não foi medido", "h1")
    bullets([
        "Consultas em paralelo: todas as medidas são de uma chamada por vez.",
        "Disco e tamanho dos índices.",
        "A distribuição real dos dados: as cópias repetem a forma do cenário sintético.",
    ])

    doc = SimpleDocTemplate(str(out), pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm, topMargin=1.8 * cm,
                            bottomMargin=2 * cm, title="Teste de volume e de correlação dos fatos",
                            author="elastic_data_correlation")
    doc.build(story, onFirstPage=footer, onLaterPages=footer)


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--results", default=str(HERE / "results.json"))
    p.add_argument("--after", default=str(HERE / "results-after-fix.json"), help="results of the run after the fixes")
    p.add_argument("--out", default=str(HERE / "relatorio-volume.pdf"))
    args = p.parse_args()
    build(json.loads(Path(args.results).read_text()), json.loads(Path(args.after).read_text()), args.out)
    print(args.out)


if __name__ == "__main__":
    main()
