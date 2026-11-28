# second-saddest-song

Uma análise do catálogo do Linkin Park que ranqueia todas as Songs por Sadness
e elege a **Second Saddest Song**: a Song na posição #2 do Ranking.

A #1 não é excluída à mão. Ela sai do próprio Ranking, e a resposta oficial é
quem fica logo atrás. O objetivo é chegar a essa resposta com critério explícito
e auditável, e não por achismo.

## Sumário

- [Conceitos](#conceitos)
- [Como funciona](#como-funciona)
- [Fontes de dados](#fontes-de-dados)
- [Arquitetura](#arquitetura)
- [Instalação e uso](#instalação-e-uso)
- [Dados locais e privacidade](#dados-locais-e-privacidade)
- [Testes](#testes)
- [Estado atual](#estado-atual)
- [Documentação relacionada](#documentação-relacionada)

## Conceitos

O vocabulário do projeto está definido em [`GLOSSARY.md`](GLOSSARY.md) e é usado
igual no código, nos testes e nas issues. Os termos principais:

| Termo | Significado |
|---|---|
| **Track** | Uma gravação específica publicada no Spotify. Várias Tracks podem corresponder à mesma Song. |
| **Song** | Uma composição original e finalizada do Linkin Park, contada uma vez só, não importa quantas versões existam. |
| **Catalogue** | O conjunto de todas as Songs elegíveis, das duas Eras. |
| **Canonical Track** | A Track que representa uma Song: a do lançamento de estúdio original mais antigo. |
| **Era** | A fase da banda definida por quem canta (Chester Bennington ou Emily Armstrong), não pelo ano de lançamento. |
| **Sadness** | Melancolia, luto e desesperança. Raiva **não** é Sadness, mesmo sendo negativa. |
| **Musical Signal** | A parte do score que vem de como a Song soa (valence e energy). |
| **Lyrical Signal** | A parte do score que vem de quanto a letra expressa Sadness. |
| **Sadness Score** | O número que combina o Musical Signal e o Lyrical Signal. |
| **Partial Score** | Um Sadness Score calculado com um só dos sinais, por falta de dados do outro. |
| **Override** | Uma correção manual, com motivo registrado, que prevalece sobre as regras automáticas. |
| **Ranking** | As Songs com vocal cantado, ordenadas da mais triste para a menos triste. |

## Como funciona

O pipeline completo, descrito na spec ([#1](https://github.com/gean-costa/second-saddest-song/issues/1)):

1. **Coleta do catálogo.** A Spotify Web API fornece os álbuns do artista, as
   Tracks de cada um, o ISRC, as datas, o tipo de álbum e os artistas.
2. **Montagem do Catalogue.** As Tracks viram Songs únicas, cada uma com a sua
   Canonical Track. Ficam de fora:
   - versões ao vivo, remixes (incluindo *Reanimation*), demos e LPU;
   - versões a cappella e instrumentais de Songs que já existem;
   - *Collision Course* e faixas em que Linkin Park não é o artista principal;
   - instrumentais, intros e interlúdios. As intros e os interlúdios saem pelo
     título ("From Zero (Intro)"), e as instrumentais, pela falta de letra.

   As inéditas de estúdio lançadas depois ("Lost", "Friendly Fire") continuam.
   Toda exclusão aparece no relatório com o motivo.

   Como as regras funcionam:
   - **Agrupamento em Songs:** Tracks com o mesmo título normalizado ou o mesmo
     ISRC são uma Song só. O título normalizado ignora sufixos de edição, como
     "Remastered", "2007 Remaster", "Deluxe" e "Bonus Track", e participações,
     como "(feat. Kiiara)".
   - **Exclusão herdada:** uma Track com o mesmo ISRC de uma Track excluída
     como ao vivo, remix ou demo é a mesma gravação, então herda a exclusão. É o
     caso dos remixes do *Reanimation* reeditados no *Hybrid Theory (20th
     Anniversary Edition)*. Os motivos que dizem respeito só ao lançamento (outro
     artista principal, *Collision Course*) não passam adiante. Por isso, uma
     música que também saiu numa trilha sonora continua no Catalogue.
   - **Canonical Track:** a de data mais antiga. Se alguma Track do grupo tem
     data vaga (só o ano ou o mês), as datas são comparadas nessa precisão: o
     *Hybrid Theory*, com data `2000`, empata com um single de `2000-10-24`.
     No empate, o álbum vence o single.
   - **Era:** a primeira gravação com Emily Armstrong, "The Emptiness Machine",
     saiu em 05/09/2024, e todas as inéditas da época do Chester saíram antes
     disso. Por isso, a data da Canonical Track separa as Eras. Uma inédita do
     Chester lançada depois dessa data cairia na Era da Emily; casos assim se
     resolvem por Override.
3. **Musical Signal**: a média de `(1 − valence)` e `(1 − energy)`. Uma Song
   triste tem valence baixa **e** energy baixa, enquanto uma Song raivosa tem
   valence baixa e energy alta. Os atributos são os da Canonical Track,
   buscados na ReccoBeats pelo ID do Spotify e, se não houver, pelo ISRC.
4. **Lyrical Signal**: a letra é dividida em estrofes, com as repetições
   mantidas. Cada estrofe é classificada por um modelo de emoção local, e o
   resultado é a média da probabilidade de *sadness* ponderada pelo tamanho de
   cada estrofe (em palavras).
   - Uma estrofe com mais de 200 palavras é subdividida antes da classificação,
     para caber no limite de 512 tokens do modelo.
   - A letra é a da Canonical Track. A busca na LRCLIB é feita em três
     tentativas, da mais exata para a mais solta: com álbum e duração, só com
     duração e só com título e artista.
   - Uma Song que a LRCLIB marca como instrumental, ou cuja "letra" é só o
     aviso `Instrumental` (caso de "Session"), sai do Ranking com o motivo
     "instrumental". Uma Song cuja letra não foi encontrada fica, só sem
     Lyrical Signal.
5. **Sadness Score**: `w · Musical Signal + (1 − w) · Lyrical Signal`, com
   `w = 0,5` por padrão (`MUSICAL_WEIGHT` em `config.py`). Quando só um dos
   sinais existe, o score é esse sinal e a Song recebe a marca de Partial Score.
   Uma Song sem nenhum dos dois sai do Ranking com o motivo registrado. O
   desempate é determinístico: primeiro o score, depois o título. A Second
   Saddest Song é a Song na posição #2.
6. **Relatório.** O `report.md` traz:
   - o Ranking completo e a Second Saddest Song;
   - uma análise de sensibilidade aos pesos (50/50, 30/70 e 70/30);
   - a comparação com a [lista de referência](#lista-de-referência).

### Overrides

As regras automáticas erram em alguns casos, como intros e instrumentais sem
marcador no título ("Foreword", "Wake"). O arquivo
[`overrides.toml`](overrides.toml), versionado, guarda as correções manuais.
Cada uma identifica a Song pelo título (comparado já normalizado) ou por um ID
de Track, tem uma ação e um motivo obrigatório:

| Ação | Efeito |
|---|---|
| `include` | Traz de volta uma Track que as regras excluíram. |
| `exclude` | Tira a Song do Catalogue. |
| `instrumental` | Tira a Song do Ranking como instrumental, mesmo que ela tenha letra. |

Os Overrides prevalecem sobre as regras automáticas. O `report.md` lista cada
Override aplicado com o motivo, e também os que não corresponderam a nenhuma
Song (provável erro de digitação). Um arquivo inválido (ação desconhecida, sem
`reason`) faz o comando falhar com uma mensagem que aponta a entrada errada.

### Lista de referência

O arquivo [`reference_list.toml`](reference_list.toml) traz Songs que se espera
que fiquem no topo do Ranking (tristes) e no fundo (não tristes). Ele foi
fixado **antes** de qualquer execução com dados reais, para servir de checagem
independente do Ranking. Ele não pode ser ajustado depois que o resultado é visto.

O relatório mostra a posição de cada Song da lista no Ranking 50/50 e destaca as
que contrariam a expectativa: tristes fora do top 10 e não tristes dentro dele.
Uma Song da lista que não está no Ranking aparece com o motivo (a exclusão, ou
"não encontrada no Catalogue").

### Sensibilidade aos pesos

O relatório roda o Ranking também com os pesos 30/70 e 70/30 (Musical/Lyrical),
mostra a Second Saddest Song em cada caso e diz se a resposta é estável, isto é,
se a mesma Song é a #2 nos três.

## Fontes de dados

Desde 27/11/2024, o Spotify não fornece mais `valence` e `energy` para apps novos.
Por isso, ele é usado **só para o catálogo**, e os sinais de tristeza vêm de fora
(ver [ADR 0001](docs/adr/0001-spotify-only-for-catalogue.md)).

| Fonte | Uso | Reserva |
|---|---|---|
| Spotify Web API (Client Credentials) | Catálogo: álbuns, Tracks, ISRC, datas, artistas | — |
| ReccoBeats | `valence` e `energy` | Dataset do Kaggle anterior a nov/2024 |
| LRCLIB | Letras | Genius |
| `j-hartmann/emotion-english-distilroberta-base` | Probabilidade de *sadness* por estrofe (local, CPU) | — |

## Arquitetura

```
src/second_saddest_song/
├── cli.py       # comandos: fetch, report, run
├── config.py    # artista, caminhos locais, credenciais do .env
├── retry.py     # retry comum aos coletores: Retry-After, espera crescente
├── spotify.py   # coleta no Spotify: autenticação, paginação
├── reccobeats.py # coleta de valence e energy na ReccoBeats, por ID ou ISRC
├── kaggle.py    # reserva do Musical Signal: dataset do Kaggle (CSV local)
├── lrclib.py    # coleta das letras na LRCLIB (só no SQLite local)
├── genius.py    # reserva do Lyrical Signal: letras do Genius (só no SQLite local)
├── emotion.py   # classificador de emoção real (modelo local, em CPU)
├── signals.py   # sinais de tristeza de cada Song (Musical e Lyrical Signal)
├── scoring.py   # Sadness Score, Partial Score e a ordem do Ranking
├── checks.py    # sensibilidade aos pesos e comparação com a lista de referência
├── reference.py # leitura do reference_list.toml
├── store.py     # SQLite com as respostas brutas e o loader do snapshot
├── model.py     # tipos do domínio: Track, Song, Era, Exclusion, Snapshot
├── catalogue.py # regras do Catalogue: exclusões, agrupamento, Canonical Track, Era, Overrides
├── overrides_file.py # leitura e validação do overrides.toml
├── ranking.py   # núcleo: build_ranking(snapshot, classifier, overrides, weights)
└── report.py    # gera o report.md a partir do Ranking
```

O fluxo vai de uma ponta à outra assim:

```
Spotify API ────┐
ReccoBeats API ─┤
Kaggle (CSV) ───┼─fetch─▶ SQLite (respostas brutas) ──load_snapshot──▶ Snapshot
LRCLIB API ─────┤
Genius API ─────┘
                                                                       │
                                                                 build_ranking
                                                                       │
                                                                       ▼
                                                    Ranking ──render──▶ report.md
```

Decisões que orientam o código:

- **As respostas brutas são a fonte da verdade.** Cada coletor grava a resposta
  da API sem tratamento, indexada pelo recurso de origem. Não há tabelas de
  resultado: o Ranking é sempre recalculado a partir do snapshot. Assim, dá
  para mudar as regras e recalcular sem chamar as APIs de novo.
- **A coleta é idempotente.** Uma segunda execução não chama a rede para o que
  já está guardado. A coleta respeita `Retry-After` e tenta de novo com espera
  crescente quando recebe 429, erros 5xx ou falhas de conexão.
- **O núcleo é puro.** `build_ranking` recebe tudo por parâmetro (snapshot,
  classificador de estrofes, Overrides e peso) e não faz I/O. É o único seam
  testado do projeto.

## Instalação e uso

Pré-requisitos: [uv](https://docs.astral.sh/uv/). Ele instala o Python 3.12 se
for preciso.

```sh
uv sync
cp .env.example .env
```

Preencha o `.env` com as credenciais de um app do Spotify, seguindo o passo a
passo em [`docs/spotify-setup.md`](docs/spotify-setup.md). As fontes de reserva
(Kaggle e Genius) são opcionais e têm o seu próprio passo a passo em
[`docs/fontes-de-reserva.md`](docs/fontes-de-reserva.md). Depois:

```sh
uv run sss run   # coleta no Spotify e gera o report.md
```

| Comando | O que faz |
|---|---|
| `uv run sss fetch` | Coleta no Spotify, na ReccoBeats, no Kaggle, na LRCLIB e no Genius só o que ainda não está no SQLite, e baixa o modelo de emoção para o cache local. As reservas (Kaggle e Genius) são puladas se não estiverem configuradas. |
| `uv run sss fetch --refresh` | Busca tudo de novo, em todas as fontes. |
| `uv run sss fetch --refresh lrclib` | Busca de novo só a fonte indicada (`spotify`, `reccobeats`, `kaggle`, `lrclib` ou `genius`). |
| `uv run sss report` | Gera o `report.md` só a partir do SQLite, sem rede. |
| `uv run sss run` | Faz `fetch` e depois `report`. |

A primeira coleta faz uma requisição por Track no Spotify e até três por Song
na LRCLIB, e baixa o modelo de emoção (cerca de 330 MB). Ela leva alguns minutos;
as seguintes são instantâneas. O `report` classifica as estrofes em CPU, sem
rede, usando o modelo do cache local.

## Dados locais e privacidade

- As credenciais (`.env`) e o banco SQLite (`data/`) ficam fora do git.
- As letras têm direitos autorais. Elas ficam só no SQLite local e nunca entram
  no repositório nem no `report.md`.

## Testes

```sh
uv run pytest
```

Todos os testes passam por `build_ranking`, com um snapshot montado em memória,
um classificador falso e determinístico e Overrides em memória. Nenhum teste usa
rede, SQLite real ou o modelo real. Os testes verificam o comportamento visível no
Ranking (posições, scores, exclusões), não funções internas, para que o núcleo
possa ser refatorado sem quebrá-los.

A coleta, o Store, o relatório e a CLI não têm testes dedicados. Como os dados
brutos ficam guardados e o relatório mostra cobertura e fontes, os problemas
nessas partes aparecem na primeira execução.

## Estado atual

O projeto é construído em fatias verticais, uma issue por fatia:

| Issue | Fatia | Estado |
|---|---|---|
| [#2](https://github.com/gean-costa/second-saddest-song/issues/2) | Esqueleto: catálogo do Spotify até o `report.md` | ✅ |
| [#3](https://github.com/gean-costa/second-saddest-song/issues/3) | Regras do Catalogue: deduplicação, Canonical Track, exclusões, Era | ✅ |
| [#4](https://github.com/gean-costa/second-saddest-song/issues/4) | Musical Signal via ReccoBeats | ✅ |
| [#5](https://github.com/gean-costa/second-saddest-song/issues/5) | Lyrical Signal via LRCLIB e modelo de emoção | ✅ |
| [#6](https://github.com/gean-costa/second-saddest-song/issues/6) | Sadness Score, Partial Score e a Second Saddest Song | ✅ |
| [#7](https://github.com/gean-costa/second-saddest-song/issues/7) | Fontes de reserva: Kaggle e Genius | ✅ |
| [#8](https://github.com/gean-costa/second-saddest-song/issues/8) | Overrides: correções manuais com motivo | ✅ |
| [#9](https://github.com/gean-costa/second-saddest-song/issues/9) | Sensibilidade aos pesos e comparação com a lista de referência | ✅ |

O pipeline está completo. O `report.md` declara a Second Saddest Song, mostra
se ela muda com os pesos 30/70 e 70/30, compara o Ranking com a lista de
referência e mostra o Ranking completo:
posição, Era, Musical Signal, Lyrical Signal, Sadness Score e marca de Partial
Score de cada Song, com as fontes, além da cobertura dos dois sinais por Era,
das exclusões com o motivo e dos Overrides aplicados ou sem correspondência. O
mesmo SQLite gera sempre o mesmo `report.md`.

## Documentação relacionada

- [`GLOSSARY.md`](GLOSSARY.md): definições do vocabulário do domínio.
- [`docs/adr/`](docs/adr/): registros de decisões de arquitetura.
- [`docs/spotify-setup.md`](docs/spotify-setup.md): como criar o app do Spotify e preencher o `.env`.
- [`docs/fontes-de-reserva.md`](docs/fontes-de-reserva.md): como baixar o dataset do Kaggle e criar o token do Genius.
- [Issue #1](https://github.com/gean-costa/second-saddest-song/issues/1): a spec completa.
