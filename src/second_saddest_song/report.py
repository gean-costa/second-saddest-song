"""Gera o `report.md` a partir de um Ranking. Nunca inclui letras.

O texto só depende do Ranking (sem data/hora nem ordem aleatória): o mesmo
SQLite gera sempre o mesmo `report.md`.
"""

from __future__ import annotations

from collections.abc import Sequence

from second_saddest_song.checks import TOP, ReferenceEntry, Sensitivity
from second_saddest_song.config import ARTIST_NAME
from second_saddest_song.ranking import Era, Ranking, Song
from second_saddest_song.signals import LYRICS_SOURCES, MUSICAL_SOURCES


def _cell(text: str) -> str:
    return text.replace("|", "\\|")


def _coverage(covered: int, total: int) -> str:
    percent = f"{covered / total:.0%}" if total else "—"
    return f"{covered} de {total} ({percent})"


def _signal(value: float | None) -> str:
    return "—" if value is None else f"{value:.3f}"


def _answer(ranking: Ranking, musical_weight: float) -> list[str]:
    weights = f"{musical_weight:.0%} Musical Signal, {1 - musical_weight:.0%} Lyrical Signal"
    second = ranking.second_saddest_song
    if second is None:
        return ["> Ainda não há Songs suficientes no Ranking para eleger a Second Saddest Song."]
    first = ranking.songs[0]
    partial = " (Partial Score)" if second.is_partial_score else ""
    return [
        "## A resposta",
        "",
        f"**A Second Saddest Song do {ARTIST_NAME} é \"{_cell(second.title)}\"**, "
        f"da Era {second.era}, com Sadness Score {_signal(second.sadness_score)}{partial}.",
        "",
        f"A #1 do Ranking é \"{_cell(first.title)}\" ({_signal(first.sadness_score)}). "
        f"Pesos: {weights}.",
    ]


def _weights(musical_weight: float) -> str:
    return f"{musical_weight:.0%}/{1 - musical_weight:.0%}"


def _quoted(titles: Sequence[str]) -> str:
    return ", ".join(f'"{_cell(t)}"' for t in titles)


def _sensitivity(result: Sensitivity) -> list[str]:
    lines = [
        "## Sensibilidade aos pesos",
        "",
        "A mesma análise com outros pesos (Musical Signal/Lyrical Signal):",
        "",
        "| Pesos | Second Saddest Song | Sadness Score |",
        "|-------|---------------------|---------------|",
    ]
    for weight, song in result.second_by_weight:
        title = _cell(song.title) if song else "—"
        score = _signal(song.sadness_score) if song else "—"
        lines.append(f"| {_weights(weight)} | {title} | {score} |")
    count = len(result.second_by_weight)
    titles = sorted({song.title for _, song in result.second_by_weight if song})
    lines.append("")
    if result.weights_without_second:
        missing = ", ".join(_weights(w) for w in result.weights_without_second)
        lines.append(
            f"**Não dá para avaliar a estabilidade:** com os pesos {missing}, o Ranking "
            "não tem uma #2."
        )
    elif result.is_stable:
        lines.append(f"**A resposta é estável:** a mesma Song é a #2 com os {count} pesos.")
    else:
        lines.append(
            f"**A resposta não é estável:** a #2 muda conforme o peso ({_quoted(titles)})."
        )
    return lines


def _reference(entries: Sequence[ReferenceEntry], musical_weight: float) -> list[str]:
    lines = [
        "## Lista de referência",
        "",
        "Fixada antes de qualquer resultado (`reference_list.toml`). Espera-se que as",
        f"tristes fiquem no top {TOP} do Ranking {_weights(musical_weight)} e as não tristes "
        "fiquem fora dele.",
        "",
        "| Song | Esperada como | Posição | Resultado |",
        "|------|---------------|---------|-----------|",
    ]
    for entry in entries:
        expected = "triste" if entry.expected_sad else "não triste"
        if entry.position is None:
            position, result = "—", f"⚠️ fora do Ranking: {_cell(entry.absence_reason or '')}"
        else:
            position = f"#{entry.position}"
            result = "⚠️ contraria a expectativa" if entry.contradicts_expectation else "ok"
        lines.append(f"| {_cell(entry.title)} | {expected} | {position} | {result} |")

    sad_out = [e for e in entries if e.expected_sad and e.contradicts_expectation]
    not_sad_in = [e for e in entries if not e.expected_sad and e.contradicts_expectation]
    absent = [e for e in entries if e.position is None]
    lines.append("")
    if not sad_out and not not_sad_in:
        lines.append("Todas as Songs da lista que estão no Ranking ficaram onde se esperava.")
    if sad_out:
        lines.append(f"**Tristes fora do top {TOP}:** {_quoted([e.title for e in sad_out])}.")
    if not_sad_in:
        lines.append(f"**Não tristes no top {TOP}:** {_quoted([e.title for e in not_sad_in])}.")
    if absent:
        lines.append(
            f"**Fora do Ranking** (o motivo está na tabela): {_quoted([e.title for e in absent])}."
        )
    return lines


def _signal_with_source(value: float | None, source: str | None) -> str:
    return "—" if value is None else f"{value:.3f} ({source})"


def render_report(
    ranking: Ranking,
    musical_weight: float,
    sensitivity: Sensitivity | None = None,
    reference: Sequence[ReferenceEntry] | None = None,
) -> str:
    """O relatório do Ranking com o peso principal, com as checagens opcionais."""
    songs = ranking.songs
    by_era: dict[Era, list[Song]] = {}
    for song in songs:
        by_era.setdefault(song.era, []).append(song)
    eras = sorted(by_era)
    lines = [
        f"# Second Saddest Song: {ARTIST_NAME}",
        "",
        *_answer(ranking, musical_weight),
        "",
        "> As letras nunca aparecem aqui: só o Lyrical Signal calculado a partir delas.",
        "",
        *(_sensitivity(sensitivity) + [""] if sensitivity else []),
        *(_reference(reference, musical_weight) + [""] if reference is not None else []),
        "## Resumo",
        "",
        f"- Songs no Ranking: {len(songs)}",
        *(f"  - Era {era}: {len(by_era[era])}" for era in eras),
        f"  - com Partial Score: {sum(1 for s in songs if s.is_partial_score)}",
        f"- Exclusões: {len(ranking.exclusions)}",
        f"- Overrides aplicados: {len(ranking.applied_overrides)}"
        + (
            f" ({len(ranking.unmatched_overrides)} sem correspondência)"
            if ranking.unmatched_overrides
            else ""
        ),
        "",
        "## Cobertura",
        "",
        f"Entre as Songs do Ranking: *antes* conta o sinal vindo da fonte principal "
        f"({MUSICAL_SOURCES[0]} e {LYRICS_SOURCES[0]}); *depois* inclui as reservas "
        f"({MUSICAL_SOURCES[1]} e {LYRICS_SOURCES[1]}).",
        "",
        "| Era | Musical Signal (antes) | Musical Signal (depois) "
        "| Lyrical Signal (antes) | Lyrical Signal (depois) |",
        "|-----|------------------------|-------------------------"
        "|------------------------|-------------------------|",
    ]

    def coverage_row(label: str, group: list[Song]) -> str:
        musical_primary = sum(1 for s in group if s.musical_source == MUSICAL_SOURCES[0])
        musical = sum(1 for s in group if s.musical_signal is not None)
        lyrical_primary = sum(1 for s in group if s.lyrical_source == LYRICS_SOURCES[0])
        lyrical = sum(1 for s in group if s.lyrical_signal is not None)
        total = len(group)
        return (
            f"| {label} | {_coverage(musical_primary, total)} | {_coverage(musical, total)} "
            f"| {_coverage(lyrical_primary, total)} | {_coverage(lyrical, total)} |"
        )

    lines += [coverage_row(str(era), by_era[era]) for era in eras]
    lines += [
        coverage_row("**Total**", list(songs)),
        "",
        "## Ranking",
        "",
        "Da mais triste para a menos triste. Cada sinal mostra a fonte entre",
        "parênteses. *Parcial* marca um Partial Score: o score usa só o sinal disponível.",
        "",
        "| # | Song | Era | Musical Signal | Lyrical Signal | Sadness Score | Parcial "
        "| Canonical Track |",
        "|---|------|-----|----------------|----------------|---------------|---------"
        "|-----------------|",
    ]
    for position, song in enumerate(songs, start=1):
        canonical = song.canonical_track
        title = _cell(song.title)
        if song is ranking.second_saddest_song:
            title = f"**{title}** ← Second Saddest Song"
        lines.append(
            f"| {position} | {title} | {song.era} "
            f"| {_signal_with_source(song.musical_signal, song.musical_source)} "
            f"| {_signal_with_source(song.lyrical_signal, song.lyrical_source)} "
            f"| {_signal(song.sadness_score)} | {'sim' if song.is_partial_score else ''} "
            f"| {_cell(canonical.album_name)} ({canonical.release_date}) |"
        )

    lines += [
        "",
        "## Exclusões",
        "",
        "| Track ou Song | Álbum | Motivo |",
        "|-------|-------|--------|",
    ]
    for exclusion in ranking.exclusions:
        track = exclusion.track
        lines.append(
            f"| {_cell(track.title)} | {_cell(track.album_name)} ({track.release_date}) "
            f"| {_cell(exclusion.description)} |"
        )

    lines += [
        "",
        "## Overrides",
        "",
        "Correções manuais de `overrides.toml`, que prevalecem sobre as regras automáticas.",
        "",
        "| Song | Ação | Motivo |",
        "|------|------|--------|",
    ]
    lines += [
        f"| {_cell(o.target)} | {o.action} | {_cell(o.reason)} |" for o in ranking.applied_overrides
    ]
    if ranking.unmatched_overrides:
        lines += [
            "",
            "**Sem correspondência** (nenhuma Song bate com eles; confira a grafia):",
            "",
            *(f"- {_cell(o.target)} ({o.action}): {_cell(o.reason)}" for o in ranking.unmatched_overrides),
        ]
    lines.append("")
    return "\n".join(lines)
