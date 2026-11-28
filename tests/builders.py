"""Montagem de snapshots pequenos em memória para os testes de build_ranking."""

from __future__ import annotations

from second_saddest_song.ranking import (
    Classifier,
    Lyrics,
    MusicalAttributes,
    Override,
    Ranking,
    Snapshot,
    Track,
    build_ranking,
)

_ids = iter(range(1_000_000))


def track(
    title: str,
    album: str,
    release_date: str,
    *,
    isrc: str | None = None,
    album_type: str = "album",
    album_group: str = "album",
    artists: tuple[str, ...] = ("Linkin Park",),
    track_id: str | None = None,
) -> Track:
    return Track(
        id=track_id or f"track-{next(_ids)}",
        title=title,
        isrc=isrc,
        release_date=release_date,
        album_id=f"album-{album}",
        album_name=album,
        album_type=album_type,
        album_group=album_group,
        artists=artists,
    )


def no_sadness(_stanza: str) -> float:
    return 0.0


def placeholder_lyrics(tracks: tuple[Track, ...]) -> tuple[Lyrics, ...]:
    """Uma letra neutra (inventada) para cada Track.

    Sem nenhum sinal, uma Song sai do Ranking. Os testes que não tratam dos
    sinais usam estas letras para que toda Song tenha um Lyrical Signal.
    """
    return tuple(Lyrics(t.id, "a neutral placeholder verse", False, "test") for t in tracks)


def rank(
    *tracks: Track,
    musical: tuple[MusicalAttributes, ...] = (),
    lyrics: tuple[Lyrics, ...] | None = None,
    classifier: Classifier = no_sadness,
    weights: float = 0.5,
    overrides: tuple[Override, ...] = (),
) -> Ranking:
    """Monta o Ranking de um snapshot em memória.

    Sem `lyrics`, toda Track recebe uma letra neutra (ver `placeholder_lyrics`).
    """
    if lyrics is None:
        lyrics = placeholder_lyrics(tracks)
    return build_ranking(
        Snapshot(tracks=tracks, musical_attributes=musical, lyrics=lyrics),
        classifier=classifier,
        overrides=overrides,
        weights=weights,
    )


def song_titles(ranking: Ranking) -> list[str]:
    return [song.title for song in ranking.songs]


def exclusion_reasons(ranking: Ranking) -> dict[str, str]:
    return {e.track.title: e.reason for e in ranking.exclusions}
