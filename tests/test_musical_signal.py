import pytest

from second_saddest_song.ranking import MusicalAttributes

from tests.builders import rank, track


def attributes(track_id: str, valence: float, energy: float) -> MusicalAttributes:
    return MusicalAttributes(
        spotify_track_id=track_id, isrc=None, valence=valence, energy=energy, source="ReccoBeats"
    )


def test_low_valence_and_low_energy_is_more_musically_sad_than_low_valence_and_high_energy() -> None:
    ranking = rank(
        track("My December", "Hybrid Theory (Special Edition)", "2001-01-01", track_id="december"),
        track("Faint", "Meteora", "2003-03-25", track_id="faint"),
        musical=(
            attributes("december", valence=0.2, energy=0.3),
            attributes("faint", valence=0.2, energy=0.9),
        ),
    )

    signals = {song.title: song.musical_signal for song in ranking.songs}
    assert signals["My December"] == pytest.approx(0.75)  # média de 0,8 e 0,7
    assert signals["Faint"] == pytest.approx(0.45)  # média de 0,8 e 0,1
    assert ranking.songs[0].musical_source == "ReccoBeats"


def test_a_song_without_musical_attributes_gets_no_musical_signal() -> None:
    ranking = rank(
        track("Numb", "Meteora", "2003-03-25", track_id="numb"),
        track("Lost", "Meteora 20th Anniversary Edition", "2023-02-10", track_id="lost"),
        musical=(attributes("numb", valence=0.3, energy=0.6),),
    )

    lost = next(song for song in ranking.songs if song.title == "Lost")
    assert lost.musical_signal is None
    assert lost.musical_source is None


def test_attributes_are_found_by_the_canonical_track_isrc_when_its_id_is_unknown() -> None:
    ranking = rank(
        track("In the End", "Hybrid Theory", "2000-10-24", isrc="USWB10002407", track_id="original"),
        musical=(
            MusicalAttributes(
                spotify_track_id="some-other-copy",
                isrc="uswb10002407",
                valence=0.4,
                energy=0.8,
                source="ReccoBeats",
            ),
        ),
    )

    assert ranking.songs[0].musical_signal == pytest.approx(0.4)
