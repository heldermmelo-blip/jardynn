"""Criaturas de Ynn em malha 3D: as 14 criaturas do bestiário de `ynn.creatures`
(`CREATURES`), cada uma montada de primitivas simples — elipsoides, tubos,
sólidos de revolução (torneados), fitas e folhas — e pintada por cor de vértice.

São modelos "de dioramas": parados, de baixa resolução, feitos para se reconhecer
de longe (o bando de pássaros virado pra quem chega, a estátua de braço erguido,
o jarro de boca aberta). Nada se anima aqui; o Godot só os posiciona.

Cada criatura é uma função `gerar_x(rng)` que devolve `(partes, segmentos)`, a
convenção das plantas de `gielis.plants`: `partes` é a lista de `(vértices, faces,
cor)` e `segmentos` o esqueleto (um segmento-base, usado só pra saber a altura).
Todas ficam com os pés em z = 0, de frente pro +X, centradas na origem; criaturas
em grupo (pássaros, mariposas, peças de xadrez...) se espalham em volta dela.
`gerar_criatura(rng, chave, out_path)` escreve o `.obj` (com `plants.mesh_utils.write_obj`).

Coordenadas de construção: Z pra cima; `write_obj` remapeia pra Y-up.
"""

import math

import numpy as np

from .plants import foliage
from .plants.exoticas import _segmento, _tubo
from .plants.flowers import _esfera, mais_claro, mais_escuro
from .plants.mesh_utils import orthonormal_basis, write_obj
from .plants.raras import _fita

# cores
BRANCO_AVE = (0.95, 0.95, 0.92)
LARANJA_BICO = (0.95, 0.6, 0.2)
CREME_MARIPOSA = (0.9, 0.87, 0.74)
LUVA = (0.93, 0.92, 0.87)
PELO_CERVO = (0.45, 0.32, 0.22)
GALHADA = (0.55, 0.46, 0.34)
GRAMA = (0.24, 0.42, 0.15)
TERRA = (0.3, 0.22, 0.13)
PELO_GATO = (0.04, 0.04, 0.05)
MARMORE = (0.82, 0.82, 0.78)
LIMO = (0.25, 0.42, 0.2)
SEBE = (0.1, 0.32, 0.13)
RAIZ = (0.35, 0.26, 0.17)
XADREZ_BRANCO = (0.92, 0.9, 0.82)
XADREZ_PRETO = (0.08, 0.07, 0.07)
FERRO = (0.3, 0.3, 0.32)
ACO = (0.64, 0.66, 0.7)
FERRUGEM = (0.5, 0.28, 0.15)
LATAO = (0.75, 0.6, 0.2)
PORCELANA = (0.96, 0.96, 0.98)
AZUL_PORCELANA = (0.1, 0.25, 0.55)
JARRO_VERDE = (0.45, 0.62, 0.25)
JARRO_VERMELHO = (0.6, 0.12, 0.14)
OSSO = (0.85, 0.82, 0.7)
TREPADEIRA = (0.2, 0.42, 0.18)
VESTIDO = (0.85, 0.8, 0.68)
BARRA_PRETA = (0.15, 0.12, 0.1)
ESPINHO = (0.25, 0.2, 0.12)


# ---------------------------------------------------------------- primitivas
def _girar(v, pitch=0.0, yaw=0.0):
    """Gira vértices `v` (N x 3): `pitch` em torno de Y (positivo baixa o nariz, ou seja o
    +X vai pra -Z) e depois `yaw` em torno de Z."""
    cp, sp = math.cos(pitch), math.sin(pitch)
    v = np.column_stack([v[:, 0] * cp + v[:, 2] * sp, v[:, 1], -v[:, 0] * sp + v[:, 2] * cp])
    cy, sy = math.cos(yaw), math.sin(yaw)
    return np.column_stack([v[:, 0] * cy - v[:, 1] * sy, v[:, 0] * sy + v[:, 1] * cy, v[:, 2]])


def _elipsoide(centro, semi, cor, pitch=0.0, yaw=0.0, n_lat=6, n_lon=10):
    """Elipsoide de semieixos `semi` (x, y, z) em `centro`, girado por `pitch` e `yaw`.
    Devolve a parte `(vértices, faces, cor)`."""
    v, f = _esfera(np.zeros(3), 1.0, 1.0, n_lat=n_lat, n_lon=n_lon)
    v = _girar(v * np.asarray(semi, float), pitch, yaw)
    return v + np.asarray(centro, float), f, cor


def _torneado(perfil, cor, lados=14, achatamento=1.0, centro=(0.0, 0.0, 0.0)):
    """Sólido de revolução em torno do eixo Z: `perfil` é uma lista de `(raio, z)` de baixo
    pra cima; `achatamento` multiplica o raio em Y (saia achatada, por exemplo). Devolve
    a parte `(vértices, faces, cor)`."""
    anel = []
    for r, z in perfil:
        for j in range(lados):
            a = 2 * math.pi * j / lados
            anel.append([r * math.cos(a), r * achatamento * math.sin(a), z])
    faces = []
    for i in range(len(perfil) - 1):
        for j in range(lados):
            k = (j + 1) % lados
            a, b, c, d = i * lados + j, i * lados + k, (i + 1) * lados + k, (i + 1) * lados + j
            faces += [[a, b, c], [a, c, d]]
    return np.array(anel) + np.asarray(centro, float), np.array(faces, dtype=int), cor


def _transformar(partes, yaw=0.0, escala=1.0, desloc=(0.0, 0.0, 0.0)):
    """Leva as `partes` pra outro lugar: escala, gira `yaw` em torno de Z e desloca."""
    saida = []
    for parte in partes:
        v = _girar(np.asarray(parte[0], float) * escala, 0.0, yaw) + np.asarray(desloc, float)
        saida.append((v, parte[1], parte[2]))
    return saida


def _espinho(base, direcao, comp, r, cor=ESPINHO):
    """Espinho: um cone fino de `base`, na `direcao`, com `comp` de comprimento."""
    d = np.asarray(direcao, float)
    d = d / np.linalg.norm(d)
    return _tubo(base, np.asarray(base, float) + d * comp, r, 0.001, lados=3, cor=cor)


def _helice(a, b, raio, voltas, r_tubo, cor, n=14, fase=0.0):
    """Trepadeira que se enrola de `a` a `b` em volta do eixo que os une: `raio` da hélice,
    `voltas` completas. Devolve a lista de tubos."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    eixo = b - a
    u, v = orthonormal_basis(eixo)
    pts = [a + eixo * t + (u * math.cos(fase + 2 * math.pi * voltas * t) + v * math.sin(fase + 2 * math.pi * voltas * t)) * raio for t in np.linspace(0, 1, n)]
    return [_tubo(p, q, r_tubo, r_tubo, lados=4, cor=cor) for p, q in zip(pts, pts[1:])]


def _folhinha(rng, pos, comp, cor=TREPADEIRA):
    """Folha pequena pregada em `pos`, de direção e giro sorteados."""
    lv, lf = foliage.leaf_mesh(shape_power=1.2, length=comp, width_ratio=0.45, n_points=10)
    t = np.array([rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-0.3, 1.0)])
    return foliage.place_leaf(lv, np.asarray(pos, float), t / np.linalg.norm(t), twist=rng.uniform(0, 6.28), droop_deg=rng.uniform(10, 40)), lf, cor


def _base(altura):
    """Esqueleto mínimo de uma criatura: um segmento de pé a cabeça."""
    return [_segmento([0, 0, 0], [0, 0, altura], 0.1, 0.1)]


# ---------------------------------------------------------- bando de pássaros
def _ave(rng, cor=BRANCO_AVE):
    """Um pássaro pousado, de frente pro +X: corpo inclinado, cabeça, bico, asas dobradas, cauda e pernas."""
    cauda = mais_escuro(cor, 0.1)
    partes = [
        _elipsoide([0, 0, 0.17], (0.12, 0.075, 0.085), cor, pitch=-0.25),
        _elipsoide([0.12, 0, 0.27], (0.05, 0.045, 0.05), cor),
        _tubo([0.165, 0, 0.265], [0.225, 0, 0.255], 0.016, 0.002, lados=4, cor=LARANJA_BICO),
        _elipsoide([-0.15, 0, 0.2], (0.09, 0.035, 0.015), cauda, pitch=-0.3),
    ]
    for lado in (-1, 1):
        partes.append(_elipsoide([-0.01, lado * 0.065, 0.19], (0.1, 0.022, 0.06), mais_escuro(cor, 0.08), pitch=-0.15))
        partes.append(_elipsoide([0.14, lado * 0.032, 0.285], (0.008, 0.008, 0.008), (0.02, 0.02, 0.02), n_lat=3, n_lon=5))
        partes.append(_tubo([0.0, lado * 0.03, 0.1], [0.01, lado * 0.03, 0.0], 0.007, 0.006, lados=3, cor=LARANJA_BICO))
    return partes


def gerar_passaros_brancos(rng):
    """Bando de Pássaros Brancos: de 7 a 12 pássaros pousados em volta de um ponto, todos
    virados pro centro, como quem observa, dois ou três com a cabeça mais alta."""
    partes = []
    for _ in range(rng.randint(7, 12)):
        ang = rng.uniform(0, 2 * math.pi)
        d = 0.35 + 1.0 * math.sqrt(rng.random())
        pos = (d * math.cos(ang), d * math.sin(ang), 0.0)
        partes += _transformar(_ave(rng), yaw=ang + math.pi + rng.uniform(-0.3, 0.3), escala=rng.uniform(1.2, 1.7), desloc=pos)
    return partes, _base(0.5)


# ---------------------------------------------------- enxame de mariposas
def _mariposa(rng):
    """Uma mariposa de asas abertas (duas fortes, duas de trás), corpo peludo, antenas
    plumosas e manchas escuras em forma de olho."""
    partes = [
        _elipsoide([0, 0, 0], (0.13, 0.035, 0.035), (0.6, 0.55, 0.45)),
        _elipsoide([0.14, 0, 0.01], (0.03, 0.03, 0.03), (0.6, 0.55, 0.45), n_lat=4, n_lon=7),
    ]
    for lado in (-1, 1):
        partes.append(_tubo([0.15, lado * 0.01, 0.03], [0.27, lado * 0.1, 0.13], 0.004, 0.002, lados=3, cor=(0.4, 0.35, 0.3)))
        for comp, droop, giro, cor in ((0.42, -25, 0.5, CREME_MARIPOSA), (0.32, 8, -0.5, mais_escuro(CREME_MARIPOSA, 0.12))):
            lv, lf = foliage.leaf_mesh(shape_power=1.0, length=comp, width_ratio=0.7, n_points=14)
            tw = (math.pi + giro) if lado > 0 else -giro
            partes.append((foliage.place_leaf(lv, np.array([0.04, 0.0, 0.02]), np.array([0.0, 0.0, 1.0]), twist=tw, droop_deg=droop), lf, cor))
        partes.append(_elipsoide([0.0, lado * 0.26, 0.08], (0.035, 0.035, 0.012), (0.18, 0.12, 0.12), n_lat=3, n_lon=6))
    return partes


def gerar_mariposas_gigantes(rng):
    """Enxame de Mariposas Gigantes: de cinco a oito mariposas de meio metro de envergadura
    pairando a alturas diferentes (de 0,6 a 1,9 m) em volta de um ponto, cada uma de um lado."""
    partes = []
    for _ in range(rng.randint(5, 8)):
        ang = rng.uniform(0, 2 * math.pi)
        d = 0.2 + 1.0 * math.sqrt(rng.random())
        pos = (d * math.cos(ang), d * math.sin(ang), rng.uniform(0.6, 1.9))
        partes += _transformar(_mariposa(rng), yaw=rng.uniform(0, 2 * math.pi), escala=rng.uniform(1.0, 1.4), desloc=pos)
    return partes, _base(1.9)


# -------------------------------------------------------- luvas animadas
def _luva(rng):
    """Uma luva que anda sobre as pontas dos dedos: palma achatada, punho de babado,
    quatro dedos arqueados (três gomos) e o polegar aberto de lado."""
    partes = [_elipsoide([0, 0, 0.1], (0.1, 0.085, 0.035), LUVA)]
    cv, cf, cc = _torneado([(0.06, 0.0), (0.075, 0.07), (0.085, 0.13), (0.065, 0.16)], LUVA, lados=10)
    partes.append((_girar(cv, math.pi / 2) + np.array([-0.26, 0.0, 0.1]), cf, cc))  # o punho, deitado ao longo de X
    for k, y in enumerate((-0.06, -0.02, 0.02, 0.06)):
        comp = 0.09 + 0.02 * (1 if k in (1, 2) else 0)
        p = np.array([0.08, y, 0.1])
        d = np.array([1.0, y * 1.5, 0.35])
        for passo in range(3):
            d = d / np.linalg.norm(d)
            q = p + d * comp / 1.6
            partes.append(_tubo(p, q, 0.017 - 0.002 * passo, 0.015 - 0.002 * passo, lados=5, cor=LUVA))
            p = q
            d = d + np.array([0.0, 0.0, -0.8])
    partes.append(_tubo([0.0, 0.08, 0.1], [0.06, 0.16, 0.14], 0.018, 0.014, lados=5, cor=LUVA))
    partes.append(_tubo([0.06, 0.16, 0.14], [0.1, 0.19, 0.08], 0.014, 0.012, lados=5, cor=LUVA))
    partes.append(_elipsoide([0.0, 0.0, 0.14], (0.03, 0.03, 0.004), (0.55, 0.45, 0.3), n_lat=3, n_lon=6))  # mancha de bolor
    return partes


def gerar_luvas_animadas(rng):
    """Par de Luvas Animadas: duas luvas brancas e manchadas, de 25 cm cada, andando lado a lado
    sobre os dedos; uma deixou o polegar levantado."""
    partes = _transformar(_luva(rng), yaw=0.3, escala=1.5, desloc=(0.0, -0.3, 0.0))
    partes += _transformar(_luva(rng), yaw=-0.45, escala=1.5, desloc=(-0.15, 0.3, 0.0))
    return partes, _base(0.3)


# ------------------------------------------------------ cervo de galhos
def _galhada(rng, partes, p, d, comp, r, nivel):
    """Um galho da galhada: sai de `p` na direção `d`, e se divide em dois ou três, até o
    nível 3; as pontas finais levam uma folha. Acrescenta os tubos a `partes`."""
    d = np.asarray(d, float) / np.linalg.norm(d)
    q = np.asarray(p, float) + d * comp
    partes.append(_tubo(p, q, r, r * 0.7, lados=4, cor=GALHADA))
    if nivel >= 3:
        if rng.random() < 0.5:
            partes.append(_folhinha(rng, q, 0.1))
        return
    for _ in range(rng.choice((2, 3))):
        desvio = np.array([rng.uniform(-0.8, 0.8), rng.uniform(-0.8, 0.8), rng.uniform(-0.2, 0.9)])
        _galhada(rng, partes, q, d + desvio, comp * rng.uniform(0.55, 0.75), r * 0.7, nivel + 1)


def gerar_cervo_de_galhos(rng):
    """Cervo de Galhos Excessivos: um cervo de corpo comprido e patas finas, de uns 1,2 m na
    cernelha, com uma galhada tão excessiva que cobre a cabeça e o pescoço — dois grandes
    candelabros de galhos que se dividem quatro vezes e carregam folhas."""
    partes = [
        _elipsoide([0, 0, 1.0], (0.62, 0.24, 0.28), PELO_CERVO),
        _elipsoide([-0.4, 0, 1.0], (0.3, 0.23, 0.26), mais_escuro(PELO_CERVO, 0.1)),
        _tubo([0.45, 0, 1.15], [0.82, 0, 1.55], 0.1, 0.07, lados=7, cor=PELO_CERVO),
        _elipsoide([0.95, 0, 1.6], (0.19, 0.075, 0.085), PELO_CERVO, pitch=0.5),
        _elipsoide([1.12, 0, 1.52], (0.04, 0.035, 0.03), (0.1, 0.07, 0.06), n_lat=3, n_lon=6),
        _tubo([-0.62, 0, 1.05], [-0.8, 0, 0.8], 0.04, 0.015, lados=4, cor=mais_claro(PELO_CERVO, 0.3)),
    ]
    for x in (-0.38, 0.4):
        for y in (-0.15, 0.15):
            joelho = [x + 0.03, y, 0.55]
            partes.append(_tubo([x, y, 0.95], joelho, 0.055, 0.035, lados=5, cor=PELO_CERVO))
            partes.append(_tubo(joelho, [x - 0.03, y, 0.06], 0.035, 0.022, lados=5, cor=PELO_CERVO))
            partes.append(_tubo([x - 0.03, y, 0.06], [x - 0.02, y, 0.0], 0.03, 0.03, lados=5, cor=(0.1, 0.08, 0.07)))
    for lado in (-1, 1):
        _galhada(rng, partes, [0.93, lado * 0.05, 1.66], [0.1, lado * 0.45, 1.0], 0.38, 0.03, 0)
    return partes, _base(2.6)


# --------------------------------------------------- algo sob a grama
def gerar_algo_sob_a_grama(rng):
    """Algo Sob a Grama: nunca se vê a criatura, só o que ela faz: um dorso comprido que
    ergue a relva num montículo de terra revirada, seguido de três ou quatro calombos menores
    em fila sinuosa, e tufos de grama espetados, deslocados, por todo o trajeto."""
    partes = []
    p = np.array([0.0, 0.0, 0.0])
    rumo = 0.0
    n = rng.randint(4, 5)
    for k in range(n):
        tam = (1.0 - 0.17 * k)
        centro = p + np.array([0.0, 0.0, -0.05])
        partes.append(_elipsoide(centro, (0.7 * tam, 0.38 * tam, 0.34 * tam), TERRA, yaw=rumo))
        partes.append(_elipsoide(centro + np.array([0.0, 0.0, 0.04]), (0.62 * tam, 0.3 * tam, 0.3 * tam), GRAMA, yaw=rumo))
        for _ in range(int(14 * tam)):
            a = rng.uniform(0, 2 * math.pi)
            r = rng.uniform(0.0, 0.8) * tam
            base = centro + np.array([r * 0.9 * math.cos(a), r * 0.5 * math.sin(a), 0.1])
            lv, lf = foliage.leaf_mesh(shape_power=1.0, length=rng.uniform(0.18, 0.4), width_ratio=0.05, n_points=8)
            tom = tuple(min(1.0, max(0.0, c + rng.uniform(-0.05, 0.05))) for c in GRAMA)
            partes.append((foliage.place_leaf(lv, base, np.array([0.0, 0.0, 1.0]), twist=rng.uniform(0, 6.28), droop_deg=rng.uniform(5, 35)), lf, tom))
        rumo += rng.uniform(-0.5, 0.5)
        p = p - np.array([math.cos(rumo), math.sin(rumo), 0.0]) * (1.1 * tam + 0.2)
    return partes, _base(0.5)


# ---------------------------------------------------- gato preto sem rosto
def gerar_gato_sem_rosto(rng):
    """Gato Preto Sem Rosto: um gato negro sentado, de lombo curvo e cauda enrolada, com uma
    cabeça lisa onde deveria haver olhos, nariz e boca — só um tom ligeiramente mais
    pálido, como pele esticada — e as orelhas bem eretas."""
    c = PELO_GATO
    partes = [
        _elipsoide([0, 0, 0.26], (0.22, 0.15, 0.24), c, pitch=-0.5),
        _elipsoide([-0.12, 0, 0.14], (0.18, 0.18, 0.14), c),
        _elipsoide([0.18, 0, 0.55], (0.115, 0.1, 0.1), c, pitch=0.15),
        _elipsoide([0.29, 0, 0.53], (0.02, 0.07, 0.07), (0.13, 0.13, 0.16), n_lat=4, n_lon=7),  # o rosto liso
    ]
    for lado in (-1, 1):
        partes.append(_tubo([0.15, lado * 0.06, 0.63], [0.13, lado * 0.09, 0.74], 0.04, 0.003, lados=4, cor=c))
        partes.append(_tubo([0.14, lado * 0.075, 0.37], [0.2, lado * 0.075, 0.0], 0.04, 0.025, lados=5, cor=c))
        partes.append(_elipsoide([0.22, lado * 0.075, 0.02], (0.06, 0.03, 0.02), c, n_lat=3, n_lon=6))
        partes.append(_elipsoide([-0.1, lado * 0.12, 0.03], (0.09, 0.04, 0.03), c, n_lat=3, n_lon=6))
    p = np.array([-0.25, 0.0, 0.05])
    d = np.array([-0.3, 0.8, 0.3])
    for _ in range(7):
        d = d / np.linalg.norm(d)
        q = p + d * 0.1
        partes.append(_tubo(p, q, 0.032, 0.028, lados=5, cor=c))
        p = q
        d = d + np.array([0.35, 0.0, 0.2])
    return _transformar(partes, escala=1.3), _base(0.95)


# ---------------------------------------------------- estátua errante
def gerar_estatua_errante(rng):
    """Estátua Errante: uma figura de mármore em túnica longa, quase de tamanho natural e
    um pouco maior, caminhando — um pé à frente, um braço apontando — de rosto sem olhos, com
    líquen verde na base, nos ombros e nas dobras da roupa."""
    partes = [
        _torneado([(0.1, 0.0), (0.38, 0.0), (0.4, 0.1), (0.3, 0.75), (0.24, 1.2), (0.22, 1.35)], MARMORE, lados=14),
        _torneado([(0.22, 1.35), (0.26, 1.5), (0.22, 1.68), (0.09, 1.72)], MARMORE, lados=12),
        _elipsoide([0.03, 0, 1.84], (0.11, 0.095, 0.125), mais_claro(MARMORE, 0.05)),
        _tubo([0.0, 0, 1.7], [0.0, 0, 1.76], 0.06, 0.05, lados=6, cor=MARMORE),
        _elipsoide([0.28, 0.0, 0.07], (0.16, 0.07, 0.05), MARMORE),  # o pé à frente
        _tubo([0.04, 0.2, 1.6], [0.35, 0.3, 1.58], 0.065, 0.05, lados=6, cor=MARMORE),  # o braço apontando
        _tubo([0.35, 0.3, 1.58], [0.66, 0.34, 1.55], 0.05, 0.035, lados=6, cor=MARMORE),
        _elipsoide([0.72, 0.35, 1.55], (0.07, 0.03, 0.025), MARMORE, n_lat=3, n_lon=6),
        _tubo([0.0, -0.22, 1.6], [-0.06, -0.3, 1.2], 0.06, 0.05, lados=6, cor=MARMORE),
        _tubo([-0.06, -0.3, 1.2], [0.08, -0.26, 0.95], 0.05, 0.04, lados=6, cor=MARMORE),
    ]
    for _ in range(rng.randint(7, 11)):  # líquen
        z = rng.choice((0.12, 0.3, 0.5, 1.6, 1.75))
        a = rng.uniform(0, 2 * math.pi)
        r = 0.36 if z < 0.6 else 0.25
        partes.append(_elipsoide([r * math.cos(a), r * math.sin(a), z], (0.06, 0.06, 0.03), LIMO, pitch=0.0, n_lat=3, n_lon=6))
    return partes, _base(2.0)


# ---------------------------------------------------- topiária ambulante
def _bola_de_sebe(rng, centro, raio, tom=SEBE):
    """Um bloco de sebe aparada: elipsoide de baixa resolução, de cor um pouco diferente."""
    cor = tuple(min(1.0, max(0.0, c + rng.uniform(-0.03, 0.03))) for c in tom)
    return _elipsoide(centro, (raio * rng.uniform(0.9, 1.1), raio * rng.uniform(0.85, 1.0), raio * rng.uniform(0.85, 1.05)), cor, n_lat=4, n_lon=7)


def gerar_topiaria_ambulante(rng):
    """Topiária Ambulante: uma sebe aparada em forma de fera de quatro patas, do tamanho de um
    boi — dorso largo, pescoço, uma cabeça de focinho quadrado e dois olhos amarelos acesos —
    andando sobre quatro colunas de folhagem; atrás, raízes arrastadas e terra solta."""
    partes = []
    for x, rz in ((-0.45, 0.45), (0.0, 0.5), (0.45, 0.45)):
        partes.append(_bola_de_sebe(rng, [x, 0, 1.05], rz))
        partes.append(_bola_de_sebe(rng, [x, 0.3, 0.95], rz * 0.7))
        partes.append(_bola_de_sebe(rng, [x, -0.3, 0.95], rz * 0.7))
    partes.append(_bola_de_sebe(rng, [0.8, 0, 1.45], 0.28))
    partes.append(_bola_de_sebe(rng, [0.95, 0, 1.62], 0.27))
    partes.append(_bola_de_sebe(rng, [1.2, 0, 1.6], 0.2))
    for lado in (-1, 1):
        partes.append(_bola_de_sebe(rng, [0.97, lado * 0.15, 1.9], 0.1))  # orelhas de cone
        partes.append(_elipsoide([1.28, lado * 0.1, 1.68], (0.03, 0.03, 0.03), (1.0, 0.85, 0.2), n_lat=3, n_lon=5))
    for x in (-0.5, 0.5):
        for y in (-0.28, 0.28):
            for z in (0.18, 0.45, 0.72):
                partes.append(_bola_de_sebe(rng, [x, y, z], 0.17 - 0.015 * (z > 0.4)))
    partes.append(_bola_de_sebe(rng, [-0.85, 0, 1.15], 0.18))
    for _ in range(rng.randint(5, 8)):  # raízes arrastadas
        a = rng.uniform(-0.8, 0.8)
        p = np.array([-0.5, rng.uniform(-0.25, 0.25), 0.2])
        for passo in range(4):
            q = p + np.array([-0.2 * math.cos(a), 0.2 * math.sin(a) + rng.uniform(-0.05, 0.05), -0.04])
            partes.append(_tubo(p, q, 0.03, 0.022, lados=4, cor=RAIZ))
            p = q
    return partes, _base(2.0)


# ---------------------------------------------------- jogo de xadrez animado
PERFIS_XADREZ = {
    "peao": [(0.17, 0.0), (0.17, 0.05), (0.1, 0.12), (0.07, 0.3), (0.12, 0.34), (0.1, 0.38), (0.12, 0.45), (0.1, 0.55), (0.04, 0.58)],
    "torre": [(0.2, 0.0), (0.2, 0.06), (0.14, 0.14), (0.12, 0.5), (0.18, 0.55), (0.18, 0.7), (0.12, 0.7), (0.12, 0.66)],
    "bispo": [(0.19, 0.0), (0.19, 0.05), (0.12, 0.14), (0.08, 0.4), (0.16, 0.46), (0.07, 0.7), (0.1, 0.78), (0.02, 0.92)],
    "dama": [(0.21, 0.0), (0.21, 0.06), (0.13, 0.15), (0.08, 0.55), (0.17, 0.62), (0.2, 0.78), (0.1, 0.74), (0.12, 0.85), (0.04, 0.92)],
    "rei": [(0.22, 0.0), (0.22, 0.06), (0.14, 0.16), (0.09, 0.6), (0.18, 0.68), (0.2, 0.85), (0.1, 0.82), (0.06, 0.9)],
}


def _peca_de_xadrez(tipo, cor, rng):
    """Uma peça (`tipo` de `PERFIS_XADREZ` ou "cavalo") feita de revolução, com um ornamento
    no alto (cruz do rei, ameias da torre, a cabeça do cavalo). A altura vai de 0,6 a 1,25 m,
    quase uma criança de altura. Devolve as partes."""
    if tipo == "cavalo":
        partes = [_torneado([(0.2, 0.0), (0.2, 0.06), (0.13, 0.15), (0.11, 0.4)], cor, lados=12)]
        partes.append(_elipsoide([0.0, 0, 0.55], (0.12, 0.09, 0.2), cor, pitch=0.2))
        partes.append(_elipsoide([0.14, 0, 0.7], (0.17, 0.07, 0.07), cor, pitch=0.7))
        partes.append(_tubo([-0.06, 0, 0.72], [-0.18, 0, 0.5], 0.05, 0.02, lados=4, cor=mais_escuro(cor, 0.1)))  # crina
        partes.append(_elipsoide([0.04, 0.06, 0.72], (0.015, 0.015, 0.015), (0.8, 0.1, 0.1), n_lat=3, n_lon=5))
        return partes
    partes = [_torneado(PERFIS_XADREZ[tipo], cor, lados=12)]
    topo = PERFIS_XADREZ[tipo][-1][1]
    if tipo == "rei":
        partes.append(_tubo([0, 0, topo], [0, 0, topo + 0.22], 0.025, 0.025, lados=4, cor=cor))
        partes.append(_tubo([-0.08, 0, topo + 0.15], [0.08, 0, topo + 0.15], 0.025, 0.025, lados=4, cor=cor))
    elif tipo == "torre":
        for k in range(4):
            a = k * math.pi / 2 + math.pi / 4
            partes.append(_tubo([0.13 * math.cos(a), 0.13 * math.sin(a), 0.7], [0.13 * math.cos(a), 0.13 * math.sin(a), 0.8], 0.05, 0.05, lados=4, cor=cor))
    elif tipo == "dama":
        for k in range(6):
            a = k * math.pi / 3
            partes.append(_elipsoide([0.15 * math.cos(a), 0.15 * math.sin(a), 0.86], (0.03, 0.03, 0.03), cor, n_lat=3, n_lon=5))
    return partes


def gerar_jogo_de_xadrez_animado(rng):
    """Jogo de Xadrez Animado: de seis a oito peças de xadrez, brancas e pretas, de 0,6 a
    1,3 m de altura, em duas filas frente a frente, cada uma inclinada pra um lado como
    se tivesse acabado de dar um passo — rei, dama, bispo, cavalo, torre e peões."""
    tipos = ["rei", "dama", "bispo", "cavalo", "torre", "peao", "peao", "peao"]
    rng.shuffle(tipos)
    partes = []
    for k, tipo in enumerate(tipos[: rng.randint(6, 8)]):
        branca = k % 2 == 0
        peca = _peca_de_xadrez(tipo, XADREZ_BRANCO if branca else XADREZ_PRETO, rng)
        escala = rng.uniform(1.5, 2.0)
        col, linha = k // 2, k % 2
        inclina = rng.uniform(-0.2, 0.2)
        peca = [(_girar(v, inclina, 0.0), f, c) for v, f, c in peca]
        partes += _transformar(peca, yaw=(0.0 if branca else math.pi) + rng.uniform(-0.3, 0.3), escala=escala, desloc=(0.9 * (1 if branca else -1) * 0.5 + rng.uniform(-0.1, 0.1), (col - 1.5) * 0.7, 0.0))
    return partes, _base(1.5)


# ---------------------------------------------------- podadeira mecânica
def _lamina(p, d, normal, comp, larg, cor):
    """Lâmina de tesoura: uma fita estreita que sai de `p` na direção `d`, larga na base e
    afinando até a ponta. `normal` é a face da lâmina."""
    d = np.asarray(d, float) / np.linalg.norm(d)
    pts = [np.asarray(p, float) + d * comp * t for t in np.linspace(0, 1, 6)]
    larguras = [larg * (1.0 - 0.8 * t) for t in np.linspace(0, 1, 6)]
    v, f = _fita(pts, larguras, normal)
    return v, f, cor


def gerar_podadeira_mecanica(rng):
    """Podadeira Mecânica: uma tesoura de poda gigante, de lâminas de aço de um metro e meio
    abertas em V, as argolas das alças de latão, o pino do eixo grosso, andando sobre
    quatro pernas finas de ferro, articuladas, como as de uma aranha; ferrugem e engrenagens
    à mostra."""
    abertura = math.radians(rng.uniform(22, 36))
    z0 = 0.9
    pivo = np.array([0.0, 0.0, z0])
    partes = [_elipsoide(pivo, (0.1, 0.1, 0.08), LATAO, n_lat=4, n_lon=8), _elipsoide(pivo + np.array([0, 0, 0.06]), (0.06, 0.06, 0.04), FERRO, n_lat=3, n_lon=6)]
    for lado in (-1, 1):
        d = np.array([math.cos(abertura / 2), lado * math.sin(abertura / 2), 0.0])
        partes.append(_lamina(pivo, d, [0, 0, 1], 1.5, 0.2, ACO))
        partes.append(_lamina(pivo + np.array([0, 0, 0.01]), d, [0, 0, 1], 0.4, 0.16, FERRUGEM))
        da = np.array([-math.cos(abertura * 0.8), -lado * math.sin(abertura * 0.8), 0.0])
        alca = pivo + da * 0.55
        partes.append(_tubo(pivo, alca, 0.03, 0.025, lados=5, cor=FERRO))
        centro = alca + da * 0.18
        anel = [centro + np.array([0.0, 0.0, 0.0]) + 0.18 * (da * math.cos(t) + np.array([0, 0, 1.0]) * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 13)]
        for a, b in zip(anel, anel[1:]):
            partes.append(_tubo(a, b, 0.022, 0.022, lados=4, cor=LATAO))
    for k in range(4):  # as pernas
        ang = math.pi / 4 + k * math.pi / 2
        fora = np.array([math.cos(ang), math.sin(ang), 0.0])
        joelho = pivo + fora * 0.45 + np.array([0, 0, 0.35])
        pe = pivo + fora * 0.95 + np.array([0, 0, -z0])
        partes.append(_tubo(pivo, joelho, 0.025, 0.02, lados=4, cor=FERRO))
        partes.append(_tubo(joelho, pe, 0.02, 0.012, lados=4, cor=FERRO))
        partes.append(_elipsoide(joelho, (0.03, 0.03, 0.03), LATAO, n_lat=3, n_lon=6))
    for k in range(10):  # dentes da engrenagem em volta do eixo
        a = 2 * math.pi * k / 10
        partes.append(_tubo(pivo + np.array([0.13 * math.cos(a), 0.13 * math.sin(a), 0.0]), pivo + np.array([0.17 * math.cos(a), 0.17 * math.sin(a), 0.0]), 0.014, 0.014, lados=4, cor=LATAO))
    return partes, _base(1.1)


# ---------------------------------------------------- serva de porcelana
def gerar_serva_de_porcelana(rng):
    """Serva de Porcelana: uma criada de um metro e setenta, toda de louça branca, com saia em
    sino listrada de azul na barra, avental, touca e rosto pintado — dois pontos pretos
    e um risco vermelho —, carregando uma bandeja com xícaras à frente; trincas
    escuras correm pelo vestido."""
    partes = [
        _torneado([(0.12, 0.0), (0.5, 0.02), (0.46, 0.12), (0.3, 0.6), (0.2, 0.95), (0.16, 1.1)], PORCELANA, lados=16),
        _torneado([(0.505, 0.0), (0.5, 0.02), (0.47, 0.1), (0.505, 0.0)], AZUL_PORCELANA, lados=16),
        _torneado([(0.16, 1.1), (0.2, 1.25), (0.16, 1.4), (0.07, 1.48)], PORCELANA, lados=12),
        _elipsoide([0, 0, 1.6], (0.1, 0.09, 0.11), PORCELANA),
        _torneado([(0.12, 1.66), (0.14, 1.72), (0.07, 1.78), (0.02, 1.76)], PORCELANA, lados=10),
        _elipsoide([0.1, 0.035, 1.62], (0.012, 0.012, 0.012), (0.05, 0.05, 0.05), n_lat=3, n_lon=5),
        _elipsoide([0.1, -0.035, 1.62], (0.012, 0.012, 0.012), (0.05, 0.05, 0.05), n_lat=3, n_lon=5),
        _tubo([0.1, -0.03, 1.57], [0.1, 0.03, 1.57], 0.008, 0.008, lados=3, cor=(0.7, 0.1, 0.1)),
        _elipsoide([0.18, 0, 0.8], (0.13, 0.2, 0.18), mais_claro(PORCELANA, 0.0), n_lat=4, n_lon=8),  # avental
    ]
    for lado in (-1, 1):
        partes.append(_tubo([0.0, lado * 0.17, 1.38], [0.18, lado * 0.2, 1.12], 0.05, 0.04, lados=6, cor=PORCELANA))
        partes.append(_tubo([0.18, lado * 0.2, 1.12], [0.4, lado * 0.17, 1.12], 0.04, 0.035, lados=6, cor=PORCELANA))
    partes.append(_torneado([(0.0, 0.0), (0.26, 0.0), (0.28, 0.02), (0.0, 0.02)], AZUL_PORCELANA, lados=14, centro=(0.5, 0, 1.12)))
    for k in range(3):  # xícaras
        a = 2 * math.pi * k / 3
        partes.append(_torneado([(0.03, 0.0), (0.045, 0.01), (0.055, 0.07), (0.05, 0.07)], PORCELANA, lados=8, centro=(0.5 + 0.14 * math.cos(a), 0.14 * math.sin(a), 1.14)))
    for _ in range(rng.randint(4, 7)):  # trincas
        a, z = rng.uniform(0, 2 * math.pi), rng.uniform(0.2, 1.3)
        r = 0.3 if z < 0.9 else 0.2
        p = np.array([r * math.cos(a), r * math.sin(a), z])
        q = p + np.array([0.0, 0.0, rng.uniform(0.1, 0.25)]) + 0.04 * np.array([math.cos(a + 1), math.sin(a + 1), 0.0])
        partes.append(_tubo(p, q, 0.004, 0.003, lados=3, cor=(0.1, 0.1, 0.12)))
    return partes, _base(1.8)


# ---------------------------------------------------- jarro carnívoro
def gerar_jarro_carnivoro(rng):
    """Jarro Carnívoro: um jarro enorme de 1,3 m, de bojo verde estriado de vermelho, boca
    larga de borda dobrada e dentada, tampa arqueada por cima da boca escura, a base cercada
    por uma roseta de folhas e, de um lado, a gavinha grossa que o sustenta. O jarro fica
    parado — o Godot o repete e espalha, de 2 a 5, pelo conteúdo da estufa."""
    perfil = [(0.02, 0.0), (0.22, 0.12), (0.37, 0.45), (0.36, 0.75), (0.26, 1.05), (0.22, 1.2), (0.3, 1.32)]
    partes = []
    for i in range(len(perfil) - 1):
        cor = JARRO_VERMELHO if i % 2 else JARRO_VERDE
        partes.append(_torneado(perfil[i : i + 2], cor, lados=14))
    partes.append(_torneado([(0.3, 1.32), (0.28, 1.3), (0.0, 1.26)], (0.06, 0.04, 0.04), lados=14))  # a boca escura
    for k in range(14):  # dentes da borda
        a = 2 * math.pi * k / 14
        b = np.array([0.3 * math.cos(a), 0.3 * math.sin(a), 1.32])
        partes.append(_espinho(b, [math.cos(a) * 0.2, math.sin(a) * 0.2, -1.0], 0.1, 0.018, cor=JARRO_VERMELHO))
    lv, lf = foliage.leaf_mesh(shape_power=0.7, length=0.5, width_ratio=0.55)
    partes.append((foliage.place_leaf(lv, np.array([-0.28, 0.0, 1.36]), np.array([0.0, 0.0, 1.0]), twist=math.pi, droop_deg=-70), lf, mais_escuro(JARRO_VERDE, 0.2)))
    for k in range(9):  # roseta de folhas na base
        lv, lf = foliage.leaf_mesh(shape_power=1.2, length=rng.uniform(0.55, 0.8), width_ratio=0.2)
        partes.append((foliage.place_leaf(lv, np.array([0.0, 0.0, 0.05]), np.array([0.0, 0.0, -1.0]), twist=2 * math.pi * k / 9 + rng.uniform(-0.2, 0.2), droop_deg=rng.uniform(15, 40)), lf, mais_escuro(JARRO_VERDE, rng.uniform(0.0, 0.2))))
    p = np.array([0.1, 0.35, 1.3])
    for k in range(5):  # a gavinha que sustenta o jarro
        q = p + np.array([-0.05, 0.1, -0.2]) + np.array([0.0, 0.05 * math.sin(k), 0.0])
        partes.append(_tubo(p, q, 0.025, 0.025, lados=4, cor=TREPADEIRA))
        p = q
    return partes, _base(1.4)


# ---------------------------------------------------- esqueleto vegetal
def gerar_esqueleto_vegetal(rng):
    """Esqueleto Vegetal: um esqueleto humano em pé, meio curvado pra frente, o crânio de
    órbitas vazias e o maxilar solto, as costelas em arcos, um braço estendido; trepadeiras
    se enrolam nas costelas, na coluna e nos membros, com folhas, e pequenas flores brancas
    nascem dentro do peito."""
    partes = []
    base = np.array([0.0, 0.0, 0.95])
    pelve = _elipsoide(base, (0.1, 0.17, 0.08), OSSO, n_lat=4, n_lon=8)
    partes.append(pelve)
    coluna = [base + np.array([0.04 * k, 0.0, 0.1 * k]) for k in range(1, 8)]
    ant = base
    for p in coluna:
        partes.append(_tubo(ant, p, 0.022, 0.02, lados=5, cor=OSSO))
        ant = p
    topo = coluna[-1]
    for k, p in enumerate(coluna[1:6]):  # costelas
        larg = 0.15 - 0.012 * abs(k - 2)
        for lado in (-1, 1):
            pts = [p + np.array([0.02 + 0.07 * math.sin(t), lado * larg * (1 - math.cos(t)) / 1.3, -0.025 * t]) for t in np.linspace(0, math.pi * 0.85, 6)]
            for a, b in zip(pts, pts[1:]):
                partes.append(_tubo(a, b, 0.009, 0.008, lados=3, cor=OSSO))
    partes.append(_tubo(coluna[1] + np.array([0.12, 0, 0]), coluna[4] + np.array([0.12, 0, 0]), 0.015, 0.015, lados=4, cor=OSSO))  # esterno
    cranio = topo + np.array([0.1, 0.0, 0.14])
    partes.append(_elipsoide(cranio, (0.1, 0.085, 0.105), OSSO))
    partes.append(_elipsoide(cranio + np.array([0.07, 0.0, -0.1]), (0.07, 0.05, 0.03), mais_escuro(OSSO, 0.06), pitch=0.3, n_lat=4, n_lon=8))  # maxilar solto
    for lado in (-1, 1):
        partes.append(_elipsoide(cranio + np.array([0.085, lado * 0.04, 0.0]), (0.025, 0.025, 0.03), (0.05, 0.04, 0.03), n_lat=3, n_lon=6))
        ombro = coluna[5] + np.array([0.0, lado * 0.17, 0.02])
        if lado > 0:  # braço estendido
            cotovelo = ombro + np.array([0.2, 0.1, -0.02])
            mao = cotovelo + np.array([0.3, 0.05, 0.04])
        else:
            cotovelo = ombro + np.array([0.02, 0.04, -0.28])
            mao = cotovelo + np.array([0.12, 0.0, -0.25])
        partes.append(_tubo(ombro, cotovelo, 0.018, 0.015, lados=4, cor=OSSO))
        partes.append(_tubo(cotovelo, mao, 0.015, 0.012, lados=4, cor=OSSO))
        for dedo in range(4):
            partes.append(_tubo(mao, mao + np.array([0.09, (dedo - 1.5) * 0.02, -0.01 * dedo]), 0.006, 0.004, lados=3, cor=OSSO))
        quadril = base + np.array([0.0, lado * 0.1, -0.03])
        joelho = quadril + np.array([0.05, 0.0, -0.45])
        pe = joelho + np.array([-0.03, 0.0, -0.46])
        partes.append(_tubo(quadril, joelho, 0.025, 0.02, lados=4, cor=OSSO))
        partes.append(_tubo(joelho, pe, 0.02, 0.016, lados=4, cor=OSSO))
        partes.append(_elipsoide(pe + np.array([0.08, 0, 0.0]), (0.1, 0.035, 0.02), OSSO, n_lat=3, n_lon=6))
        partes += _helice(quadril, joelho, 0.04, 2.0, 0.008, TREPADEIRA, fase=lado)
    partes += _helice(base, topo, 0.09, 3.0, 0.012, TREPADEIRA, n=24)
    partes += _helice(coluna[1] + np.array([0.0, 0.15, 0.0]), coluna[1] + np.array([0.0, -0.15, 0.0]), 0.07, 1.5, 0.01, TREPADEIRA)
    for _ in range(9):
        t = rng.uniform(0.0, 1.0)
        pos = base + (topo - base) * t + np.array([rng.uniform(-0.1, 0.1), rng.uniform(-0.14, 0.14), 0.0])
        partes.append(_folhinha(rng, pos, 0.08))
    for _ in range(rng.randint(3, 5)):
        pos = coluna[rng.randint(2, 4)] + np.array([0.07, rng.uniform(-0.05, 0.05), rng.uniform(-0.03, 0.03)])
        partes.append(_elipsoide(pos, (0.02, 0.02, 0.012), (0.97, 0.95, 0.9), n_lat=3, n_lon=6))
    return _transformar(partes, escala=1.0), _base(1.9)


# ---------------------------------------------------- noiva de espinhos
def gerar_noiva_de_espinhos(rng):
    """Noiva de Espinhos: uma figura alta em vestido de noiva amarelado e enegrecido na barra,
    com a cauda arrastando atrás, o véu longo caindo da cabeça de rosto liso e pálido
    até o chão, e trepadeiras de espinhos grossos que se enrolam no vestido e nos braços; segura
    à frente um buquê de rosas secas, de caules espinhosos."""
    partes = [
        _torneado([(0.12, 0.0), (0.55, 0.0), (0.5, 0.15), (0.33, 0.7), (0.2, 1.05), (0.17, 1.2)], VESTIDO, lados=16),
        _torneado([(0.56, 0.0), (0.55, 0.0), (0.51, 0.14), (0.56, 0.0)], BARRA_PRETA, lados=16),
        _torneado([(0.17, 1.2), (0.2, 1.35), (0.16, 1.55), (0.07, 1.62)], VESTIDO, lados=12),
        _elipsoide([0.01, 0, 1.78], (0.1, 0.085, 0.12), (0.85, 0.82, 0.78)),
        _elipsoide([0.09, 0.035, 1.8], (0.02, 0.02, 0.03), (0.04, 0.03, 0.03), n_lat=3, n_lon=5),
        _elipsoide([0.09, -0.035, 1.8], (0.02, 0.02, 0.03), (0.04, 0.03, 0.03), n_lat=3, n_lon=5),
        _elipsoide([-0.75, 0, 0.05], (0.45, 0.25, 0.05), VESTIDO, n_lat=4, n_lon=8),  # a cauda
    ]
    v, f = _fita([[-0.05, 0, 1.9], [-0.15, 0, 1.4], [-0.25, 0, 0.8], [-0.35, 0, 0.1], [-0.6, 0, 0.02]], [0.26, 0.4, 0.55, 0.7, 0.8], [0, 1, 0], ondula=0.02)
    partes.append((v, f, mais_claro(VESTIDO, 0.2)))
    for lado in (-1, 1):  # braços de vime e espinhos
        ombro = np.array([0.0, lado * 0.19, 1.5])
        cotovelo = np.array([0.12, lado * 0.25, 1.25])
        mao = np.array([0.35, lado * 0.12, 1.2])
        partes.append(_tubo(ombro, cotovelo, 0.035, 0.03, lados=5, cor=TREPADEIRA))
        partes.append(_tubo(cotovelo, mao, 0.03, 0.025, lados=5, cor=TREPADEIRA))
        partes += _helice(ombro, mao, 0.05, 3.0, 0.008, ESPINHO, fase=lado)
    for _ in range(3):  # trepadeiras de espinhos em volta do vestido
        fase = rng.uniform(0, 6.28)
        pts = []
        for t in np.linspace(0, 1, 18):
            z = 0.1 + 1.25 * t
            r = 0.5 - 0.3 * min(1.0, t * 1.2) + 0.03
            a = fase + 2 * math.pi * 2.5 * t
            pts.append(np.array([r * math.cos(a), r * math.sin(a), z]))
        for p, q in zip(pts, pts[1:]):
            partes.append(_tubo(p, q, 0.014, 0.014, lados=4, cor=TREPADEIRA))
        for p in pts[::2]:
            fora = np.array([p[0], p[1], 0.0])
            partes.append(_espinho(p, fora + np.array([0, 0, 0.3]), 0.07, 0.012))
    for _ in range(rng.randint(4, 6)):
        partes.append(_elipsoide([0.42 + rng.uniform(-0.05, 0.05), rng.uniform(-0.1, 0.1), 1.25 + rng.uniform(-0.05, 0.1)], (0.045, 0.045, 0.04), (0.4, 0.06, 0.08), n_lat=3, n_lon=6))  # buquê
    for lado in (-1, 1):
        partes.append(_tubo([0.38, lado * 0.06, 1.2], [0.2, lado * 0.06, 0.95], 0.008, 0.008, lados=3, cor=TREPADEIRA))
    return _transformar(partes, escala=1.1), _base(2.1)


CRIATURAS = {
    "passaros_brancos": gerar_passaros_brancos,
    "mariposas_gigantes": gerar_mariposas_gigantes,
    "luvas_animadas": gerar_luvas_animadas,
    "cervo_de_galhos": gerar_cervo_de_galhos,
    "algo_sob_a_grama": gerar_algo_sob_a_grama,
    "gato_sem_rosto": gerar_gato_sem_rosto,
    "estatua_errante": gerar_estatua_errante,
    "topiaria_ambulante": gerar_topiaria_ambulante,
    "jogo_de_xadrez_animado": gerar_jogo_de_xadrez_animado,
    "podadeira_mecanica": gerar_podadeira_mecanica,
    "serva_de_porcelana": gerar_serva_de_porcelana,
    "jarro_carnivoro": gerar_jarro_carnivoro,
    "esqueleto_vegetal": gerar_esqueleto_vegetal,
    "noiva_de_espinhos": gerar_noiva_de_espinhos,
}


def gerar_criatura(rng, chave, out_path):
    """Gera a malha da criatura `chave` (de `CRIATURAS`) e a escreve em `out_path` como `.obj`
    com cor de vértice. Devolve `(out_path, segmentos)`."""
    if chave not in CRIATURAS:
        raise ValueError(f"criatura desconhecida: {chave!r} (opções: {sorted(CRIATURAS)})")
    partes, segmentos = CRIATURAS[chave](rng)
    write_obj(out_path, partes)
    return out_path, segmentos
