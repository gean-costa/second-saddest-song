from second_saddest_song.ranking import Era, Ranking, Snapshot, Track, build_ranking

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


def rank(*tracks: Track) -> Ranking:
    return build_ranking(
        Snapshot(tracks=tracks), classifier=no_sadness, overrides=(), weights=0.5
    )


def song_titles(ranking: Ranking) -> list[str]:
    return [song.title for song in ranking.songs]


def exclusion_reasons(ranking: Ranking) -> dict[str, str]:
    return {e.track.title: e.reason for e in ranking.exclusions}


def test_tracks_with_identical_title_become_one_song() -> None:
    ranking = rank(
        track("In the End", "Hybrid Theory", "2000-10-24", track_id="t1"),
        track("In the End", "Hybrid Theory (20th Anniversary Edition)", "2020-10-09", track_id="t2"),
        track("Numb", "Meteora", "2003-03-25", track_id="t3"),
    )

    assert song_titles(ranking) == ["In the End", "Numb"]
    assert {t.id for t in ranking.songs[0].tracks} == {"t1", "t2"}


def test_remaster_joins_the_song_and_live_version_is_excluded() -> None:
    ranking = rank(
        track("In the End (Remastered 2020)", "Hybrid Theory (20th Anniversary Edition)", "2020-10-09", track_id="remaster"),
        track("In the End", "Hybrid Theory", "2000-10-24", track_id="original"),
        track("In the End (Live)", "Road to Revolution: Live at Milton Keynes", "2008-11-24", track_id="live"),
    )

    assert song_titles(ranking) == ["In the End"]
    in_the_end = ranking.songs[0]
    assert in_the_end.canonical_track.id == "original"
    assert in_the_end.canonical_track.release_date == "2000-10-24"
    assert {t.id for t in in_the_end.tracks} == {"original", "remaster"}
    assert exclusion_reasons(ranking) == {"In the End (Live)": "ao vivo"}


def test_remixes_demos_collision_course_and_other_artists_are_excluded_with_reason() -> None:
    ranking = rank(
        track("Papercut", "Hybrid Theory", "2000-10-24"),
        track("Pts.Of.Athrty", "Reanimation", "2002-07-30"),
        track("Castle of Glass (M. Shadows Remix)", "Recharged", "2013-10-29"),
        track("Faint (Reanimation Mix)", "Faint (Single)", "2003-06-09", album_type="single"),
        track("Dedicated (Demo 1999)", "Hybrid Theory (20th Anniversary Edition)", "2020-10-09"),
        track("Pictureboard", "LP Underground XIV", "2014-12-08"),
        track("Hunger Strike (LPU Sessions)", "Papercuts", "2024-04-12"),
        track("Numb / Encore", "Collision Course", "2004-11-30", artists=("JAY-Z", "Linkin Park")),
        track("Dirt Off Your Shoulder / Lying From You", "Collision Course (Deluxe Version)", "2004-11-30"),
        track("Rebellion", "Another Artist's Album", "2014-06-13", album_group="appears_on"),
        track("Darker Than Blood", "Neon Future II", "2015-05-12", artists=("Steve Aoki", "Linkin Park")),
    )

    assert song_titles(ranking) == ["Papercut"]
    assert exclusion_reasons(ranking) == {
        "Pts.Of.Athrty": "remix",
        "Castle of Glass (M. Shadows Remix)": "remix",
        "Faint (Reanimation Mix)": "remix",
        "Dedicated (Demo 1999)": "demo",
        "Pictureboard": "demo",
        "Hunger Strike (LPU Sessions)": "demo",
        "Numb / Encore": "Collision Course",
        "Dirt Off Your Shoulder / Lying From You": "Collision Course",
        "Rebellion": "Linkin Park não é o artista principal",
        "Darker Than Blood": "Linkin Park não é o artista principal",
    }


def test_era_is_defined_by_who_sings_not_by_release_year() -> None:
    ranking = rank(
        track("Lost", "Meteora 20th Anniversary Edition", "2023-04-07"),
        track("Numb", "Meteora", "2003-03-25"),
        track("The Emptiness Machine", "From Zero", "2024-11-15"),
    )

    eras = {song.title: song.era for song in ranking.songs}
    assert eras == {
        "Lost": Era.CHESTER,
        "Numb": Era.CHESTER,
        "The Emptiness Machine": Era.EMILY,
    }


def test_tracks_with_the_same_isrc_become_one_song_even_if_titles_differ() -> None:
    ranking = rank(
        track("Papercut", "Hybrid Theory", "2000-10-24", isrc="USWB10002407", track_id="a"),
        track("Paper Cut", "Some Compilation", "2005-01-01", isrc="USWB10002407", track_id="b"),
        track("Paper Cut", "Another Edition", "2010-01-01", track_id="c"),
        track("Runaway", "Hybrid Theory", "2000-10-24", isrc="USWB10002408"),
    )

    assert song_titles(ranking) == ["Papercut", "Runaway"]
    assert {t.id for t in ranking.songs[0].tracks} == {"a", "b", "c"}


def test_a_reissued_copy_of_an_excluded_recording_is_excluded_for_the_same_reason() -> None:
    ranking = rank(
        track("Pts.Of.Athrty", "Reanimation", "2002-07-30", isrc="USWB10200001"),
        track("Pts.Of.Athrty", "Hybrid Theory (20th Anniversary Edition)", "2020-10-09", isrc="USWB10200001", track_id="copy"),
        track("Papercut", "Hybrid Theory (20th Anniversary Edition)", "2020-10-09", isrc="USWB10002407"),
    )

    assert song_titles(ranking) == ["Papercut"]
    assert {e.track.id: e.reason for e in ranking.exclusions}["copy"] == "remix"


def test_a_soundtrack_appearance_does_not_take_the_original_song_out() -> None:
    ranking = rank(
        track("New Divide", "New Divide", "2009-05-19", isrc="USWB10901421", album_type="single", album_group="single"),
        track("New Divide", "Transformers: Revenge of the Fallen", "2009-06-09", isrc="USWB10901421", album_group="appears_on"),
        track("A Light That Never Comes", "A Light That Never Comes", "2013-09-16", isrc="USWB11303001", album_type="single", album_group="single", artists=("Linkin Park", "Steve Aoki")),
        track("A Light That Never Comes", "Recharged", "2013-10-29", isrc="USWB11303001", artists=("Linkin Park", "Steve Aoki")),
    )

    assert song_titles(ranking) == ["A Light That Never Comes", "New Divide"]
    assert exclusion_reasons(ranking) == {"New Divide": "Linkin Park não é o artista principal"}


def test_canonical_track_ignores_vague_dates_and_prefers_the_album_on_a_tie() -> None:
    ranking = rank(
        track("Faint", "Some Compilation", "2003", track_id="vague"),
        track("Faint", "Faint", "2003-03-25", album_type="single", album_group="single", track_id="single"),
        track("Faint", "Meteora", "2003-03-25", track_id="album"),
        track("Faint (Radio Edit)", "Radio Promo", "2003-06-01", track_id="radio"),
    )

    assert song_titles(ranking) == ["Faint"]
    assert ranking.songs[0].canonical_track.id == "album"
    assert {t.id for t in ranking.songs[0].tracks} == {"vague", "single", "album", "radio"}
