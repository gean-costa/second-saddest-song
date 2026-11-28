"""Núcleo: transforma um snapshot em memória num Ranking.

`build_ranking` é o único seam testado do projeto. Nesta fase ele só agrupa
Tracks de título idêntico em Songs; scores, exclusões e Overrides vêm depois.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field

Classifier = Callable[[str], float]
"""Recebe uma estrofe e devolve a probabilidade de "sadness"."""


@dataclass(frozen=True)
class Track:
    """Uma gravação publicada no Spotify (um item de um álbum)."""

    id: str
    title: str
    isrc: str | None
    release_date: str
    album_id: str
    album_name: str
    album_type: str
    album_group: str
    artists: tuple[str, ...]


@dataclass(frozen=True)
class Snapshot:
    """Tudo o que foi coletado, montado em memória a partir do Store."""

    tracks: tuple[Track, ...] = ()


@dataclass(frozen=True)
class Song:
    """Uma composição, contada uma vez só, com todas as Tracks que a representam."""

    title: str
    tracks: tuple[Track, ...]


@dataclass(frozen=True)
class Ranking:
    songs: tuple[Song, ...] = field(default_factory=tuple)


def build_ranking(
    snapshot: Snapshot,
    classifier: Classifier,
    overrides: Sequence[object],
    weights: float = 0.5,
) -> Ranking:
    groups: dict[str, list[Track]] = {}
    for track in snapshot.tracks:
        groups.setdefault(track.title, []).append(track)

    songs = tuple(
        Song(title=title, tracks=tuple(tracks))
        for title, tracks in sorted(groups.items())
    )
    return Ranking(songs=songs)
