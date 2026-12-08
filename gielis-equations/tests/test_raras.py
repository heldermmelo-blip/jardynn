import os
import random

import numpy as np
import pytest

from gielis.plants import ARVORES_RARAS, ESPECIES_RARAS, SPECIES, generate_plant
from gielis.plants import raras


def _linhas(path):
    return [line.split()[1:] for line in open(path) if line.startswith("v ")]


def _pts(path):
    return np.array([[float(c) for c in v[:3]] for v in _linhas(path)])


def _gerar(tmp_path, especie, seed=1, **kw):
    return generate_plant(random.Random(seed), especie, out_path=os.path.join(tmp_path, f"{especie}_{seed}.obj"), **kw)


def test_eight_rare_species_are_registered():
    assert set(ESPECIES_RARAS) == {"welwitschia", "lithops", "tacca", "bromelia", "platycerium", "ginkgo", "paulownia", "rafflesia"}
    assert set(ESPECIES_RARAS) <= set(SPECIES)
    assert set(ARVORES_RARAS) == {"ginkgo", "paulownia"}
    assert len(SPECIES) == len(set(SPECIES))


@pytest.mark.parametrize("especie", ESPECIES_RARAS)
def test_every_species_builds_a_deterministic_colored_mesh_with_green_or_its_own_hue(tmp_path, especie):
    a, seg = _gerar(tmp_path, especie, 3)
    b, _ = _gerar(tmp_path, especie, 3)
    assert open(a).read() == open(b).read() and len(seg) >= 1
    linhas = _linhas(a)
    assert len(linhas) > 100 and os.path.getsize(a) < 2_000_000
    assert all(len(v) == 6 for v in linhas)  # todas levam cor de vértice
    assert len({tuple(round(float(c), 2) for c in v[3:6]) for v in linhas}) >= 3


@pytest.mark.parametrize("especie", ESPECIES_RARAS)
def test_every_species_stays_above_ground_and_inside_a_sane_box(tmp_path, especie):
    for semente in range(3):
        v = _pts(_gerar(tmp_path, especie, semente)[0])  # Y pra cima
        assert v[:, 1].min() > -0.3  # nada afunda no chão (lithops fica meio enterrado: ~ -0,1)
        assert np.hypot(v[:, 0], v[:, 2]).max() < (12.0 if especie in ARVORES_RARAS else 3.0)  # as árvores veteranas abrem a copa


def test_welwitschia_has_two_long_ground_hugging_leaves(tmp_path):
    v = _pts(_gerar(tmp_path, "welwitschia", 2)[0])
    assert np.hypot(v[:, 0], v[:, 2]).max() > 1.2  # as folhas passam de um metro
    assert v[:, 1].max() < 0.7  # e a planta toda é baixa (a pinha é o ponto mais alto)
    cores = {tuple(round(float(c), 2) for c in l[3:6]) for l in _linhas(_gerar(tmp_path, "welwitschia", 2)[0])}
    assert raras.FOLHA_WELWITSCHIA in cores and raras.PONTA_WELWITSCHIA in cores  # fita inteira + tiras desfiadas


def test_lithops_are_small_stones_and_a_third_of_clumps_flower(tmp_path):
    flor = 0
    for semente in range(24):
        v = _pts(_gerar(tmp_path, "lithops", semente)[0])
        assert v[:, 1].max() < 0.45
        partes, _ = raras.gerar_lithops(random.Random(semente))
        flor += any(len(p) == 3 and p[2] in ((0.97, 0.85, 0.2), (0.97, 0.96, 0.9)) for p in partes)
    assert 3 <= flor <= 16


def test_tacca_has_a_tall_stalk_with_dark_bracts_and_whiskers(tmp_path):
    path, seg = _gerar(tmp_path, "tacca", 4)
    v = _pts(path)
    assert 0.75 <= v[:, 1].max() <= 1.2
    cores = {tuple(round(float(c), 2) for c in l[3:6]) for l in _linhas(path)}
    assert raras.ROXO_TACCA in cores and raras.FILAMENTO_TACCA in cores
    assert len(seg) >= 4


def test_bromeliad_has_a_rosette_and_a_colored_spike(tmp_path):
    path, _ = _gerar(tmp_path, "bromelia", 5)
    v = _pts(path)
    assert np.hypot(v[:, 0], v[:, 2]).max() > 0.4  # roseta aberta
    assert 0.5 <= v[:, 1].max() <= 0.9  # a espiga sobe da taça
    cores = {tuple(round(float(c), 2) for c in l[3:6]) for l in _linhas(path)}
    assert any(c in cores for c in raras.BRACTEAS_BROMELIA)


def test_staghorn_rests_on_a_log_and_forks_its_fronds(tmp_path):
    path, _ = _gerar(tmp_path, "platycerium", 6)
    cores = {tuple(round(float(c), 2) for c in l[3:6]) for l in _linhas(path)}
    assert raras.CASCA_TRONCO in cores and raras.VERDE_PRATA in cores
    partes, _ = raras.gerar_platycerium(random.Random(6))
    frondes = [p for p in partes if len(p) == 3 and p[2] == raras.VERDE_PRATA]
    assert len(frondes) >= 3 * 3  # cada fronde: 1 haste + 2 + 4 fitas (bifurcou 2 níveis)


def test_rafflesia_is_a_huge_flat_flower_with_spots_and_buds(tmp_path):
    path, _ = _gerar(tmp_path, "rafflesia", 7)
    v = _pts(path)
    assert v[:, 1].max() < 0.5  # rente ao chão
    assert np.hypot(v[:, 0], v[:, 2]).max() > 0.5  # ~1 m de diâmetro ou mais
    cores = {tuple(round(float(c), 2) for c in l[3:6]) for l in _linhas(path)}
    assert raras.MANCHA_RAFFLESIA in cores and any(c[0] > 0.5 and c[1] < 0.2 for c in cores)


@pytest.mark.parametrize("especie", ARVORES_RARAS)
def test_trees_follow_the_requested_height_and_have_a_trunk_with_a_crown(tmp_path, especie):
    for pedida in (3.0, 9.0):
        partes, seg = raras.RARAS[especie](random.Random(5), pedida)
        assert max(s["end"][2] for s in seg) == pytest.approx(pedida, rel=1e-6)
        topo = max(s["end"][2] for s in seg)
        assert min(s["start"][2] for s in seg if s["depth"] >= 1) < topo * 0.8  # ramos nascem ao longo do tronco, não só no topo
        assert len(partes) > len(seg)  # tem folhas
    # sem altura pedida: de muda a veterana, na faixa da espécie
    lo, hi = raras.GRAMATICAS_RARAS[especie]["altura"]
    alturas = [max(s["end"][2] for s in raras.RARAS[especie](random.Random(s))[1]) for s in range(10)]
    assert all(lo - 1e-6 <= a <= hi + 1e-6 for a in alturas) and max(alturas) - min(alturas) > 2.0


def test_generate_plant_accepts_a_height_for_the_rare_trees_only(tmp_path):
    for especie in ARVORES_RARAS:
        _, seg = _gerar(tmp_path, especie, 2, altura=4.5)
        assert max(s["end"][2] for s in seg) == pytest.approx(4.5, rel=1e-6)
    _, seg = _gerar(tmp_path, "tacca", 2, altura=4.5)  # ignorada
    assert max(s["end"][2] for s in seg) < 2.0


def test_ginkgo_is_golden_in_some_trees_and_paulownia_flowers_in_some(tmp_path):
    dourado = verde = 0
    for semente in range(20):
        partes, _ = raras.gerar_ginkgo(random.Random(semente), 5.0)
        cores = [p[2] for p in partes if len(p) == 3 and p[2] != raras.CASCA_GINKGO]
        medio = np.mean(cores, axis=0)
        dourado += medio[0] > medio[1]
        verde += medio[1] > medio[0]
    assert dourado >= 2 and verde >= 2
    em_flor = 0
    for semente in range(20):
        partes, _ = raras.gerar_paulownia(random.Random(semente), 5.0)
        em_flor += any(len(p) == 3 and p[2][2] > p[2][1] + 0.1 for p in partes)  # lilás: mais azul que verde
    assert 4 <= em_flor <= 19


def test_rare_tree_meshes_stay_light_enough_to_scatter(tmp_path):
    for especie in ARVORES_RARAS:
        for semente in range(4):
            assert os.path.getsize(_gerar(tmp_path, especie, semente, altura=9.0)[0]) < 2_000_000
