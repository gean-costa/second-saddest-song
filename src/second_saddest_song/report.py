"""Gera o `report.md` a partir de um Ranking. Nunca inclui letras.

O texto só depende do Ranking (sem data/hora nem ordem aleatória): o mesmo
SQLite gera sempre o mesmo `report.md`.
"""

from __future__ import annotations

from second_saddest_song.config import ARTIST_NAME
from second_saddest_song.ranking import Era, Ranking, Song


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


def _signal_with_source(value: float | None, source: str | None) -> str:
    return "—" if value is None else f"{value:.3f} ({source})"


def render_report(ranking: Ranking, musical_weight: float) -> str:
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
        "| Era | Musical Signal | Lyrical Signal |",
        "|-----|----------------|----------------|",
    ]

    def coverage_row(label: str, group: list[Song]) -> str:
        musical = sum(1 for s in group if s.musical_signal is not None)
        lyrical = sum(1 for s in group if s.lyrical_signal is not None)
        return (
            f"| {label} | {_coverage(musical, len(group))} "
            f"| {_coverage(lyrical, len(group))} |"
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
