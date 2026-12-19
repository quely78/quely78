"""Gera um SVG animado: um gatinho que caça bugs nos dias com commits.

Uso:
  python gerar_gatinho.py            # busca as contribuições (precisa de GITHUB_TOKEN)
  python gerar_gatinho.py --exemplo  # usa dados de exemplo, para testar localmente
"""
import json
import os
import random
import sys
import urllib.request
from pathlib import Path

USUARIO = os.environ.get("GITHUB_USER", "quely78")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
SAIDA = Path(os.environ.get("SAIDA", "dist")) / "gatinho.svg"

PASSO = 15          # distância entre quadradinhos
LADO = 11           # tamanho do quadradinho
BORDA = 26          # espaço entre a moldura e a grade
TOPO = 58           # altura da faixa do placar
MAX_BUGS = 90
SEG_POR_PASSO = 0.12
PAUSA_FINAL = 2.5

FUNDO = "#140b17"
MOLDURA = "#b0389f"
MOLDURA_CLARA = "#ff13f0"
TEXTO = "#ff9bf4"
CORES = ["#24152a", "#4a1f47", "#7a2a6f", "#b0389f", "#ff13f0"]

# Gatinho de perfil olhando para a direita, 2 quadros de corrida.
GATO = [
    [
        "..............K...K.",
        ".............KPK.KPK",
        "K............KCCKCCK",
        "KC...........KCECCEC",
        ".KC..KKKKKKKKKCCCNCC",
        "..KKKCCCCCCCCCKCCCCK",
        "....KCCBCCCBCCCKKKK.",
        "....KCCCCCCCCCCK....",
        "....KCKKCKKKKCKK....",
        "...KCK..KCK.KCK.....",
        "...KK....KK..KK.....",
    ],
    [
        "..............K...K.",
        "K............KPK.KPK",
        "KC...........KCCKCCK",
        ".KC..........KCECCEC",
        "..KC.KKKKKKKKKCCCNCC",
        "...KKCCCCCCCCCKCCCCK",
        "....KCCBCCCBCCCKKKK.",
        "....KCCCCCCCCCCK....",
        ".....KCKKKKCKKK.....",
        ".....KCK..KCK.......",
        "......KK...KK.......",
    ],
]
GATO_CORES = {"K": "#2a1430", "C": "#f4e6f2", "B": "#d9b8d4", "P": "#ff8ad8", "E": "#2a1430", "N": "#ff13f0"}

# Bug: um besourinho de 7x7.
BUG = [
    "K.....K",
    ".K.K.K.",
    "..GGG..",
    "KGLGLGK",
    ".GGGGG.",
    "KGLGLGK",
    "..GGG..",
]
BUG_CORES = {"K": "#9bffb0", "G": "#2fd36b", "L": "#c9ffd6"}

CORACAO = [".X.X.", "XXXXX", "XXXXX", ".XXX.", "..X.."]


def buscar_contribuicoes():
    consulta = """query($login:String!){user(login:$login){contributionsCollection{
      contributionCalendar{weeks{contributionDays{contributionCount weekday}}}}}}"""
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": consulta, "variables": {"login": USUARIO}}).encode(),
        headers={"Authorization": f"bearer {TOKEN}", "Content-Type": "application/json",
                 "User-Agent": "gerar-gatinho"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        dados = json.load(r)
    semanas = dados["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    grade = []
    for semana in semanas:
        coluna = [None] * 7
        for dia in semana["contributionDays"]:
            coluna[dia["weekday"]] = dia["contributionCount"]
        grade.append(coluna)
    return grade


def dados_exemplo():
    rnd = random.Random(3)
    return [[rnd.choice([0, 0, 0, 0, 1, 2, 3, 6]) for _ in range(7)] for _ in range(53)]


def nivel(qtd, maximo):
    if not qtd:
        return 0
    return min(4, 1 + int(3 * qtd / max(maximo, 1)))


def pixels(mapa, cores, escala, cor_fixa=None):
    out = []
    for y, linha in enumerate(mapa):
        for x, ch in enumerate(linha):
            if ch != ".":
                out.append(f'<rect x="{x * escala:g}" y="{y * escala:g}" width="{escala:g}" '
                           f'height="{escala:g}" fill="{cor_fixa or cores[ch]}"/>')
    return "".join(out)


def visivel(ini, fim, total):
    """Keyframes de opacidade: visível entre ini e fim (em segundos)."""
    a, b = 100 * ini / total, 100 * fim / total
    partes = []
    if a > 0:
        partes.append(f"0%,{a:.3f}%{{opacity:0}}{a + .001:.3f}%{{opacity:1}}")
    else:
        partes.append("0%{opacity:1}")
    partes.append(f"{b:.3f}%{{opacity:1}}")
    if b < 100:
        partes.append(f"{b + .001:.3f}%,100%{{opacity:0}}")
    return "".join(partes)


def gerar(grade):
    colunas = len(grade)
    maximo = max((q or 0) for col in grade for q in col)

    # Os bugs ficam nos dias com commits; o gatinho percorre semana a semana, subindo e descendo.
    alvos = []
    for c, col in enumerate(grade):
        linhas = [r for r in range(7) if col[r]]
        alvos.extend((c, r) for r in (linhas if c % 2 == 0 else reversed(linhas)))
    if len(alvos) > MAX_BUGS:
        alvos = [alvos[int(i * len(alvos) / MAX_BUGS)] for i in range(MAX_BUGS)]

    caminho = [(0, 3)]
    captura = {}
    for alvo in alvos:
        c, r = caminho[-1]
        while c != alvo[0]:
            c += 1 if alvo[0] > c else -1
            caminho.append((c, r))
        while r != alvo[1]:
            r += 1 if alvo[1] > r else -1
            caminho.append((c, r))
        captura[alvo] = (len(caminho) - 1) * SEG_POR_PASSO
    fim = (len(caminho) - 1) * SEG_POR_PASSO
    total = fim + PAUSA_FINAL

    gx, gy = BORDA, TOPO
    largura = gx * 2 + colunas * PASSO - (PASSO - LADO)
    altura = gy + 7 * PASSO + BORDA - 4

    def centro(c, r):
        return gx + c * PASSO + LADO / 2, gy + r * PASSO + LADO / 2

    css = ["text{font-family:'Courier New',monospace;font-size:13px;font-weight:700;fill:%s;letter-spacing:1px}" % TEXTO]
    defs = [
        f'<g id="g0">{pixels(GATO[0], GATO_CORES, 2.2)}</g>',
        f'<g id="g1">{pixels(GATO[1], GATO_CORES, 2.2)}</g>',
        f'<g id="bug">{pixels(BUG, BUG_CORES, 1.3)}</g>',
        f'<g id="cor">{pixels(CORACAO, None, 1.4, MOLDURA_CLARA)}</g>',
    ]
    corpo = [f'<rect width="{largura}" height="{altura}" rx="10" fill="{FUNDO}"/>']

    # Moldura em pixel: borda dupla e cantos com corações.
    corpo.append(f'<rect x="5" y="5" width="{largura - 10}" height="{altura - 10}" rx="6" '
                 f'fill="none" stroke="{MOLDURA}" stroke-width="4"/>')
    corpo.append(f'<rect x="11" y="11" width="{largura - 22}" height="{altura - 22}" rx="3" '
                 f'fill="none" stroke="{CORES[2]}" stroke-width="1.5" stroke-dasharray="3 3"/>')
    for x, y in ((3, 3), (largura - 10, 3), (3, altura - 10), (largura - 10, altura - 10)):
        corpo.append(f'<use href="#cor" x="{x}" y="{y}"/>')
    corpo.append(f'<rect x="{largura / 2 - 22}" y="0" width="44" height="14" rx="4" fill="{FUNDO}" '
                 f'stroke="{MOLDURA}" stroke-width="2"/><use href="#cor" x="{largura / 2 - 3.5}" y="3.5"/>')

    for c, col in enumerate(grade):
        for r, q in enumerate(col):
            if q is None:
                continue
            corpo.append(f'<rect x="{gx + c * PASSO}" y="{gy + r * PASSO}" width="{LADO}" height="{LADO}" '
                         f'rx="2" fill="{CORES[nivel(q, maximo)]}"/>')

    # Bugs somem quando o gatinho chega; no lugar aparece um coração que some aos poucos.
    for i, alvo in enumerate(alvos):
        x, y = centro(*alvo)
        t = captura[alvo]
        css.append(f"@keyframes b{i}{{{visivel(0, t, total)}}}")
        corpo.append(f'<g transform="translate({x - 4.5:.1f},{y - 4.5:.1f})">'
                     f'<use href="#bug" style="animation:b{i} {total:.2f}s linear infinite"/></g>')
        a = 100 * t / total
        b = 100 * min(t + .9, total) / total
        css.append(f"@keyframes h{i}{{0%,{a:.3f}%{{opacity:0;transform:translateY(0)}}"
                   f"{a + .01:.3f}%{{opacity:1;transform:translateY(0)}}"
                   f"{b:.3f}%,100%{{opacity:0;transform:translateY(-10px)}}}}")
        corpo.append(f'<g transform="translate({x - 3.5:.1f},{y - 3.5:.1f})">'
                     f'<use href="#cor" style="opacity:0;animation:h{i} {total:.2f}s linear infinite"/></g>')

    # Movimento do gatinho, virando para o lado em que anda.
    lado = 1
    quadros = []
    larg_gato = len(GATO[0][0]) * 2.2
    for i, (c, r) in enumerate(caminho):
        if i:
            dc = c - caminho[i - 1][0]
            lado = dc if dc else lado
        x, y = centro(c, r)
        tx = x - larg_gato * .75 if lado > 0 else x + larg_gato * .75
        quadros.append(f"{100 * i * SEG_POR_PASSO / total:.3f}%{{transform:translate({tx:.1f}px,{y - 15:.1f}px) scale({lado},1)}}")
    quadros.append("100%{" + quadros[-1].split("{", 1)[1])
    css.append("@keyframes gato{" + "".join(quadros) + "}")
    css.append("@keyframes q0{0%,49%{opacity:1}50%,100%{opacity:0}}")
    css.append("@keyframes q1{0%,49%{opacity:0}50%,100%{opacity:1}}")
    corpo.append(f'<g style="animation:gato {total:.2f}s linear infinite">'
                 f'<use href="#g0" style="animation:q0 .3s step-end infinite"/>'
                 f'<use href="#g1" style="opacity:0;animation:q1 .3s step-end infinite"/></g>')

    # Placar: bugs pegos e nível.
    tempos = sorted(captura.values())
    for j in range(len(tempos) + 1):
        ini = tempos[j - 1] if j else 0
        fim_j = tempos[j] if j < len(tempos) else total
        css.append(f"@keyframes s{j}{{{visivel(ini, fim_j, total)}}}")
        corpo.append(f'<text x="{gx}" y="{TOPO - 18}" style="opacity:{0 if j else 1};'
                     f'animation:s{j} {total:.2f}s linear infinite">BUGS: {j:03d}/{len(tempos):03d}</text>')
    niveis = 5
    for n in range(1, niveis + 1):
        ini = tempos[int((n - 1) * len(tempos) / niveis)] if n > 1 and tempos else 0
        fim_n = tempos[int(n * len(tempos) / niveis)] if n < niveis and tempos else total
        css.append(f"@keyframes l{n}{{{visivel(ini, fim_n, total)}}}")
        corpo.append(f'<text x="{largura - gx}" y="{TOPO - 18}" text-anchor="end" style="opacity:{0 if n > 1 else 1};'
                     f'animation:l{n} {total:.2f}s linear infinite">NÍVEL {n}</text>')

    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{largura}" height="{altura}" '
            f'viewBox="0 0 {largura} {altura}"><title>Gatinho caçando os bugs dos meus commits</title>'
            f'<style>{"".join(css)}</style><defs>{"".join(defs)}</defs>{"".join(corpo)}</svg>')


if __name__ == "__main__":
    grade = dados_exemplo() if "--exemplo" in sys.argv else buscar_contribuicoes()
    SAIDA.parent.mkdir(parents=True, exist_ok=True)
    SAIDA.write_text(gerar(grade), encoding="utf-8")
    print(f"gerado: {SAIDA}")
