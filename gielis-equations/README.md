# gielis-equations

Biblioteca com as equações de **_The Geometrical Beauty of Plants_** (Johan
Gielis, Atlantis Press, 2017) — a Superfórmula de Gielis, curvas de Lamé,
funções-R de Rvachev, curvaturas generalizadas e os modelos aplicados a
folhas de bambu e anéis de crescimento discutidos no livro.

Duas partes:

- **[`EQUATIONS.md`](EQUATIONS.md)** — catálogo de referência de todas as
  equações relevantes, organizado por capítulo, com o número de cada
  equação no livro e a correspondência com as funções do código.
- **`gielis/`** — pacote Python que implementa essas equações como funções
  utilizáveis (com NumPy/SciPy).

## Instalação

```bash
pip install -e .
pip install -r requirements.txt   # inclui matplotlib, para os exemplos
```

## Uso rápido

```python
import numpy as np
from gielis import superformula, lame

theta = np.linspace(0, 2 * np.pi, 1000)

# A Superfórmula (Eq. 5.8) — ex. um pentágono suavizado
rho = superformula.superformula(theta, m=5, n1=8, n2=8, n3=8)
x, y = superformula.to_cartesian(theta, rho)

# Uma superelipse de Lamé (Eq. 4.1 / 5.1)
rho_lame = lame.lame_polar_radius(theta, A=2.0, B=1.0, n=3.0)
```

Para uma galeria de exemplos com gráficos (2D e 3D), veja
[`examples/gallery.py`](examples/gallery.py):

```bash
python examples/gallery.py
```

As figuras são salvas em `examples/output/`.

## Módulos

| Módulo | Conteúdo | Equações do livro |
|---|---|---|
| `gielis.lame` | Curvas de Lamé, cônicas generalizadas, seno/cosseno de Lamé | 4.1-4.3, 5.1-5.4 |
| `gielis.superformula` | A Superfórmula e a Transformação de Gielis | 5.7-5.9, 5.12, 6.2-6.3, 9.20-9.21 |
| `gielis.shape_metrics` | Área, momento polar de inércia, perímetro | 5.13-5.15 |
| `gielis.surfaces` | Superelipsoides e superfícies de Gielis 3D | 5.16-5.20 |
| `gielis.series` | Somas de supershapes ("k-type"), série super-Fourier | 6.4-6.5 |
| `gielis.curves` | Cardioide, rosáceas de Grandi, lemniscata, espirais, ângulo áureo | 5.5-5.6, 7.20-7.21, Cap. 5/6 |
| `gielis.rfunctions` | Funções-R de Rvachev (união/interseção com diferenciabilidade) | 6.6-6.14 |
| `gielis.curvature` | Frenet-Serret, curvaturas de Casorati/Willmore, curvatura de Lamé/Gielis, métricas de curvatura constante | 7.12-7.15, 9.1-9.19, 11.1 |
| `gielis.chebyshev` | Superfórmula via polinômios de Chebyshev | 7.16-7.18, 7.22 |
| `gielis.models` | Modelo de folhas de bambu e de anéis de crescimento | 10.1-10.2 |
| `gielis.plants` | Geração procedural de malhas 3D de plantas (RPG) — não são equações do livro, ver abaixo | — |

Ver [`EQUATIONS.md`](EQUATIONS.md) para a tabela completa e o texto de cada
equação.

## `gielis.plants` — plantas em malha 3D

Aplicação construída em cima da biblioteca (não são equações do livro):
gera malhas 3D (`.obj`) de plantas para uso em jogos, combinando um
esqueleto de galhos procedural com seção transversal em curva de Lamé
(Eq. 4.1/5.1 — "bambu quadrado" quando `n<2`) e, na flor, uma silhueta
pela Superfórmula (Eq. 5.8).

```python
import random
from gielis.plants import SPECIES, generate_plant

print(len(SPECIES), SPECIES)  # 42 espécies
path, skeleton = generate_plant(random.Random(42), "arvore")
```

São 42 espécies: ramificadas (`arvore`, `arbusto`, `espinheiro`, `bambu`, `videira`),
de geometria própria (`cogumelo`, `samambaia`, `cacto_coluna`, `cacto_barril`, `agave`,
`palmeira`, `folha_larga`, `cipreste`, `topiaria`), seis **exóticas** ornamentais (`baoba`,
`samambaia_arborea`, `cica`, `nepentes`, `vitoria_regia` e `flor_cadaver`, em
`gielis.plants.exoticas`: as três primeiras são árvores e aceitam uma `altura` do tronco, e
as coloridas levam cor de vértice), oito **raras** (`welwitschia`, `lithops`, `tacca`,
`bromelia`, `platycerium`, `ginkgo`, `paulownia` e `rafflesia`, em `gielis.plants.raras`: todas
levam cor de vértice; `ginkgo` e `paulownia` são árvores por L-system, com folhas em leque e
cachos de flores próprios, e aceitam `altura`) e nove **flores**
(`flor`, `rosa`, `dalia`, `margarida`, `girassol`, `tulipa`, `lavanda`, `nenufar`,
`orquidea`, em `gielis.plants.flowers`). Cada anel de pétalas vem da Superfórmula
(Eq. 5.8), com a borda elevada em taça e empilhado em camadas (rosa e dália têm
várias, margarida duas); cada flor sorteia uma cor da paleta da espécie e o `.obj`
sai com **cor de vértice** (`v x y z r g b`: haste e folhas verdes, corola e miolo
coloridos), que o Godot importa e usa com `vertex_color_use_as_albedo`. Espécies sem
cor continuam com o `.obj` de sempre. As 14 **criaturas** do bestiário de `ynn.creatures` têm modelo 3D em `gielis.criaturas`
(`gerar_criatura(rng, chave, out_path)`): bando de pássaros, mariposas, luvas, cervo de galhos,
algo sob a grama, gato sem rosto, estátua, topiária, xadrez, podadeira mecânica, serva de
porcelana, jarro carnívoro, esqueleto vegetal e noiva de espinhos, todas com cor de vértice.
As ferragens e parapeitos (grades art nouveau, a filigrana de ferro que preenche o arco das portas das estufas, balaustradas de pedra com jarros, corrimãos
rústicos, em versão inteira ou em ruína, com musgo) ficam em `gielis.ferragens`. As árvores
`arvore`, `arbusto`, `espinheiro`, `bambu` e `videira` usam uma recursão estocástica
(`skeleton.py`); outras cinco são **L-systems** (`gielis.plants.lsystem`): `carvalho`,
`salgueiro`, `pinheiro`, `araucaria` e `dracena_dragao`. Cada uma tem uma gramática
estocástica (símbolos `F + - & ^ / [ ] ! '` e brotos `A`/`B` reescritos com pesos), lida
por uma tartaruga 3D com tropismo (pra baixo no salgueiro, pra cima na dracena) que
gera o mesmo esqueleto das demais; a altura vem de uma distribuição de muda a veterana
(carvalho de 7 a 22 m, pinheiro de 8 a 28 m, araucária de 8 a 30 m...), com o peso da
malha limitado.

```bash
python examples/rpg_plant.py                # árvore única (exemplo original)
python examples/plant_species_gallery.py     # um .obj de cada espécie
```

As malhas são salvas em `examples/output/`.

## Testes

```bash
pytest tests/
```

Os testes conferem identidades matemáticas conhecidas das equações (ex.:
`(ncos θ)ⁿ + (nsin θ)ⁿ = 1`; a Superfórmula reduz a um círculo para
`n1=n2=n3=2` independente de `m`; a área de um círculo unitário é `π`).

## Notas sobre a fonte

As equações foram extraídas do PDF do livro (extração de texto via
`pdftotext`) e conferidas contra a literatura matemática padrão sobre os
mesmos tópicos (curvas de Lamé, funções-R de Rvachev, polinômios de
Chebyshev) sempre que a extração corrompeu sobrescritos/frações. Duas
equações (6.1, com funções elípticas de Jacobi; 7.19, relação
Fibonacci/Lucas-Chebyshev) não foram implementadas por não ter sido
possível reconstruí-las com confiança suficiente a partir do texto extraído
— ver as notas com ⚠ em `EQUATIONS.md`.
