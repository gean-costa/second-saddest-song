"""Os sinais de tristeza de cada Song."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import replace

from second_saddest_song.model import MusicalAttributes, Song, isrc_key


def musical_signal(attributes: MusicalAttributes) -> float:
    """Média de (1 − valence) e (1 − energy): triste é positividade baixa E energia baixa.

    Valence baixa com energia alta é raiva, não Sadness. O `mode` é ignorado.
    """
    return ((1 - attributes.valence) + (1 - attributes.energy)) / 2


def with_musical_signals(
    songs: Iterable[Song], attributes: Iterable[MusicalAttributes]
) -> tuple[Song, ...]:
    """Cada Song recebe o Musical Signal da sua Canonical Track, se houver atributos.

    A busca é pelo ID do Spotify da Canonical Track e, se ele não tiver
    atributos, pelo ISRC dela (outra cópia da mesma gravação).
    """
    by_track_id: dict[str, MusicalAttributes] = {}
    by_isrc: dict[str, MusicalAttributes] = {}
    # Ordem fixa: com várias cópias do mesmo ISRC, vence sempre a mesma.
    for item in sorted(attributes, key=lambda a: (a.spotify_track_id or "", a.isrc or "")):
        if item.spotify_track_id:
            by_track_id.setdefault(item.spotify_track_id, item)
        key = isrc_key(item.isrc)
        if key:
            by_isrc.setdefault(key, item)

    def with_signal(song: Song) -> Song:
        canonical = song.canonical_track
        found = by_track_id.get(canonical.id)
        if found is None:
            key = isrc_key(canonical.isrc)
            found = by_isrc.get(key) if key else None
        if found is None:
            return song
        return replace(song, musical_signal=musical_signal(found), musical_source=found.source)

    return tuple(with_signal(song) for song in songs)
