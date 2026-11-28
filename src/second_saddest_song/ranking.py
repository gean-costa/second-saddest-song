"""Núcleo: transforma um snapshot em memória num Ranking.

`build_ranking` é o único seam testado do projeto. Nesta fase ele monta o
Catalogue (Songs, Canonical Tracks, exclusões e Era) e calcula o Musical
Signal e o Lyrical Signal de cada Song; o Sadness Score vem depois.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from second_saddest_song.catalogue import build_catalogue, matching_overrides, override_matches_song
from second_saddest_song.model import (
    Era,
    Exclusion,
    Lyrics,
    MusicalAttributes,
    Override,
    OverrideAction,
    Snapshot,
    Song,
    Track,
)
from second_saddest_song.scoring import scored_and_ordered
from second_saddest_song.signals import Classifier, with_lyrical_signals, with_musical_signals

__all__ = [
    "Classifier",
    "Era",
    "Exclusion",
    "Lyrics",
    "MusicalAttributes",
    "Override",
    "OverrideAction",
    "Ranking",
    "Snapshot",
    "Song",
    "Track",
    "build_ranking",
]

@dataclass(frozen=True)
class Ranking:
    """As Songs da mais triste para a menos triste, e o que ficou de fora."""

    songs: tuple[Song, ...] = ()
    exclusions: tuple[Exclusion, ...] = ()
    applied_overrides: tuple[Override, ...] = ()
    unmatched_overrides: tuple[Override, ...] = ()

    @property
    def second_saddest_song(self) -> Song | None:
        """A resposta oficial do projeto: a Song na posição #2."""
        return self.songs[1] if len(self.songs) >= 2 else None


def build_ranking(
    snapshot: Snapshot,
    classifier: Classifier,
    overrides: Sequence[Override],
    weights: float = 0.5,
) -> Ranking:
    catalogue = build_catalogue(snapshot.tracks, overrides)
    songs = with_musical_signals(catalogue.songs, snapshot.musical_attributes)
    applied = set(catalogue.applied_overrides)

    def kept_by_override(song: Song) -> bool:
        matching = matching_overrides(
            overrides, [OverrideAction.INCLUDE], lambda o: override_matches_song(o, song)
        )
        applied.update(matching)
        return bool(matching)

    songs, instrumentals = with_lyrical_signals(
        songs, snapshot.lyrics, classifier, kept_by_override
    )
    ranked, without_signal = scored_and_ordered(songs, weights)
    exclusions = sorted(
        (*catalogue.exclusions, *instrumentals, *without_signal),
        key=lambda e: (e.track.title, e.track.id),
    )
    return Ranking(
        songs=ranked,
        exclusions=tuple(exclusions),
        applied_overrides=tuple(o for o in overrides if o in applied),
        unmatched_overrides=tuple(o for o in overrides if o not in applied),
    )
