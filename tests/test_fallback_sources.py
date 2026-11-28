import pytest

from second_saddest_song.ranking import Lyrics, MusicalAttributes

from tests.builders import rank, track

# Textos inventados: o classificador falso devolve a probabilidade escrita.
PRIMARY_TEXT = "0.9"
RESERVE_TEXT = "0.1"


def read_back(stanza: str) -> float:
    return float(stanza)


def attributes(source: str, level: float) -> MusicalAttributes:
    return MusicalAttributes("numb", None, valence=level, energy=level, source=source)


def test_with_data_in_both_sources_the_primary_one_wins() -> None:
    numb = track("Numb", "Meteora", "2003-03-25", track_id="numb")
    reserve_first = rank(
        numb,
        musical=(attributes("Kaggle", 0.8), attributes("ReccoBeats", 0.2)),
        lyrics=(
            Lyrics("numb", RESERVE_TEXT, False, "Genius"),
            Lyrics("numb", PRIMARY_TEXT, False, "LRCLIB"),
        ),
        classifier=read_back,
    )

    song = reserve_first.songs[0]
    assert song.musical_signal == pytest.approx(0.8)
    assert song.musical_source == "ReccoBeats"
    assert song.lyrical_signal == pytest.approx(0.9)
    assert song.lyrical_source == "LRCLIB"


def test_with_data_only_in_the_reserve_it_is_used_and_recorded_as_the_source() -> None:
    ranking = rank(
        track("Numb", "Meteora", "2003-03-25", track_id="numb"),
        musical=(attributes("Kaggle", 0.4),),
        lyrics=(Lyrics("numb", RESERVE_TEXT, False, "Genius"),),
        classifier=read_back,
    )

    song = ranking.songs[0]
    assert song.musical_signal == pytest.approx(0.6)
    assert song.musical_source == "Kaggle"
    assert song.lyrical_signal == pytest.approx(0.1)
    assert song.lyrical_source == "Genius"


def test_a_primary_entry_without_lyric_text_gives_way_to_the_reserve() -> None:
    ranking = rank(
        track("Numb", "Meteora", "2003-03-25", track_id="numb"),
        musical=(attributes("ReccoBeats", 0.5),),
        lyrics=(
            Lyrics("numb", None, False, "LRCLIB"),  # encontrada, mas sem texto
            Lyrics("numb", RESERVE_TEXT, False, "Genius"),
        ),
        classifier=read_back,
    )

    song = ranking.songs[0]
    assert song.lyrical_signal == pytest.approx(0.1)
    assert song.lyrical_source == "Genius"
