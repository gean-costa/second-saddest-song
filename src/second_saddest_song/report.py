"""Gera o `report.md` a partir de um Ranking. Nunca inclui letras."""

from __future__ import annotations

from second_saddest_song.config import ARTIST_NAME
from second_saddest_song.ranking import Ranking


def _cell(text: str) -> str:
    return text.replace("|", "\\|")


def render_report(ranking: Ranking) -> str:
    track_count = sum(len(song.tracks) for song in ranking.songs)
    lines = [
        f"# Second Saddest Song: {ARTIST_NAME}",
        "",
        "> Esqueleto: o Catalogue ainda não foi filtrado nem pontuado. "
        "Ainda não há Sadness Score.",
        "",
        f"- Songs: {len(ranking.songs)}",
        f"- Tracks: {track_count}",
        "",
        "## Songs",
        "",
        "| # | Song | Tracks | Álbuns |",
        "|---|------|--------|--------|",
    ]
    for position, song in enumerate(ranking.songs, start=1):
        albums = sorted({track.album_name for track in song.tracks})
        lines.append(
            f"| {position} | {_cell(song.title)} | {len(song.tracks)} "
            f"| {_cell('; '.join(albums))} |"
        )
    lines.append("")
    return "\n".join(lines)
