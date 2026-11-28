# A Era é decidida pela data da Canonical Track, como aproximação de quem canta

O `GLOSSARY.md` define a Era por quem canta (Chester Bennington ou Emily Armstrong), e não pelo ano de lançamento. Os dados do Spotify, porém, não dizem quem canta numa Track. Decidimos usar a data de lançamento da Canonical Track como aproximação: uma Song cuja Canonical Track saiu antes de 05/09/2024 (o lançamento de "The Emptiness Machine", a primeira gravação com Emily Armstrong) é da Era do Chester; a partir dessa data, é da Era da Emily.

A aproximação funciona porque todas as inéditas da época do Chester lançadas depois ("Lost" em 2023, "Friendly Fire" em 2024) saíram antes da estreia da Emily. Ela também está de acordo com a regra da spec (#1): toda Song lançada até 2017, e toda inédita gravada nessa época, é da Era do Chester; *From Zero* e o que veio depois são da Era da Emily.

## Considered Options

- **Ano de lançamento até 2017**: descartada, porque poria "Lost" (2023) e "Friendly Fire" (2024) na Era errada.
- **Lista manual de álbuns por Era**: descartada, porque edições de aniversário misturam faixas antigas e inéditas no mesmo álbum.
- **Data da Canonical Track contra a estreia da Emily**: escolhida. É automática e acerta todos os casos conhecidos.

## Consequences

- Uma inédita da época do Chester lançada depois de 05/09/2024 (numa edição de aniversário futura, por exemplo) cairia na Era da Emily sem aviso. Casos assim vão exigir um Override de Era, que ainda não existe: o #8 implementou só `include`, `exclude` e `instrumental`.
- Datas vagas (só o ano ou o mês) são levadas para o fim do período antes da comparação. Uma Canonical Track com data `2024`, sem mês, cairia na Era da Emily; esse caso também vai exigir o Override de Era.
- A regra está em `EMILY_ERA_START`, em `src/second_saddest_song/catalogue.py`.
