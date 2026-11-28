"""Gera o `report.md` a partir de um Ranking. Nunca inclui letras."""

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


def render_report(ranking: Ranking) -> str:
    songs = ranking.songs
    by_era: dict[Era, list[Song]] = {}
    for song in songs:
        by_era.setdefault(song.era, []).append(song)
    eras = sorted(by_era)
    lines = [
        f"# Second Saddest Song: {ARTIST_NAME}",
        "",
        "> Ainda não há Sadness Score: as Songs estão em ordem alfabética.",
        "> As letras nunca aparecem aqui: só o Lyrical Signal calculado a partir delas.",
        "",
        f"- Songs no Ranking: {len(songs)}",
        *(f"  - Era {era}: {len(by_era[era])}" for era in eras),
        f"- Tracks excluídas: {len(ranking.exclusions)}",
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
        "## Songs",
        "",
        "| # | Song | Era | Canonical Track | Tracks | Musical Signal | Fonte | Lyrical Signal | Fonte |",
        "|---|------|-----|-----------------|--------|----------------|-------|----------------|-------|",
    ]
    for position, song in enumerate(songs, start=1):
        canonical = song.canonical_track
        lines.append(
            f"| {position} | {_cell(song.title)} | {song.era} "
            f"| {_cell(canonical.album_name)} ({canonical.release_date}) "
            f"| {len(song.tracks)} | {_signal(song.musical_signal)} "
            f"| {song.musical_source or '—'} "
            f"| {_signal(song.lyrical_signal)} | {song.lyrical_source or '—'} |"
        )

    lines += [
        "",
        "## Exclusões",
        "",
        "| Track | Álbum | Motivo |",
        "|-------|-------|--------|",
    ]
    for exclusion in ranking.exclusions:
        track = exclusion.track
        lines.append(
            f"| {_cell(track.title)} | {_cell(track.album_name)} ({track.release_date}) "
            f"| {_cell(exclusion.reason)} |"
        )
    lines.append("")
    return "\n".join(lines)
