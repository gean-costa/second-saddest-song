from second_saddest_song.ranking import Era

from tests.builders import exclusion_reasons, rank, song_titles, track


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


def test_a_compilation_with_a_vague_date_does_not_beat_the_album_and_the_album_beats_the_single() -> None:
    ranking = rank(
        track("Faint", "Some Compilation", "2003", track_id="vague"),
        track("Faint", "Faint", "2003-03-25", album_type="single", album_group="single", track_id="single"),
        track("Faint", "Meteora", "2003-03-25", track_id="album"),
        track("Faint (Radio Edit)", "Radio Promo", "2003-06-01", track_id="radio"),
    )

    assert song_titles(ranking) == ["Faint"]
    assert ranking.songs[0].canonical_track.id == "album"
    assert {t.id for t in ranking.songs[0].tracks} == {"vague", "single", "album", "radio"}


def test_an_album_with_only_a_year_is_not_beaten_by_a_single_from_that_year() -> None:
    ranking = rank(
        track("One Step Closer", "One Step Closer", "2000-10-24", album_type="single", album_group="single", track_id="single"),
        track("One Step Closer", "Hybrid Theory", "2000", track_id="album"),
        track("One Step Closer (2020 Remaster)", "Hybrid Theory (20th Anniversary Edition)", "2020-10-09", track_id="remaster"),
    )

    assert ranking.songs[0].canonical_track.id == "album"


def test_a_cappella_and_instrumental_versions_are_excluded_and_the_original_stays() -> None:
    ranking = rank(
        track("Burn It Down", "LIVING THINGS", "2012-06-19"),
        track("Burn It Down", "LIVING THINGS: Acapellas and Instrumentals", "2012-06-19"),
        track("Friendly Fire", "Friendly Fire", "2024-02-23", album_type="single", album_group="single"),
        track("Friendly Fire (A Cappella)", "Friendly Fire: A Cappella + Instrumental", "2024-03-29", album_type="single", album_group="single"),
        track("Friendly Fire (Instrumental)", "Friendly Fire: A Cappella + Instrumental", "2024-03-29", album_type="single", album_group="single"),
        track("Session", "Meteora", "2003-03-25"),
    )

    # "Session" não tem marcador de a cappella ou instrumental, então esta regra
    # não a pega. Aqui ela tem a letra neutra dos testes; com a resposta real da
    # LRCLIB, sai do Ranking como instrumental (ver test_lyrical_signal).
    assert song_titles(ranking) == ["Burn It Down", "Friendly Fire", "Session"]
    assert sorted(exclusion_reasons(ranking).items()) == [
        ("Burn It Down", "a cappella ou instrumental"),
        ("Friendly Fire (A Cappella)", "a cappella ou instrumental"),
        ("Friendly Fire (Instrumental)", "a cappella ou instrumental"),
    ]


def test_an_instrumental_mislabelled_with_the_original_isrc_does_not_take_the_original_out() -> None:
    ranking = rank(
        track("Burn It Down", "LIVING THINGS", "2012-06-19", isrc="USWB11200001"),
        track("Burn It Down", "LIVING THINGS: Acapellas and Instrumentals", "2012-06-19", isrc="USWB11200001"),
    )

    assert song_titles(ranking) == ["Burn It Down"]


def test_a_track_without_release_date_does_not_become_the_canonical_track() -> None:
    ranking = rank(
        track("Numb", "Unknown Compilation", "", track_id="undated"),
        track("Numb", "Meteora", "2003-03-25", track_id="meteora"),
    )

    assert ranking.songs[0].canonical_track.id == "meteora"


def test_intros_and_interludes_marked_in_the_title_stay_out_of_the_ranking() -> None:
    ranking = rank(
        track("From Zero (Intro)", "From Zero", "2024-11-15"),
        track("Cut the Bridge", "From Zero", "2024-11-15"),
        track("Interlude - The Catalyst", "Some Edition", "2010-09-08"),
        track("Introduction to the Rest", "Some Album", "2010-01-01"),
    )

    assert sorted(song_titles(ranking)) == ["Cut the Bridge", "Introduction to the Rest"]
    assert exclusion_reasons(ranking) == {
        "From Zero (Intro)": "intro ou interlúdio",
        "Interlude - The Catalyst": "intro ou interlúdio",
    }


def test_a_featured_artist_qualifier_does_not_split_the_song() -> None:
    ranking = rank(
        track("Rebellion (feat. Daron Malakian)", "The Hunting Party", "2014-06-13", track_id="album"),
        track("Rebellion", "Rebellion (Single)", "2014-06-20", album_type="single", album_group="single", track_id="single"),
        track("Heavy (feat. Kiiara)", "One More Light", "2017-05-19"),
    )

    assert song_titles(ranking) == ["Heavy", "Rebellion"]
    assert {t.id for t in ranking.songs[1].tracks} == {"album", "single"}
