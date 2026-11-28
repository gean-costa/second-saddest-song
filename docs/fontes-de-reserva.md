# Passo a passo: fontes de reserva (Kaggle e Genius)

As duas fontes são **opcionais**. Elas só preenchem lacunas: a ReccoBeats e a
LRCLIB vêm primeiro, e uma Song com dado nas duas fontes usa sempre a principal.
Sem estes passos, `uv run sss fetch` avisa que a reserva foi pulada e segue.

Antes de começar, veja no `report.md` a seção **Cobertura**. Se as colunas
"antes" já estiverem em 100%, as reservas não mudam nada.

## Kaggle: reserva do Musical Signal

O dataset é o [Spotify 1.2M+ Songs](https://www.kaggle.com/datasets/rodolfofigueroa/spotify-12m-songs)
(`rodolfofigueroa/spotify-12m-songs`), com `valence` e `energy` de mais de 1,2
milhão de faixas, extraídos da API do Spotify em dez/2020, antes do bloqueio de
nov/2024. Ele não tem as faixas lançadas depois de 2020 (como *From Zero*).

### 1. Criar o token da API do Kaggle

1. Entre (ou crie uma conta) em <https://www.kaggle.com>.
2. Abra **Settings** (no menu do seu avatar) e vá até a seção **API**.
3. Clique em **Create New Token**. O navegador baixa um `kaggle.json`. Se a
   página mostrar outro fluxo de token, siga as instruções dela: o comando do
   passo 2 é o mesmo.
4. Mova o arquivo para a pasta `.kaggle` do seu usuário:
   - Windows: `C:\Users\<seu usuário>\.kaggle\kaggle.json`
   - macOS e Linux: `~/.kaggle/kaggle.json` (e rode `chmod 600 ~/.kaggle/kaggle.json`)

   Trate o `kaggle.json` como uma senha: ele nunca vai para o repositório.

### 2. Baixar o dataset

Na raiz do repositório:

```sh
uvx kaggle datasets download -d rodolfofigueroa/spotify-12m-songs -p data/kaggle --unzip
```

O arquivo `data/kaggle/tracks_features.csv` (cerca de 350 MB) fica fora do git,
como tudo em `data/`. Sem o CLI, dá para baixar o zip pelo botão **Download**
da página do dataset e descompactá-lo em `data/kaggle/`.

### 3. Usar

```sh
uv run sss fetch
```

A coleta lê o CSV uma vez e guarda no SQLite só as linhas das Tracks do
Catalogue. Ela avisa com uma mensagem clara se o arquivo não tiver uma coluna de
ID do Spotify (`id` ou `track_id`), `valence` e `energy`. Ela relê o arquivo
quando ele muda ou quando o Catalogue muda, e com `--refresh kaggle`.

**Limitação:** o cruzamento usa o ISRC só se o CSV tiver uma coluna `isrc`, e
este dataset, ao que tudo indica, não tem. Na prática, então, o cruzamento é
pelo ID do Spotify: uma Canonical Track relançada depois de 2020 com outro ID
não é encontrada, mesmo que a gravação esteja no dataset.

## Genius: reserva do Lyrical Signal

O Genius só é consultado para as Songs que a LRCLIB não encontrou. A API do
Genius encontra a Song; a letra é lida da página dela. Como as da LRCLIB, as
letras do Genius ficam **só** no SQLite local: nunca no `report.md` nem no git.
Use para análise pessoal e local, de acordo com os termos do Genius.

### 1. Criar o token da API do Genius

1. Entre (ou crie uma conta) em <https://genius.com>.
2. Abra <https://genius.com/api-clients> e clique em **New API Client**.
3. Preencha **App Name** (qualquer nome) e **App Website URL** (qualquer
   endereço seu, como `http://127.0.0.1`), e salve.
4. Na página do cliente, clique em **Generate Access Token** e copie o token.

### 2. Preencher o `.env`

```
GENIUS_ACCESS_TOKEN=<o seu token>
```

### 3. Usar

```sh
uv run sss fetch
```

A coleta mostra quantas Songs sem letra na LRCLIB o Genius encontrou. Para
buscar de novo só esta fonte: `uv run sss fetch --refresh genius`.
