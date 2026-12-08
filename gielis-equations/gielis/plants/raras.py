"""Plantas e árvores raras (Lote 2 da pesquisa em `ynn-generator/PESQUISA_PLANTAS.md`):
welwitschia, lithops, tacca, bromélia, platycerium, ginkgo, paulownia e rafflesia.

Mesma convenção das espécies de `gielis.plants.exoticas`: cada espécie é uma função
`gerar_x(rng, altura=None)` que devolve `(partes, segmentos)`, onde `partes` é a lista
de `(vértices, faces, cor)` — todas levam cor de vértice, como as flores — e `segmentos`
o esqueleto (dicts `start`, `end`, `r0`, `r1`, `depth`). `altura` só vale para as
árvores (ginkgo e paulownia, `ARVORES_RARAS`): é a altura-alvo em metros; sem ela, cada
árvore sorteia a sua, de muda a veterana. Nas outras espécies é ignorada.

As duas árvores usam a mesma tartaruga de `gielis.plants.lsystem` (uma gramática
estocástica por espécie, `GRAMATICAS_RARAS`), mas montam a malha por conta própria
porque levam folhas e flores coloridas: o ginkgo tem folhas em leque (verdes ou, em
parte das árvores, douradas de outono) e a paulownia, folhas enormes e cachos de flores
tubulares lilases.

Coordenadas de construção: Z pra cima, base da planta na origem.
"""

import math

import numpy as np

from . import foliage, lsystem
from .exoticas import _mistura_verde, _segmento, _tubo
from .flowers import (
    VERDE_FOLHA,
    VERDE_HASTE,
    VERDE_PRATA,
    _esfera,
    _folha,
    _orientar,
    anel_de_petalas,
    corola,
    mais_claro,
    mais_escuro,
)
from .mesh_utils import tube_mesh

COROA_WELWITSCHIA = (0.36, 0.29, 0.22)
FOLHA_WELWITSCHIA = (0.46, 0.52, 0.26)
PONTA_WELWITSCHIA = (0.6, 0.5, 0.28)
CONE_WELWITSCHIA = (0.78, 0.26, 0.1)
PEDRAS_VIVAS = [(0.56, 0.5, 0.42), (0.63, 0.46, 0.38), (0.5, 0.52, 0.46), (0.66, 0.58, 0.42)]
VERDE_ESCURO = (0.12, 0.34, 0.17)
ROXO_TACCA = (0.2, 0.06, 0.24)
FILAMENTO_TACCA = (0.1, 0.04, 0.11)
BRACTEAS_BROMELIA = [(0.82, 0.12, 0.14), (0.95, 0.45, 0.12), (0.88, 0.25, 0.5), (0.95, 0.78, 0.15)]
CASCA_TRONCO = (0.3, 0.22, 0.15)
MUSGO = (0.22, 0.42, 0.18)
LOBO_RAFFLESIA = (0.62, 0.1, 0.06)
MANCHA_RAFFLESIA = (0.9, 0.78, 0.65)
CASCA_GINKGO = (0.42, 0.37, 0.3)
CASCA_PAULOWNIA = (0.38, 0.33, 0.28)
FOLHA_GINKGO = (0.46, 0.62, 0.2)
OUTONO_GINKGO = (0.93, 0.78, 0.18)
LILAS = (0.62, 0.45, 0.8)


def _fita(pontos, larguras, normal, ondula=0.0, fase=0.0):
    """Fita (tira achatada) ao longo de uma linha de pontos 3D: `larguras` dá a largura em
    cada ponto, `normal` a direção "pra cima" da fita (a largura corre perpendicular à
    linha e a `normal`) e `ondula` o quanto as bordas sobem e descem, alternadas, como
    uma folha ondulada. Devolve `(vértices, faces)`."""
    pontos = np.asarray(pontos, float)
    normal = np.asarray(normal, float)
    normal = normal / np.linalg.norm(normal)
    n = len(pontos)
    verts = []
    for i in range(n):
        t = pontos[min(i + 1, n - 1)] - pontos[max(i - 1, 0)]
        t = t / max(np.linalg.norm(t), 1e-9)
        lado = np.cross(t, normal)
        if np.linalg.norm(lado) < 1e-6:  # linha paralela à normal: escolhe um lado qualquer
            lado = np.cross(t, [1.0, 0.0, 0.0])
        lado = lado / np.linalg.norm(lado)
        w = larguras[i] / 2.0
        onda = normal * ondula * math.sin(fase + 1.4 * i)
        verts += [pontos[i] - lado * w + onda, pontos[i] + lado * w - onda]
    faces = []
    for i in range(n - 1):
        a, b, c, d = 2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2
        faces += [[a, b, c], [a, c, d]]
    return np.array(verts), np.array(faces, dtype=int)


def _disco(centro, raio, n, fase, elevacao, raio_interno=0.0):
    """Disco (ou anel, com `raio_interno` > 0) em taça, de borda ondulada, deitado em
    `centro`: o raio oscila 10% em volta de `raio` (cinco ondas, deslocadas por `fase`) e
    a borda sobe até `elevacao`. Devolve `(vértices, faces)`."""
    centro = np.asarray(centro, float)
    angs = [2 * math.pi * k / n for k in range(n)]
    ext = [raio * (1.0 + 0.1 * math.sin(5 * a + fase)) for a in angs]
    alto = lambda r: elevacao * (r / raio) ** 1.5
    if raio_interno <= 0:
        verts = [centro] + [centro + [r * math.cos(a), r * math.sin(a), alto(r)] for a, r in zip(angs, ext)]
        faces = [[0, 1 + k, 1 + (k + 1) % n] for k in range(n)]
        return np.array(verts), np.array(faces, dtype=int)
    verts, faces = [], []
    for a, r in zip(angs, ext):
        ri = r * raio_interno / raio
        verts += [centro + [ri * math.cos(a), ri * math.sin(a), alto(ri)], centro + [r * math.cos(a), r * math.sin(a), alto(r)]]
    for k in range(n):
        j = (k + 1) % n
        faces += [[2 * k, 2 * k + 1, 2 * j + 1], [2 * k, 2 * j + 1, 2 * j]]
    return np.array(verts), np.array(faces, dtype=int)


# ----------------------------------------------------------------- welwitschia
def gerar_welwitschia(rng, altura=None):
    """Welwitschia: uma coroa baixa e rachada, como um pão achatado, e só duas folhas —
    fitas enormes que saem de lados opostos, deitam no chão, encrespam e vão se
    desfiando em tiras nas pontas, queimadas pelo tempo. Duas a quatro pequenas pinhas
    vermelhas sobem de hastes curtas, junto da coroa."""
    raio = rng.uniform(0.28, 0.42)
    alto = rng.uniform(0.14, 0.24)
    partes = [
        (*_esfera(np.array([0.0, 0.0, alto * 0.3]), raio, alto * 0.9 / raio, n_lat=5, n_lon=12), COROA_WELWITSCHIA),
        (*_esfera(np.array([0.0, 0.0, alto * 0.75]), raio * 0.68, alto * 0.6 / raio, n_lat=4, n_lon=10), mais_escuro(COROA_WELWITSCHIA, 0.15)),
    ]
    rumo0 = rng.uniform(0, 2 * math.pi)
    n = 16
    for lado in (0, 1):
        rumo = rumo0 + lado * math.pi + rng.uniform(-0.15, 0.15)
        comp = rng.uniform(1.4, 2.4)
        curva = rng.uniform(-1.3, 1.3)  # quanto a folha vira, no total, até a ponta
        larg = rng.uniform(0.24, 0.36)
        passo = comp / n
        p = np.array([raio * 0.55 * math.cos(rumo), raio * 0.55 * math.sin(rumo), alto * 0.85])
        pts, larguras, rumos = [], [], []
        for i in range(n + 1):
            t = i / n
            rumos.append(rumo + curva * t**1.5)
            p = np.array([p[0], p[1], 0.03 + (alto * 0.85 - 0.03) * max(0.0, 1.0 - t / 0.2) ** 2])  # desce até o chão
            pts.append(p.copy())
            larguras.append(larg * (0.55 + 0.45 * math.sin(min(t / 0.3, 1.0) * math.pi / 2)) * (1.0 - 0.25 * t))
            p = p + np.array([math.cos(rumos[-1]), math.sin(rumos[-1]), 0.0]) * passo
        corte = int(n * 0.55)  # daqui pra frente a folha se desfia
        v, f = _fita(pts[: corte + 1], larguras[: corte + 1], [0, 0, 1], ondula=0.025, fase=rng.uniform(0, 6.28))
        partes.append((v, f, FOLHA_WELWITSCHIA))
        tiras = rng.randint(3, 5)
        for j in range(tiras):
            desvio = j - (tiras - 1) / 2.0
            q, rum = pts[corte].copy(), rumos[corte]
            sp, sw = [q.copy()], [larguras[corte] / tiras * 1.3]
            for i in range(corte + 1, n + 1):
                s = (i - corte) / (n - corte)
                rum += desvio * 0.12 + rng.uniform(-0.1, 0.1)  # cada tira se abre e enrola por si
                q = q + np.array([math.cos(rum), math.sin(rum), 0.0]) * passo
                q[2] = 0.03 + 0.05 * s * rng.random()
                sp.append(q.copy())
                sw.append(larguras[corte] / tiras * (1.2 - 0.9 * s))
            v, f = _fita(sp, sw, [0, 0, 1], ondula=0.02, fase=rng.uniform(0, 6.28))
            partes.append((v, f, PONTA_WELWITSCHIA))
    for _ in range(rng.randint(2, 4)):  # pinhas
        ang = rng.uniform(0, 2 * math.pi)
        base = np.array([raio * 0.35 * math.cos(ang), raio * 0.35 * math.sin(ang), alto])
        topo = base + np.array([0.0, 0.0, rng.uniform(0.18, 0.3)])
        partes.append(_tubo(base, topo, 0.008, 0.006, lados=4, cor=VERDE_HASTE))
        partes.append((*_esfera(topo, 0.03, 1.8, n_lat=4, n_lon=7), CONE_WELWITSCHIA))
    return partes, [_segmento([0, 0, 0], [0, 0, alto], raio * 0.8, raio * 0.7)]


# --------------------------------------------------------------------- lithops
def gerar_lithops(rng, altura=None):
    """Lithops (pedras-vivas): de quatro a oito "pedras" de dois lóbulos separados por uma
    fenda, meio enterradas, de tamanho exagerado (7 a 12 cm de raio — plantas de verdade
    têm 2 ou 3). Cada lóbulo tem uma janela escura no topo; entre elas, seixos de cor
    parecida disfarçam as plantas. Uma em cada três touceiras tem uma flor, branca ou
    amarela, aberta no meio da fenda de uma delas."""
    n = rng.randint(4, 8)
    base = rng.choice(PEDRAS_VIVAS)
    pedras = []
    for _ in range(80):  # sorteio com afastamento mínimo
        if len(pedras) >= n:
            break
        r = rng.uniform(0.07, 0.12)
        a, d = rng.uniform(0, 2 * math.pi), 0.6 * math.sqrt(rng.random())
        x, y = d * math.cos(a), d * math.sin(a)
        if all(math.hypot(x - px, y - py) > r + pr + 0.04 for px, py, pr, _e in pedras):
            pedras.append((x, y, r, rng.uniform(0, math.pi)))
    partes = []
    for x, y, r, eixo in pedras:
        cor = tuple(min(1.0, max(0.0, c + rng.uniform(-0.04, 0.04))) for c in base)
        rl = r * 0.6
        for lado in (-1, 1):
            c = np.array([x + lado * r * 0.64 * math.cos(eixo), y + lado * r * 0.64 * math.sin(eixo), 0.0])
            partes.append((*_esfera(c, rl, 0.9, n_lat=4, n_lon=8), cor))
            janela = c + np.array([0.0, 0.0, rl * 0.82])
            partes.append((*_esfera(janela, rl * 0.5, 0.25, n_lat=3, n_lon=7), mais_escuro((0.5, 0.55, 0.4), 0.25)))
    for _ in range(rng.randint(3, 6)):  # seixos de verdade
        a, d = rng.uniform(0, 2 * math.pi), 0.75 * math.sqrt(rng.random())
        c = np.array([d * math.cos(a), d * math.sin(a), 0.0])
        partes.append((*_esfera(c, rng.uniform(0.04, 0.09), 0.55, n_lat=4, n_lon=8), mais_escuro(base, rng.uniform(0.0, 0.12))))
    if pedras and rng.random() < 0.34:
        x, y, r, _eixo = pedras[0]
        cor = rng.choice([(0.97, 0.85, 0.2), (0.97, 0.96, 0.9)])
        camadas = [dict(raio=r * 1.9 * (0.8**k), petalas=20, n1=1.0, n2=3.0, n3=3.0, elevacao=0.015, giro=k * 0.15) for k in range(2)]
        partes += corola([x, y, r * 0.55], [0, 0, 1], camadas, cor, (0.95, 0.75, 0.15), r * 0.3)
    return partes, [_segmento([0, 0, 0], [0, 0, 0.1], 0.05, 0.05)]


# ----------------------------------------------------------------------- tacca
def gerar_tacca(rng, altura=None):
    """Tacca (planta-morcego): um tufo de quatro a seis folhas largas e escuras em pecíolos
    longos e, no meio, uma haste alta com a flor: duas brácteas enormes abertas como asas
    de morcego, duas menores erguidas, um buquê de botões quase pretos e de 18 a 28
    filamentos finos, de até 34 cm, pendendo como bigodes. Altura de 0,75 a 1,1 m."""
    H = rng.uniform(0.75, 1.1)
    partes = []
    n = rng.randint(4, 6)
    for k in range(n):
        ang = 2 * math.pi * k / n + rng.uniform(-0.2, 0.2)
        fora = np.array([math.cos(ang), math.sin(ang), 0.0])
        p0 = np.array([0.0, 0.0, 0.02])
        p1 = fora * 0.16 + np.array([0.0, 0.0, 0.34])
        p2 = fora * 0.32 + np.array([0.0, 0.0, 0.44])
        partes.append(_tubo(p0, p1, 0.012, 0.01, lados=5, cor=VERDE_HASTE))
        partes.append(_tubo(p1, p2, 0.01, 0.008, lados=5, cor=VERDE_HASTE))
        partes.append(_folha(rng, p2, p2 - p1, rng.uniform(0.42, 0.55), largura=0.55, forca=1.4, queda=35, cor=VERDE_ESCURO))
    pts = [np.array([0.0, 0.0, H * s]) + np.array([0.04 * math.sin(3 * s), 0.0, 0.0]) for s in np.linspace(0, 1, 5)]
    segmentos = []
    for a, b in zip(pts, pts[1:]):
        partes.append(_tubo(a, b, 0.013, 0.01, lados=5, cor=mais_escuro(VERDE_HASTE, 0.3)))
        segmentos.append(_segmento(a, b, 0.013, 0.01))
    topo = pts[-1]
    giro = rng.uniform(0, 2 * math.pi)
    for lado in (0, 1):  # as asas
        lv, lf = foliage.leaf_mesh(shape_power=1.1, length=rng.uniform(0.28, 0.34), width_ratio=0.7)
        partes.append((foliage.place_leaf(lv, topo, np.array([0.0, 0.0, 1.0]), twist=giro + lado * math.pi, droop_deg=80), lf, ROXO_TACCA))
    for lado in (0, 1):  # as brácteas menores, mais erguidas
        lv, lf = foliage.leaf_mesh(shape_power=1.1, length=rng.uniform(0.18, 0.22), width_ratio=0.6)
        partes.append((foliage.place_leaf(lv, topo, np.array([0.0, 0.0, 1.0]), twist=giro + math.pi / 2 + lado * math.pi, droop_deg=40), lf, mais_claro(ROXO_TACCA, 0.15)))
    for _ in range(rng.randint(7, 10)):  # botões
        ang = rng.uniform(0, 2 * math.pi)
        c = topo + np.array([0.04 * math.cos(ang), 0.04 * math.sin(ang), rng.uniform(0.02, 0.05)])
        partes.append((*_esfera(c, 0.016, 1.3, n_lat=3, n_lon=6), (0.06, 0.02, 0.07)))
    for _ in range(rng.randint(18, 28)):  # bigodes
        ang = rng.uniform(0, 2 * math.pi)
        sai = np.array([math.cos(ang), math.sin(ang), 0.0])
        p = topo + sai * 0.02 + np.array([0.0, 0.0, 0.01])
        d = sai * 0.8 + np.array([0.0, 0.0, 0.4])
        comp = rng.uniform(0.22, 0.34)
        for _passo in range(6):
            d = d + np.array([0.0, 0.0, -0.28])
            d = d / np.linalg.norm(d)
            q = p + d * comp / 6.0
            partes.append(_tubo(p, q, 0.0035, 0.0028, lados=3, cor=FILAMENTO_TACCA))
            p = q
    return partes, segmentos


# -------------------------------------------------------------------- bromélia
def gerar_bromelia(rng, altura=None):
    """Bromélia: uma roseta de folhas duras e canaladas em duas voltas (a de fora aberta,
    a de dentro erguida e tingida da cor das brácteas) que forma uma taça no centro, e
    uma espiga de brácteas coloridas — vermelhas, laranja, rosa ou amarelas — com botões
    violeta, subindo da taça. De 0,5 a 0,8 m."""
    cor = rng.choice(BRACTEAS_BROMELIA)
    partes = _folhas_roseta(rng, rng.randint(11, 14), rng.uniform(0.55, 0.75), (20, 45), VERDE_FOLHA)
    partes += _folhas_roseta(rng, rng.randint(7, 9), rng.uniform(0.4, 0.55), (55, 80), tuple(0.6 * a + 0.4 * b for a, b in zip(VERDE_FOLHA, cor)))
    z0, z1 = 0.12, rng.uniform(0.5, 0.8)
    partes.append(_tubo([0, 0, z0], [0, 0, z1], 0.014, 0.01, lados=5, cor=mais_escuro(cor, 0.2)))
    n = rng.randint(9, 13)
    for k in range(n):
        t = k / (n - 1)
        lv, lf = foliage.leaf_mesh(shape_power=0.9, length=0.05 + 0.2 * (1.0 - 0.45 * t), width_ratio=0.5)
        z = z0 + (z1 - z0) * (0.2 + 0.8 * t)
        partes.append((foliage.place_leaf(lv, np.array([0.0, 0.0, z]), np.array([0.0, 0.0, 1.0]), twist=k * 2.4, droop_deg=20 + 25 * t), lf, cor))
    for k in range(rng.randint(4, 6)):  # botões violeta entre as brácteas
        ang = k * 2.4
        z = z0 + (z1 - z0) * rng.uniform(0.5, 1.0)
        partes.append((*_esfera(np.array([0.055 * math.cos(ang), 0.055 * math.sin(ang), z]), 0.014, 1.5, n_lat=3, n_lon=6), (0.42, 0.25, 0.7)))
    return partes, [_segmento([0, 0, 0], [0, 0, z1], 0.03, 0.01)]


def _folhas_roseta(rng, n, comprimento, elevacao, cor):
    """Uma volta de `n` folhas de tira (largura 12% do comprimento) saindo da base em
    leque, de `elevacao` (graus, faixa) sobre o chão; cada uma com um tom de verde
    ligeiramente diferente. Devolve partes coloridas."""
    partes = []
    for k in range(n):
        lv, lf = foliage.leaf_mesh(shape_power=1.0, length=comprimento * rng.uniform(0.85, 1.15), width_ratio=0.12)
        mundo = foliage.place_leaf(lv, np.array([0.0, 0.0, 0.05]), np.array([0.0, 0.0, -1.0]), twist=2 * math.pi * k / n + rng.uniform(-0.2, 0.2), droop_deg=rng.uniform(*elevacao))
        tom = tuple(min(1.0, max(0.0, c + rng.uniform(-0.04, 0.04))) for c in cor)
        partes.append((mundo, lf, tom))
    return partes


# ---------------------------------------------------------------- platycerium
def _chifre(rng, partes, p, d, normal, comp, larg, nivel, cor):
    """Um trecho de fronde fértil de platycerium (um "chifre de alce"): uma fita plana, que
    cresce a partir de `p` na direção `d` curvando-se pra fora, e que se bifurca em duas
    (`nivel` até 2), cada uma 78% mais curta e 70% mais estreita, no plano perpendicular a
    `normal`. Acrescenta as fitas a `partes`."""
    n = 6
    pts, ws = [p], [larg]
    q, dd = p.copy(), d.copy()
    for i in range(1, n + 1):
        dd = lsystem._rotacionar(normal, dd, -rng.uniform(0.05, 0.2))  # a ponta se abre pra fora
        dd = dd / np.linalg.norm(dd)
        q = q + dd * comp / n
        pts.append(q.copy())
        ws.append(larg * (1.0 + 0.25 * math.sin(math.pi * i / n)) * (0.55 if i == n else 1.0))
    v, f = _fita(pts, ws, normal)
    partes.append((v, f, cor))
    if nivel < 2:
        for lado in (-1, 1):
            d2 = lsystem._rotacionar(normal, dd, lado * math.radians(rng.uniform(28, 42)))
            _chifre(rng, partes, q, d2, normal, comp * 0.78, larg * 0.7, nivel + 1, cor)


def gerar_platycerium(rng, altura=None):
    """Platycerium (chifre-de-veado): uma epífita presa a um toro de madeira caído, coberto
    de musgo. Sobre ele, a fronde-escudo, redonda e ondulada, verde no meio e marrom
    ressecada na borda, e de três a cinco frondes férteis de cor prata — fitas planas
    que se bifurcam em "chifres de alce", em vários níveis, e se abrem pra fora."""
    meio = rng.uniform(0.35, 0.5)
    partes = [
        _tubo([-meio, 0, 0.13], [meio, 0, 0.13], 0.13, 0.12, lados=8, cor=CASCA_TRONCO),
        _tubo([-meio * 0.7, 0, 0.14], [meio * 0.5, 0, 0.14], 0.135, 0.125, lados=8, cor=MUSGO),
    ]
    R = rng.uniform(0.26, 0.34)
    centro = np.array([0.0, 0.0, 0.28])
    fase = rng.uniform(0, 6.28)
    v, f = _disco(centro, R * 0.78, 20, fase, 0.05 * 0.6)
    partes.append((v, f, (0.45, 0.58, 0.3)))
    v, f = _disco(centro, R, 20, fase, 0.05, raio_interno=R * 0.78)
    partes.append((v, f, (0.4, 0.3, 0.18)))
    n = rng.randint(3, 5)
    for k in range(n):
        az = 2 * math.pi * k / n + rng.uniform(-0.3, 0.3)
        fora = np.array([math.cos(az), math.sin(az), 0.0])
        normal = np.cross(fora, [0.0, 0.0, 1.0])
        p = centro + fora * 0.05 + np.array([0.0, 0.0, 0.04])
        d = fora * 0.35 + np.array([0.0, 0.0, 1.0])
        _chifre(rng, partes, p, d / np.linalg.norm(d), normal, rng.uniform(0.3, 0.42), rng.uniform(0.06, 0.09), 0, VERDE_PRATA)
    return partes, [_segmento([-meio, 0, 0.13], [meio, 0, 0.13], 0.13, 0.12)]


# ------------------------------------------------------------ árvores raras (L)
GRAMATICAS_RARAS = {
    # Tronco reto que sobe, de ramos curtos e ascendentes, estreitos em cima (os
    # ramos saem ANTES do broto `A` na cadeia, pra nascerem ao longo do tronco e não
    # todos no topo): a copa de coluna do ginkgo, com um cacho de folhas em leque em cada ponta.
    "ginkgo": dict(
        altura=(6.0, 24.0),
        axioma="FFA",
        regras={
            "A": [(0.6, "F'![&+B]/[&-B]/A"), (0.4, "F'![&B]/[&+B]/A")],
            "B": [(0.55, "F'!LB"), (0.3, "F'!L[+B]B"), (0.15, "F'!L")],
        },
        iteracoes=(5, 6),
        fim={"A": "L", "B": "L"},
        angulo=(28.0, 38.0),
        giro=lsystem.ANGULO_DOURADO,
        comprimento=0.55,
        raio=0.08,
        afina=0.88,
        encurta=0.9,
        tropismo=((0.0, 0.0, 1.0), 0.04),
    ),
    # Copa larga de poucos ramos grossos e folhas gigantes; na primavera, cachos
    # de flores tubulares nas pontas.
    "paulownia": dict(
        altura=(5.0, 16.0),
        axioma="FFA",
        regras={
            "A": [(0.6, "F'![&+B][&-B]/[&B]/A"), (0.4, "F'![&B]/[&+B]/[&-B]/A")],
            "B": [(0.6, "F'!LB[+B]"), (0.4, "F'!L[-B]B")],
        },
        iteracoes=(4, 5),
        fim={"A": "L", "B": "L"},
        angulo=(42.0, 56.0),
        giro=lsystem.ANGULO_DOURADO,
        comprimento=0.65,
        raio=0.1,
        afina=0.85,
        encurta=0.87,
        tropismo=((0.0, 0.0, 1.0), -0.05),
    ),
}


def _arvore_l(rng, nome, altura, montar):
    """Gera o esqueleto da árvore `nome` (de `GRAMATICAS_RARAS`) pela tartaruga de
    `lsystem`, escala-o até `altura` (sorteada de muda a veterana se None) e entrega
    segmentos, pontas e o fator de escala `k` à função `montar`, que devolve as partes.
    Devolve `(partes, segmentos)`."""
    gram = GRAMATICAS_RARAS[nome]
    cadeia = lsystem.reescrever(rng, gram, rng.randint(*gram["iteracoes"]))
    segmentos, pontas = lsystem.interpretar(rng, cadeia, gram)
    lo, hi = gram["altura"]
    altura = altura if altura is not None else rng.triangular(lo, hi, lo + 0.4 * (hi - lo))
    natural = max(max(s["end"][2], s["start"][2]) for s in segmentos)
    k = altura / max(natural, 1e-6)
    for seg in segmentos:
        for chave in ("start", "end"):
            seg[chave] = seg[chave] * k
        seg["r0"] *= k
        seg["r1"] *= k
    pontas = [(pos * k, direcao, tipo) for pos, direcao, tipo in pontas]
    if len(pontas) > lsystem.MAX_PONTAS:
        pontas = rng.sample(pontas, lsystem.MAX_PONTAS)
    return montar(rng, segmentos, pontas, k), segmentos


def _galhos(segmentos, cor):
    """Cada segmento do esqueleto vira um tubo colorido de `cor` (8 lados, ou 5 nos finos)."""
    partes = []
    for seg in segmentos:
        v, f = tube_mesh(seg, n_sides=8 if seg["r0"] > 0.02 else 5, cross_section_n=2.0)
        if len(v):
            partes.append((v, f, cor))
    return partes


def _folha_leque(rng, pos, direcao, raio, cor):
    """Folha de ginkgo: um leque de ~140 graus com uma fenda no meio da borda, presa em `pos`
    e voltada pra `direcao` (sacudida e puxada pra baixo), meio em concha. Devolve a parte
    colorida."""
    n = 9
    abertura = math.radians(rng.uniform(65, 80))
    pontos = [np.zeros(3)]
    for i in range(n + 1):
        a = -abertura + 2 * abertura * i / n
        r = raio * (1.0 - 0.35 * math.exp(-((a / 0.12) ** 2)))  # a fenda do meio
        x, z = r * math.sin(a), r * math.cos(a)
        pontos.append(np.array([x, 0.12 * x * x / raio, z]))  # a concha
    verts = np.array(pontos)
    giro = rng.uniform(0, 2 * math.pi)  # o leque gira em torno do próprio eixo
    c, s = math.cos(giro), math.sin(giro)
    verts = np.column_stack([verts[:, 0] * c - verts[:, 1] * s, verts[:, 0] * s + verts[:, 1] * c, verts[:, 2]])
    d = np.asarray(direcao, float) + np.array([rng.uniform(-0.7, 0.7), rng.uniform(-0.7, 0.7), rng.uniform(-0.8, 0.1)])
    faces = np.array([[0, 1 + i, 2 + i] for i in range(n)], dtype=int)
    return _orientar(verts, pos, d), faces, cor


def gerar_ginkgo(rng, altura=None):
    """Ginkgo: árvore de copa estreita, em coluna, de ramos ascendentes (L-system) e folhas
    em leque, em cachos de oito a doze nas pontas. Em 4 de cada 10 árvores as folhas
    estão douradas, de outono. De 6 a 24 m, ou `altura`."""
    outono = rng.random() < 0.4

    def montar(rng, segmentos, pontas, k):
        """Galhos de casca cinzenta e, em cada ponta, o cacho de folhas em leque."""
        partes = _galhos(segmentos, CASCA_GINKGO)
        base = OUTONO_GINKGO if outono else FOLHA_GINKGO
        for pos, direcao, _tipo in pontas:
            for _ in range(rng.randint(8, 12)):
                cor = tuple(min(1.0, max(0.0, c + rng.uniform(-0.05, 0.05))) for c in base)
                partes.append(_folha_leque(rng, pos, direcao, rng.uniform(0.15, 0.22) * k**0.6, cor))
        return partes

    return _arvore_l(rng, "ginkgo", altura, montar)


def gerar_paulownia(rng, altura=None):
    """Paulownia (árvore-foxglove): copa larga de ramos grossos, folhas enormes em coração
    e, em 6 de cada 10 árvores, floradas — cachos eretos de flores tubulares lilases nas
    pontas dos ramos. De 5 a 16 m, ou `altura`."""
    em_flor = rng.random() < 0.6

    def montar(rng, segmentos, pontas, k):
        """Galhos de casca clara, folhas largas em cada ponta e, se `em_flor`, até 22 cachos."""
        partes = _galhos(segmentos, CASCA_PAULOWNIA)
        escala = k**0.6
        for pos, direcao, _tipo in pontas:
            for _ in range(rng.randint(1, 2)):
                lv, lf = foliage.leaf_mesh(shape_power=1.3, length=rng.uniform(0.28, 0.42) * escala, width_ratio=0.85, n_points=14)
                partes.append((foliage.place_leaf(lv, pos, direcao, twist=rng.uniform(0, 6.28), droop_deg=rng.uniform(15, 45)), lf, _mistura_verde(rng)))
        if em_flor:
            for pos, _direcao, _tipo in rng.sample(pontas, min(22, len(pontas))):
                partes += _cacho_paulownia(rng, pos, k**0.6)
        return partes

    return _arvore_l(rng, "paulownia", altura, montar)


def _cacho_paulownia(rng, base, escala):
    """Cacho ereto de flores da paulownia: um eixo curto que sobe de `base` com sete a nove
    flores tubulares (esferas alongadas lilases, de garganta mais escura) espalhadas em
    volta dele. Devolve partes coloridas."""
    comp = 0.4 * escala
    topo = np.asarray(base, float) + np.array([0.0, 0.0, comp])
    partes = [_tubo(base, topo, 0.008 * escala, 0.006 * escala, lados=4, cor=VERDE_HASTE)]
    cor = tuple(min(1.0, max(0.0, c + rng.uniform(-0.06, 0.06))) for c in LILAS)
    for _ in range(rng.randint(7, 9)):
        t = rng.uniform(0.25, 1.0)
        ang = rng.uniform(0, 2 * math.pi)
        fora = np.array([math.cos(ang), math.sin(ang), 0.0])
        c = np.asarray(base, float) + np.array([0.0, 0.0, comp * t]) + fora * 0.05 * escala
        v, f = _esfera(np.zeros(3), 0.05 * escala, 1.9, n_lat=4, n_lon=7)
        partes.append((_orientar(v, c, fora * 0.9 + np.array([0.0, 0.0, 0.5])), f, cor))
        partes.append((*_esfera(c + fora * 0.03 * escala, 0.014 * escala, 1.0, n_lat=3, n_lon=5), mais_escuro(cor, 0.45)))
    return partes


# ------------------------------------------------------------------- rafflesia
def gerar_rafflesia(rng, altura=None):
    """Rafflesia: uma flor de 0,9 a 1,4 m deitada no chão, sem folhas nem caule — cinco
    lóbulos grossos, vermelho-tijolo, salpicados de manchas claras e verrugosas, em volta
    de um anel carnudo e de um copo escuro e eriçado. Uma videira de madeira passa por
    baixo, parasitada, com dois a três botões fechados, como repolhos escuros."""
    R = rng.uniform(0.45, 0.7)
    elev = 0.1
    cor = tuple(min(1.0, max(0.0, c + rng.uniform(-0.04, 0.04))) for c in LOBO_RAFFLESIA)
    partes = []
    giro = rng.uniform(0, 2 * math.pi)
    v, f = anel_de_petalas(R, 5, 1.0, 1.6, 1.6, elev, giro)
    for dz, escala, tom in ((0.0, 1.0, cor), (-0.035, 0.97, mais_escuro(cor, 0.35))):  # um segundo anel por baixo dá a espessura
        w = v.copy()
        w[:, 0] *= escala
        w[:, 1] *= escala
        w[:, 2] += 0.03 + dz
        partes.append((w, f, tom))
    for _ in range(rng.randint(18, 28)):  # manchas
        r = R * rng.uniform(0.35, 0.9)
        a = rng.uniform(0, 2 * math.pi)
        z = 0.03 + elev * (r / R) ** 1.5 + 0.015
        partes.append((*_esfera(np.array([r * math.cos(a), r * math.sin(a), z]), rng.uniform(0.03, 0.055), 0.2, n_lat=3, n_lon=6), MANCHA_RAFFLESIA))
    # anel carnudo e copo central
    aro = [np.array([0.22 * R * math.cos(t), 0.22 * R * math.sin(t), 0.1]) for t in np.linspace(0, 2 * math.pi, 19)]
    for a, b in zip(aro, aro[1:]):
        partes.append(_tubo(a, b, 0.04, 0.04, lados=5, cor=(0.85, 0.6, 0.5)))
    partes.append((*_esfera(np.array([0.0, 0.0, 0.1]), 0.19 * R, 0.3, n_lat=4, n_lon=10), (0.2, 0.04, 0.05)))
    for _ in range(rng.randint(12, 18)):  # espinhos do disco
        a = rng.uniform(0, 2 * math.pi)
        r = rng.uniform(0.02, 0.15) * R
        base = np.array([r * math.cos(a), r * math.sin(a), 0.1])
        partes.append(_tubo(base, base + np.array([0.0, 0.0, rng.uniform(0.04, 0.08)]), 0.008, 0.003, lados=3, cor=(0.3, 0.1, 0.1)))
    # a videira hospedeira, e os botões
    y = 0.0
    pts = []
    for t in np.linspace(-1.4, 1.5, 14):
        y += rng.uniform(-0.1, 0.1)
        pts.append(np.array([t * R, y, 0.05 + 0.03 * math.sin(3 * t)]))
    for a, b in zip(pts, pts[1:]):
        partes.append(_tubo(a, b, 0.035, 0.035, lados=5, cor=(0.38, 0.28, 0.2)))
    for _ in range(rng.randint(2, 3)):
        lado = rng.choice((-1, 1))
        c = np.array([lado * R * rng.uniform(1.1, 1.6), rng.uniform(-0.25, 0.25) + lado * 0.1, 0.0])
        r = rng.uniform(0.1, 0.16)
        partes.append((*_esfera(c + np.array([0.0, 0.0, r * 0.7]), r, 0.8, n_lat=4, n_lon=9), (0.3, 0.12, 0.14)))
        for j in range(5):  # brácteas sobrepostas
            lv, lf = foliage.leaf_mesh(shape_power=0.9, length=r * 1.5, width_ratio=0.8)
            partes.append((foliage.place_leaf(lv, c + np.array([0.0, 0.0, r * 0.2]), np.array([0.0, 0.0, 1.0]), twist=2 * math.pi * j / 5, droop_deg=62), lf, (0.22, 0.08, 0.1)))
    return partes, [_segmento([0, 0, 0], [0, 0, 0.1], 0.2 * R, 0.2 * R)]


RARAS = {
    "welwitschia": gerar_welwitschia,
    "lithops": gerar_lithops,
    "tacca": gerar_tacca,
    "bromelia": gerar_bromelia,
    "platycerium": gerar_platycerium,
    "ginkgo": gerar_ginkgo,
    "paulownia": gerar_paulownia,
    "rafflesia": gerar_rafflesia,
}
ESPECIES_RARAS = tuple(RARAS)
# as que são árvores (aceitam `altura` e crescem de muda a veterana)
ARVORES_RARAS = ("ginkgo", "paulownia")
