"""Montagem de snapshots pequenos em memória para os testes de build_ranking."""

from __future__ import annotations

from second_saddest_song.ranking import (
    Classifier,
    Lyrics,
    MusicalAttributes,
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


def rank(
    *tracks: Track,
    musical: tuple[MusicalAttributes, ...] = (),
    lyrics: tuple[Lyrics, ...] = (),
    classifier: Classifier = no_sadness,
) -> Ranking:
    return build_ranking(
        Snapshot(tracks=tracks, musical_attributes=musical, lyrics=lyrics),
        classifier=classifier,
        overrides=(),
        weights=0.5,
    )


def song_titles(ranking: Ranking) -> list[str]:
    return [song.title for song in ranking.songs]


def exclusion_reasons(ranking: Ranking) -> dict[str, str]:
    return {e.track.title: e.reason for e in ranking.exclusions}
