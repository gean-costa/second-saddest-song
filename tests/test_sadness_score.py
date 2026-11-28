import pytest

from second_saddest_song.ranking import Lyrics, MusicalAttributes, Ranking, Track

from tests.builders import rank, track


def signals_for(
    canonical: Track, *, musical: float | None = None, lyrical: float | None = None
) -> tuple[tuple[MusicalAttributes, ...], tuple[Lyrics, ...]]:
    """Atributos e letra que produzem exatamente o Musical e o Lyrical Signal pedidos.

    Musical Signal = média de (1 − valence) e (1 − energy): valence = energy = 1 − sinal.
    Lyrical Signal: a letra é o próprio sinal escrito, e o classificador o lê de volta.
    """
    attributes = (
        ()
        if musical is None
        else (MusicalAttributes(canonical.id, None, 1 - musical, 1 - musical, "ReccoBeats"),)
    )
    lyrics = () if lyrical is None else (Lyrics(canonical.id, f"{lyrical}", False, "LRCLIB"),)
    return attributes, lyrics


def read_back(stanza: str) -> float:
    return float(stanza)


def ranking_of(
    *tracks: tuple[Track, float | None, float | None], weights: float = 0.5
) -> Ranking:
    musical: tuple[MusicalAttributes, ...] = ()
    lyrics: tuple[Lyrics, ...] = ()
    for canonical, m, l in tracks:
        attributes, text = signals_for(canonical, musical=m, lyrical=l)
        musical += attributes
        lyrics += text
    return rank(
        *(t for t, _, _ in tracks),
        musical=musical,
        lyrics=lyrics,
        classifier=read_back,
        weights=weights,
    )


def order(ranking: Ranking) -> list[str]:
    return [song.title for song in ranking.songs]


def test_the_weight_sets_the_mix_of_the_signals_and_can_change_the_order() -> None:
    loud_but_sad_sound = track("Faint", "Meteora", "2003-03-25")
    quiet_but_sad_words = track("My December", "Hybrid Theory (Special Edition)", "2001-01-01")
    songs = ((loud_but_sad_sound, 0.9, 0.1), (quiet_but_sad_words, 0.2, 0.6))

    balanced = ranking_of(*songs, weights=0.5)
    lyrics_heavy = ranking_of(*songs, weights=0.2)

    # 0,5·0,9 + 0,5·0,1 = 0,50 contra 0,5·0,2 + 0,5·0,6 = 0,40
    assert order(balanced) == ["Faint", "My December"]
    assert balanced.songs[0].sadness_score == pytest.approx(0.50)
    # 0,2·0,9 + 0,8·0,1 = 0,26 contra 0,2·0,2 + 0,8·0,6 = 0,52
    assert order(lyrics_heavy) == ["My December", "Faint"]
    assert lyrics_heavy.songs[0].sadness_score == pytest.approx(0.52)


def test_a_song_with_one_signal_gets_a_partial_score_and_one_with_none_is_excluded() -> None:
    only_sound = track("Lost", "Meteora 20th Anniversary Edition", "2023-02-10")
    only_words = track("Friendly Fire", "Papercuts", "2024-02-23")
    both = track("Numb", "Meteora", "2003-03-25")
    nothing = track("Fighting Myself", "Meteora 20th Anniversary Edition", "2023-03-24")

    ranking = ranking_of(
        (only_sound, 0.7, None), (only_words, None, 0.6), (both, 0.4, 0.2), (nothing, None, None)
    )

    by_title = {song.title: song for song in ranking.songs}
    assert order(ranking) == ["Lost", "Friendly Fire", "Numb"]
    assert by_title["Lost"].sadness_score == pytest.approx(0.7)
    assert by_title["Lost"].is_partial_score is True
    assert by_title["Friendly Fire"].sadness_score == pytest.approx(0.6)
    assert by_title["Friendly Fire"].is_partial_score is True
    assert by_title["Numb"].sadness_score == pytest.approx(0.3)
    assert by_title["Numb"].is_partial_score is False
    assert {e.track.title: e.reason for e in ranking.exclusions} == {
        "Fighting Myself": "sem Musical Signal nem Lyrical Signal"
    }


def test_ties_are_broken_by_title_whatever_the_input_order() -> None:
    songs = [
        (track("Numb", "Meteora", "2003-03-25"), 0.5, 0.5),
        (track("Faint", "Meteora", "2003-03-25"), 0.5, 0.5),
        (track("Easier to Run", "Meteora", "2003-03-25"), 0.5, 0.5),
    ]

    assert order(ranking_of(*songs)) == ["Easier to Run", "Faint", "Numb"]
    assert order(ranking_of(*reversed(songs))) == ["Easier to Run", "Faint", "Numb"]


def test_the_second_saddest_song_is_the_one_in_position_two() -> None:
    ranking = ranking_of(
        (track("Numb", "Meteora", "2003-03-25"), 0.3, 0.3),
        (track("Leave Out All the Rest", "Minutes to Midnight", "2007-05-14"), 0.9, 0.9),
        (track("Shadow of the Day", "Minutes to Midnight", "2007-05-14"), 0.8, 0.8),
    )

    assert ranking.second_saddest_song is not None
    assert ranking.second_saddest_song.title == "Shadow of the Day"
    assert ranking_of((track("Numb", "Meteora", "2003-03-25"), 0.3, 0.3)).second_saddest_song is None
