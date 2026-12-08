"""Testes da ferramenta `tools/limpar_orfaos.py` (acha malhas .obj que nenhum nível usa)."""

import importlib.util
import json
import os

import pytest

CAMINHO = os.path.join(os.path.dirname(__file__), "..", "..", "tools", "limpar_orfaos.py")
spec = importlib.util.spec_from_file_location("limpar_orfaos", CAMINHO)
limpar = importlib.util.module_from_spec(spec)
spec.loader.exec_module(limpar)


def _projeto(tmp_path):
    plantas = tmp_path / "plants"
    plantas.mkdir()
    for nome in ("a.obj", "b.obj", "c.obj", "d_vidro.obj"):
        (plantas / nome).write_text("o mesh\n")
        (plantas / f"{nome}.import").write_text("[remap]\n")
    nivel = {
        "layout": {"plots": [{"obj": "C:\\Users\\x\\saida\\a.obj", "malhas": {"vidro": "/tmp/d_vidro.obj"}}]},
        "areas": [{"plantas_obj": ["relativo/b.obj"], "outro": ["nao_e_obj.txt"]}],
    }
    (tmp_path / "nivel.json").write_text(json.dumps(nivel))
    return plantas, tmp_path / "nivel.json"


def test_collects_every_obj_in_any_field_with_any_slash(tmp_path):
    _, nivel = _projeto(tmp_path)
    assert limpar.objs_referenciados([str(nivel)]) == {"a.obj", "b.obj", "d_vidro.obj"}


def test_orphans_are_the_unused_obj_and_their_import_files(tmp_path):
    plantas, nivel = _projeto(tmp_path)
    orfaos = limpar.achar_orfaos(str(plantas), limpar.objs_referenciados([str(nivel)]))
    assert [os.path.basename(o) for o in orfaos] == ["c.obj", "c.obj.import"]


def test_dry_run_deletes_nothing_and_apagar_removes_untracked_orphans(tmp_path, capsys):
    plantas, nivel = _projeto(tmp_path)
    assert limpar.main(["--json", str(nivel), "--plantas", str(plantas)]) == 0
    assert (plantas / "c.obj").exists() and "só listei" in capsys.readouterr().out
    assert limpar.main(["--json", str(nivel), "--plantas", str(plantas), "--apagar"]) == 0
    assert not (plantas / "c.obj").exists() and not (plantas / "c.obj.import").exists()
    assert (plantas / "a.obj").exists() and (plantas / "d_vidro.obj.import").exists()


def test_refuses_to_delete_when_no_level_json_or_when_it_cites_no_mesh(tmp_path):
    plantas, _ = _projeto(tmp_path)
    assert limpar.main(["--json", str(tmp_path / "nao_existe.json"), "--plantas", str(plantas), "--apagar"]) == 1
    vazio = tmp_path / "vazio.json"
    vazio.write_text("{}")
    assert limpar.main(["--json", str(vazio), "--plantas", str(plantas), "--apagar"]) == 1
    assert (plantas / "c.obj").exists()  # nada foi apagado
