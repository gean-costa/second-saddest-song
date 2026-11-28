"""Gera o `report.md` a partir de um Ranking. Nunca inclui letras."""

from __future__ import annotations

from collections import Counter

from second_saddest_song.config import ARTIST_NAME
from second_saddest_song.ranking import Ranking


def _cell(text: str) -> str:
    return text.replace("|", "\\|")


def render_report(ranking: Ranking) -> str:
    eras = Counter(song.era for song in ranking.songs)
    lines = [
        f"# Second Saddest Song: {ARTIST_NAME}",
        "",
        "> Ainda não há Sadness Score: as Songs estão em ordem alfabética.",
        "",
        f"- Songs no Catalogue: {len(ranking.songs)}",
        *(f"  - Era {era}: {count}" for era, count in sorted(eras.items())),
        f"- Tracks excluídas: {len(ranking.exclusions)}",
        "",
        "## Songs",
        "",
        "| # | Song | Era | Canonical Track | Tracks |",
        "|---|------|-----|-----------------|--------|",
    ]
    for position, song in enumerate(ranking.songs, start=1):
        canonical = song.canonical_track
        lines.append(
            f"| {position} | {_cell(song.title)} | {song.era} "
            f"| {_cell(canonical.album_name)} ({canonical.release_date}) "
            f"| {len(song.tracks)} |"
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
