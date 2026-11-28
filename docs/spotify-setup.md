# Passo a passo: credenciais do Spotify

Este é o único passo que só um humano consegue fazer. Ele leva do zero a um
`.env` válido. O projeto usa o fluxo **Client Credentials**, que não exige login
de usuário nem redirecionamento: só um Client ID e um Client Secret.

## 1. Criar o app no Spotify Developer Dashboard

1. Abra <https://developer.spotify.com/dashboard> e entre com a sua conta do
   Spotify. Na primeira vez, aceite os termos de desenvolvedor.
   (O Spotify pode exigir uma conta Premium para criar apps em modo de desenvolvimento.)
2. Clique em **Create app** e preencha:
   - **App name**: `second-saddest-song` (qualquer nome serve).
   - **App description**: `Análise local do catálogo do Linkin Park`.
   - **Redirect URI**: `http://127.0.0.1:8888/callback`. O campo é obrigatório,
     mas o Client Credentials nunca usa esse endereço. Use `127.0.0.1`, porque
     o Spotify não aceita `localhost`.
   - **Which API/SDKs are you planning to use?**: marque **Web API**.
3. Aceite os termos e clique em **Save**.

## 2. Copiar as credenciais

1. No app recém-criado, abra **Settings**.
2. Copie o **Client ID**.
3. Clique em **View client secret** e copie o **Client secret**.
   Trate-o como uma senha: não cole em issues, commits ou chats.

## 3. Preencher o `.env`

Na raiz do repositório:

```sh
cp .env.example .env
```

Edite o `.env`:

```
SPOTIFY_CLIENT_ID=<o seu Client ID>
SPOTIFY_CLIENT_SECRET=<o seu Client secret>
```

Confirme que o `.env` está fora do git. O comando abaixo deve imprimir `.env`:

```sh
git check-ignore .env
```

## 4. Verificar

```sh
uv sync
uv run sss fetch
```

A primeira coleta faz uma requisição por Track, então demora alguns minutos.
No fim, aparece algo como `Spotify: N Tracks no SQLite (M requisições de rede)`.
Se a mensagem for `SPOTIFY_CLIENT_ID e SPOTIFY_CLIENT_SECRET não encontrados`,
confira os nomes no `.env`. Um erro `400` ou `401` no endpoint de token quer dizer
que o Client ID ou o Client Secret estão errados.

## Comandos

| Comando | O que faz |
|---|---|
| `uv run sss fetch` | Coleta o que ainda não está no SQLite (`data/`). |
| `uv run sss fetch --refresh` | Busca tudo de novo e substitui o que estava guardado. |
| `uv run sss report` | Gera o `report.md` só a partir do SQLite, sem rede. |
| `uv run sss run` | `fetch` e depois `report`. |
