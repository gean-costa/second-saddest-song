from second_saddest_song.ranking import Override, OverrideAction

from tests.builders import rank, song_titles, track


def test_include_brings_back_a_track_that_the_rules_had_excluded() -> None:
    ranking = rank(
        track("Numb", "Meteora", "2003-03-25"),
        track("Dedicated (Demo 1999)", "Hybrid Theory (20th Anniversary Edition)", "2020-10-09", track_id="dedicated"),
        overrides=(
            Override(
                action=OverrideAction.INCLUDE,
                reason="faixa finalizada, publicada com o rótulo de demo",
                track_id="dedicated",
            ),
        ),
    )

    assert sorted(song_titles(ranking)) == ["Dedicated (Demo 1999)", "Numb"]
    assert ranking.exclusions == ()
    assert [o.track_id for o in ranking.applied_overrides] == ["dedicated"]


def test_exclude_removes_a_song_which_shows_in_the_exclusions_with_the_override_reason() -> None:
    reason = "intro de Meteora, sem marcador no título"
    ranking = rank(
        track("Foreword", "Meteora", "2003-03-25"),
        track("Don't Stay", "Meteora", "2003-03-25"),
        overrides=(Override(action=OverrideAction.EXCLUDE, reason=reason, title="foreword"),),
    )

    assert song_titles(ranking) == ["Don't Stay"]
    [exclusion] = ranking.exclusions
    assert exclusion.track.title == "Foreword"
    assert exclusion.reason == "Override"
    assert exclusion.override_reason == reason


def test_instrumental_takes_a_song_out_of_the_ranking_even_if_it_has_lyrics() -> None:
    reason = "a LRCLIB traz só samples falados; a faixa é instrumental"
    ranking = rank(
        track("Cure for the Itch", "Hybrid Theory", "2000-10-24", track_id="itch"),
        track("Runaway", "Hybrid Theory", "2000-10-24"),
        overrides=(Override(action=OverrideAction.INSTRUMENTAL, reason=reason, track_id="itch"),),
    )

    assert song_titles(ranking) == ["Runaway"]
    [exclusion] = ranking.exclusions
    assert (exclusion.track.title, exclusion.reason, exclusion.override_reason) == (
        "Cure for the Itch",
        "instrumental",
        reason,
    )


def test_an_override_that_matches_no_song_is_reported() -> None:
    typo = Override(action=OverrideAction.EXCLUDE, reason="intro", title="Forword")
    normalized = Override(action=OverrideAction.EXCLUDE, reason="intro", title="FOREWORD (2023 Remaster)")
    ranking = rank(
        track("Foreword", "Meteora", "2003-03-25"),
        track("Don't Stay", "Meteora", "2003-03-25"),
        overrides=(typo, normalized),
    )

    assert ranking.unmatched_overrides == (typo,)
    assert ranking.applied_overrides == (normalized,)
    assert song_titles(ranking) == ["Don't Stay"]


def test_include_also_beats_the_instrumental_flag_of_the_lyrics_source() -> None:
    from second_saddest_song.ranking import Lyrics, MusicalAttributes

    ranking = rank(
        track("Lost in the Echo", "LIVING THINGS", "2012-06-19", track_id="echo"),
        lyrics=(Lyrics("echo", None, True, "LRCLIB"),),  # a fonte marcou como instrumental por erro
        musical=(MusicalAttributes("echo", None, 0.4, 0.8, "ReccoBeats"),),
        overrides=(
            Override(
                action=OverrideAction.INCLUDE,
                reason="tem vocal; a LRCLIB marcou como instrumental por erro",
                title="Lost in the Echo",
            ),
        ),
    )

    assert song_titles(ranking) == ["Lost in the Echo"]
    assert ranking.songs[0].is_partial_score is True
    assert ranking.unmatched_overrides == ()
