import os
import random

import numpy as np
import pytest

from gielis import criaturas
from gielis.criaturas import CRIATURAS, gerar_criatura


def _linhas(path):
    return [line.split()[1:] for line in open(path) if line.startswith("v ")]


def _pts(path):
    return np.array([[float(c) for c in v[:3]] for v in _linhas(path)])


@pytest.mark.parametrize("chave", sorted(CRIATURAS))
def test_every_creature_builds_a_deterministic_colored_mesh_standing_on_the_ground(tmp_path, chave):
    a, seg = gerar_criatura(random.Random(4), chave, os.path.join(tmp_path, f"{chave}_a.obj"))
    b, _ = gerar_criatura(random.Random(4), chave, os.path.join(tmp_path, f"{chave}_b.obj"))
    assert open(a).read() == open(b).read() and len(seg) == 1
    linhas = _linhas(a)
    assert 150 < len(linhas) < 12000 and os.path.getsize(a) < 600_000
    assert all(len(v) == 6 for v in linhas)  # cor de vértice em todos
    assert len({tuple(round(float(c), 2) for c in v[3:6]) for v in linhas}) >= 2
    v = _pts(a)  # Y pra cima
    if chave == "mariposas_gigantes":
        assert v[:, 1].min() > 0.5  # as mariposas pairam
    else:
        assert -0.45 < v[:, 1].min() < 0.35  # pés (ou o chão) perto de y = 0; só o "algo" afunda no chão
    assert 0.25 < v[:, 1].max() < 3.2
    assert np.isfinite(v).all()


@pytest.mark.parametrize("chave", sorted(CRIATURAS))
def test_creatures_vary_with_the_seed_only_where_they_should(tmp_path, chave):
    a = open(gerar_criatura(random.Random(1), chave, os.path.join(tmp_path, "a.obj"))[0]).read()
    b = open(gerar_criatura(random.Random(2), chave, os.path.join(tmp_path, "b.obj"))[0]).read()
    fixas = {"gato_sem_rosto", "luvas_animadas"}  # modelos sem sorteio: duas sementes dão a mesma malha
    if chave not in fixas:
        assert a != b


def test_groups_spread_around_the_origin_and_single_creatures_are_compact(tmp_path):
    raio = lambda chave: np.hypot(*(_pts(gerar_criatura(random.Random(5), chave, os.path.join(tmp_path, chave + ".obj"))[0])[:, [0, 2]].T)).max()
    assert raio("passaros_brancos") > 0.8 and raio("mariposas_gigantes") > 0.5  # bandos
    assert raio("estatua_errante") < 1.0 and raio("serva_de_porcelana") < 1.2 and raio("gato_sem_rosto") < 0.8


def test_unknown_creature_is_refused(tmp_path):
    with pytest.raises(ValueError):
        gerar_criatura(random.Random(1), "dragao", os.path.join(tmp_path, "x.obj"))


def test_species_specific_shapes(tmp_path):
    # a estátua é alta e clara; o gato é preto; o jarro é verde e vermelho; a porcelana é branca e azul
    def cores(chave):
        return {tuple(round(float(c), 2) for c in v[3:6]) for v in _linhas(gerar_criatura(random.Random(6), chave, os.path.join(tmp_path, chave + ".obj"))[0])}

    assert criaturas.MARMORE in cores("estatua_errante")
    assert criaturas.PELO_GATO in cores("gato_sem_rosto")
    assert {criaturas.JARRO_VERDE, criaturas.JARRO_VERMELHO} <= cores("jarro_carnivoro")
    assert {criaturas.PORCELANA, criaturas.AZUL_PORCELANA} <= cores("serva_de_porcelana")
    altura = lambda chave: _pts(gerar_criatura(random.Random(6), chave, os.path.join(tmp_path, chave + "h.obj"))[0])[:, 1].max()
    assert altura("cervo_de_galhos") > 2.0 > altura("gato_sem_rosto")  # o cervo, com a galhada, passa de 2 m
    assert altura("noiva_de_espinhos") > 1.9 and altura("esqueleto_vegetal") > 1.6
