import os
import random

from gielis.criaturas import CRIATURAS
from ynn import generator
from ynn.creatures import CREATURES, instantiate_creature


def _criaturas(o):
    """Todas as fichas de criatura (dicts com `chave`) dentro de um nível."""
    achadas = []
    if isinstance(o, dict):
        if isinstance(o.get("criatura"), dict):
            achadas.append(o["criatura"])
        for v in o.values():
            achadas += _criaturas(v)
    elif isinstance(o, list):
        for v in o:
            achadas += _criaturas(v)
    return achadas


def test_every_creature_of_the_bestiary_has_a_3d_model():
    assert set(CRIATURAS) == set(CREATURES)


def test_an_instantiated_creature_remembers_its_key_and_keeps_the_template_untouched():
    c = instantiate_creature(random.Random(1), "gato_sem_rosto")
    assert c["chave"] == "gato_sem_rosto" and c["pontos_de_vida"] >= 1
    assert "chave" not in CREATURES["gato_sem_rosto"] and "pontos_de_vida" not in CREATURES["gato_sem_rosto"]


def test_a_generated_level_gives_a_mesh_file_to_each_creature(tmp_path):
    vistas = set()
    total = 0
    for seed in range(1, 40):
        pasta = tmp_path / f"s{seed}"
        nivel = generator.generate_nivel(random.Random(seed), profundidade_max=4, max_nos=14, plant_output_dir=str(pasta))
        criaturas = _criaturas(nivel)
        caminhos = [c["malha_obj"] for c in criaturas]
        assert len(set(caminhos)) == len(caminhos)  # um arquivo por criatura, sem repetir nome
        for c in criaturas:
            assert c["malha_obj"].endswith(f"_{c['chave']}.obj") and os.path.exists(c["malha_obj"])
            vistas.add(c["chave"])
        total += len(criaturas)
        if total >= 8 and len(vistas) >= 4:
            break
    assert total >= 8 and len(vistas) >= 4  # o gerador de fato sorteia criaturas de vários tipos
