"""Núcleo: transforma um snapshot em memória num Ranking.

`build_ranking` é o único seam testado do projeto. Nesta fase ele monta o
Catalogue (Songs, Canonical Tracks, exclusões e Era) e calcula o Musical
Signal de cada Song; o Lyrical Signal e o Sadness Score vêm depois.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass

from second_saddest_song.catalogue import build_catalogue
from second_saddest_song.model import Era, Exclusion, MusicalAttributes, Snapshot, Song, Track
from second_saddest_song.signals import with_musical_signals

__all__ = [
    "Classifier",
    "Era",
    "Exclusion",
    "MusicalAttributes",
    "Ranking",
    "Snapshot",
    "Song",
    "Track",
    "build_ranking",
]

Classifier = Callable[[str], float]
"""Recebe uma estrofe e devolve a probabilidade de "sadness"."""


@dataclass(frozen=True)
class Ranking:
    songs: tuple[Song, ...] = ()
    exclusions: tuple[Exclusion, ...] = ()


def build_ranking(
    snapshot: Snapshot,
    classifier: Classifier,
    overrides: Sequence[object],
    weights: float = 0.5,
) -> Ranking:
    catalogue = build_catalogue(snapshot.tracks)
    songs = with_musical_signals(catalogue.songs, snapshot.musical_attributes)
    return Ranking(songs=songs, exclusions=catalogue.exclusions)
