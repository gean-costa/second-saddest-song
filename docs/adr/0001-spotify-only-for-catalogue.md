# Spotify só para o catálogo; tristeza vem de fontes externas

Desde 27/11/2024 o Spotify bloqueou `audio-features`, `audio-analysis`, `preview_url` e recomendações para apps novos, então não temos `valence`/`energy` vindos do Spotify. Decidimos usar a Web API do Spotify apenas para montar o catálogo (artista, álbuns, faixas, ISRC, datas, popularidade) e obter os sinais de tristeza de fora: atributos musicais via ReccoBeats (com dataset do Kaggle como reserva) e letras via LRCLIB (com Genius como reserva), classificadas por um modelo de emoção local.

## Consequences

- A cobertura dos atributos musicais depende de terceiros e pode falhar em lançamentos recentes (*From Zero*); por isso existe o Score parcial.
- Letras têm direitos autorais: ficam apenas no banco local, fora do git e fora do relatório.
