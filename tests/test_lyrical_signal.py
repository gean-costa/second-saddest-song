import pytest

from second_saddest_song.ranking import Lyrics, MusicalAttributes

from tests.builders import rank, track

# Textos inventados: nenhuma letra real entra em arquivos versionados.
CHORUS = "the grey rain keeps falling on me"  # 7 palavras
VERSE = "we walk along the road"  # 5 palavras


def lyrics(track_id: str, text: str | None, *, instrumental: bool = False) -> Lyrics:
    return Lyrics(spotify_track_id=track_id, text=text, instrumental=instrumental, source="LRCLIB")


def sad_chorus_only(stanza: str) -> float:
    return 1.0 if stanza == CHORUS else 0.0


def test_lyrical_signal_is_the_stanza_mean_weighted_by_size_and_repeats_count() -> None:
    ranking = rank(
        track("In the End", "Hybrid Theory", "2000-10-24", track_id="end"),
        lyrics=(lyrics("end", f"{CHORUS}\n\n{VERSE}\n\n{CHORUS}\n"),),
        classifier=sad_chorus_only,
    )

    song = ranking.songs[0]
    # refrão (7 palavras) duas vezes com 1,0 e a estrofe (5 palavras) com 0,0:
    # (7 + 0 + 7) / (7 + 5 + 7) = 14 / 19
    assert song.lyrical_signal == pytest.approx(14 / 19)
    assert song.lyrical_source == "LRCLIB"


def test_a_stanza_longer_than_the_model_limit_is_split_before_classification() -> None:
    from second_saddest_song.signals import MAX_STANZA_WORDS

    long_stanza = "\n".join(["a long line written for this test"] * MAX_STANZA_WORDS)  # 7× o limite

    def sad_only_within_limit(stanza: str) -> float:
        return 1.0 if len(stanza.split()) <= MAX_STANZA_WORDS else 0.0

    ranking = rank(
        track("One More Light", "One More Light", "2017-05-19", track_id="oml"),
        lyrics=(lyrics("oml", long_stanza),),
        classifier=sad_only_within_limit,
    )

    assert ranking.songs[0].lyrical_signal == pytest.approx(1.0)


def test_instrumental_songs_leave_the_ranking_and_songs_whose_lyrics_were_not_found_stay() -> None:
    ranking = rank(
        track("Session", "Meteora", "2003-03-25", track_id="session"),
        track("Wake", "Minutes to Midnight", "2007-05-14", track_id="wake"),
        track("Numb", "Meteora", "2003-03-25", track_id="numb"),
        track("Lost", "Meteora 20th Anniversary Edition", "2023-02-10", track_id="lost"),
        lyrics=(
            lyrics("session", "Instrumental\r\n"),  # o que a LRCLIB devolve para "Session"
            lyrics("wake", None, instrumental=True),
            lyrics("numb", "a placeholder verse with some words"),
        ),
        # "Lost" fica sem letra; com o Musical Signal, continua no Ranking.
        musical=(MusicalAttributes("lost", None, 0.5, 0.5, "ReccoBeats"),),
    )

    assert sorted(song.title for song in ranking.songs) == ["Lost", "Numb"]
    assert {e.track.title: e.reason for e in ranking.exclusions} == {
        "Session": "instrumental",
        "Wake": "instrumental",
    }
    lost = next(song for song in ranking.songs if song.title == "Lost")
    assert lost.lyrical_signal is None  # sem letra encontrada não é instrumental
