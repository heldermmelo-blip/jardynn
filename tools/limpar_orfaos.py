"""Acha (e, se pedido, apaga) as malhas órfãs do projeto Godot.

Cada vez que um nível é regenerado, os `.obj` de antes que o JSON novo não
referencia mais ficam na pasta de plantas, junto dos `.obj.import` que o Godot
criou pra eles. Este script lê o(s) JSON(s) do nível, junta todo `.obj` citado
(em qualquer campo, em qualquer profundidade) e trata como órfão o que está na
pasta de plantas e não é citado.

Por padrão só LISTA (não apaga nada). Com `--apagar`, remove os órfãos: os
arquivos versionados saem com `git rm` (ficam como remoção pendente no git, e dá
pra desfazer com `git restore`); os não versionados são apagados do disco.

Uso (da raiz do repositório):
    python tools/limpar_orfaos.py                # só mostra o que sobraria
    python tools/limpar_orfaos.py --apagar       # apaga os órfãos
    python tools/limpar_orfaos.py --json outro.json --plantas outra/pasta
"""

import argparse
import json
import os
import subprocess
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
JSONS_PADRAO = [os.path.join(RAIZ, "jardynn-game", "assets", "data")]
PLANTAS_PADRAO = os.path.join(RAIZ, "jardynn-game", "assets", "plants")


def _jsons_em(caminhos):
    """Lista os arquivos .json dados, ou os que estão dentro das pastas dadas."""
    achados = []
    for c in caminhos:
        if os.path.isdir(c):
            achados += sorted(os.path.join(c, f) for f in os.listdir(c) if f.endswith(".json"))
        elif os.path.isfile(c):
            achados.append(c)
    return achados


def objs_referenciados(arquivos_json):
    """Conjunto dos nomes de arquivo `.obj` citados nos JSONs (só o nome, sem pasta,
    com `/` ou `\\` no caminho)."""
    citados = set()

    def percorre(o):
        if isinstance(o, dict):
            for v in o.values():
                percorre(v)
        elif isinstance(o, list):
            for v in o:
                percorre(v)
        elif isinstance(o, str) and o.lower().endswith(".obj"):
            citados.add(o.replace("\\", "/").rsplit("/", 1)[-1])

    for caminho in arquivos_json:
        with open(caminho, encoding="utf-8") as f:
            percorre(json.load(f))
    return citados


def achar_orfaos(pasta_plantas, citados):
    """Arquivos da `pasta_plantas` (cada `.obj` e o seu `.obj.import`) cujo `.obj` não é
    citado. Devolve a lista de caminhos."""
    orfaos = []
    for nome in sorted(os.listdir(pasta_plantas)):
        base = nome[: -len(".import")] if nome.endswith(".obj.import") else nome
        if base.endswith(".obj") and base not in citados:
            orfaos.append(os.path.join(pasta_plantas, nome))
    return orfaos


def _versionado(caminho):
    """True se o arquivo está no índice do git."""
    r = subprocess.run(["git", "ls-files", "--error-unmatch", caminho], cwd=RAIZ, capture_output=True)
    return r.returncode == 0


def apagar(orfaos):
    """Remove os órfãos: `git rm` nos versionados (numa chamada só, com lista), `os.remove`
    nos demais. Devolve `(removidos_do_git, removidos_do_disco)`."""
    versionados = [o for o in orfaos if _versionado(o)]
    soltos = [o for o in orfaos if o not in versionados]
    if versionados:
        lista = os.path.join(RAIZ, ".orfaos_para_remover.tmp")
        with open(lista, "w", encoding="utf-8") as f:
            f.write("\n".join(os.path.relpath(v, RAIZ).replace("\\", "/") for v in versionados))
        try:
            subprocess.run(["git", "rm", "-q", "--pathspec-from-file", lista], cwd=RAIZ, check=True)
        finally:
            os.remove(lista)
    for s in soltos:
        os.remove(s)
    return len(versionados), len(soltos)


def main(argv=None):
    """Linha de comando: lista os órfãos e, com `--apagar`, os remove."""
    ap = argparse.ArgumentParser(description="Lista ou apaga as malhas .obj que nenhum JSON de nível usa mais.")
    ap.add_argument("--json", nargs="*", default=JSONS_PADRAO, help="JSONs (ou pastas com JSONs) dos níveis a manter")
    ap.add_argument("--plantas", default=PLANTAS_PADRAO, help="pasta das malhas")
    ap.add_argument("--apagar", action="store_true", help="apaga de verdade (sem isso, só lista)")
    args = ap.parse_args(argv)

    arquivos = _jsons_em(args.json)
    if not arquivos:
        print("nenhum JSON de nível encontrado: nada a fazer (apagar tudo seria um erro)")
        return 1
    citados = objs_referenciados(arquivos)
    if not citados:
        print("os JSONs não citam nenhum .obj: recuso apagar")
        return 1
    ausentes = sorted(n for n in citados if not os.path.exists(os.path.join(args.plantas, n)))
    if ausentes:
        print(f"aviso: {len(ausentes)} .obj citados não existem na pasta (ex.: {ausentes[0]})")

    orfaos = achar_orfaos(args.plantas, citados)
    tamanho = sum(os.path.getsize(o) for o in orfaos)
    print(f"{len(citados)} malhas em uso; {len(orfaos)} arquivos órfãos ({tamanho / 1e6:.1f} MB)")
    for o in orfaos[:10]:
        print("  ", os.path.basename(o))
    if len(orfaos) > 10:
        print(f"   ... e mais {len(orfaos) - 10}")
    if not args.apagar:
        print("(só listei; rode com --apagar para remover)")
        return 0
    n_git, n_disco = apagar(orfaos)
    print(f"removidos: {n_git} pelo git (desfaça com `git restore`), {n_disco} do disco")
    return 0


if __name__ == "__main__":
    sys.exit(main())
