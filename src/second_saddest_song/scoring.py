"""Sadness Score de cada Song e a ordem do Ranking."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import replace

from second_saddest_song.model import Exclusion, ExclusionReason, Song

# Scores que diferem só por ruído de ponto flutuante contam como empate.
_SCORE_DIGITS = 9


def sadness_score(song: Song, musical_weight: float) -> tuple[float, bool] | None:
    """O Sadness Score e se ele é um Partial Score.

    Com os dois sinais: w · Musical Signal + (1 − w) · Lyrical Signal.
    Com um só: esse sinal, marcado como Partial Score. Sem nenhum: None.
    """
    musical, lyrical = song.musical_signal, song.lyrical_signal
    if musical is not None and lyrical is not None:
        return musical_weight * musical + (1 - musical_weight) * lyrical, False
    if musical is not None:
        return musical, True
    if lyrical is not None:
        return lyrical, True
    return None


def scored_and_ordered(
    songs: Iterable[Song], musical_weight: float
) -> tuple[tuple[Song, ...], tuple[Exclusion, ...]]:
    """As Songs com Sadness Score, da mais triste para a menos triste.

    O desempate é pelo título, então a ordem não depende da ordem de entrada.
    Uma Song sem nenhum dos dois sinais sai do Ranking com o motivo registrado.
    """
    if not 0.0 <= musical_weight <= 1.0:
        raise ValueError(f"O peso do Musical Signal deve estar entre 0 e 1: {musical_weight}")

    scored: list[Song] = []
    excluded: list[Exclusion] = []
    for song in songs:
        result = sadness_score(song, musical_weight)
        if result is None:
            excluded.append(Exclusion(song.canonical_track, ExclusionReason.NO_SIGNAL))
            continue
        score, partial = result
        scored.append(replace(song, sadness_score=score, is_partial_score=partial))

    def saddest_first(song: Song) -> tuple[float, str, str]:
        assert song.sadness_score is not None
        return (-round(song.sadness_score, _SCORE_DIGITS), song.title.casefold(), song.title)

    return tuple(sorted(scored, key=saddest_first)), tuple(excluded)
