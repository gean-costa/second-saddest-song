from second_saddest_song.ranking import Snapshot, Track, build_ranking


def track(track_id: str, title: str, album: str, release_date: str) -> Track:
    return Track(
        id=track_id,
        title=title,
        isrc=None,
        release_date=release_date,
        album_id=f"album-{album}",
        album_name=album,
        album_type="album",
        album_group="album",
        artists=("Linkin Park",),
    )


def no_sadness(_stanza: str) -> float:
    return 0.0


def test_tracks_with_identical_title_become_one_song() -> None:
    snapshot = Snapshot(
        tracks=(
            track("t1", "In the End", "Hybrid Theory", "2000-10-24"),
            track("t2", "In the End", "Hybrid Theory (20th Anniversary Edition)", "2020-10-09"),
            track("t3", "Numb", "Meteora", "2003-03-25"),
        )
    )

    ranking = build_ranking(snapshot, classifier=no_sadness, overrides=(), weights=0.5)

    assert [song.title for song in ranking.songs] == ["In the End", "Numb"]
    in_the_end = ranking.songs[0]
    assert {t.id for t in in_the_end.tracks} == {"t1", "t2"}
    assert [t.id for t in ranking.songs[1].tracks] == ["t3"]
