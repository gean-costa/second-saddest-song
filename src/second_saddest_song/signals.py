"""Os sinais de tristeza de cada Song."""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable
from dataclasses import replace

from second_saddest_song.model import (
    Exclusion,
    ExclusionReason,
    Lyrics,
    MusicalAttributes,
    Song,
    isrc_key,
)

Classifier = Callable[[str], float]
"""Recebe uma estrofe e devolve a probabilidade de "sadness"."""

# Ordem das fontes de cada sinal: a principal primeiro, a reserva depois (ADR 0001).
# Uma fonte fora da lista fica depois de todas.
MUSICAL_SOURCES = ("ReccoBeats", "Kaggle")
LYRICS_SOURCES = ("LRCLIB", "Genius")


def _source_rank(priority: tuple[str, ...], source: str) -> int:
    return priority.index(source) if source in priority else len(priority)


# O modelo de emoção aceita até 512 tokens. Em inglês, uma palavra de letra dá
# cerca de 1,3 token, então 200 palavras ficam com folga abaixo do limite.
MAX_STANZA_WORDS = 200


def musical_signal(attributes: MusicalAttributes) -> float:
    """Média de (1 − valence) e (1 − energy): triste é positividade baixa E energia baixa.

    Valence baixa com energia alta é raiva, não Sadness. O `mode` é ignorado.
    """
    return ((1 - attributes.valence) + (1 - attributes.energy)) / 2


def with_musical_signals(
    songs: Iterable[Song], attributes: Iterable[MusicalAttributes]
) -> tuple[Song, ...]:
    """Cada Song recebe o Musical Signal da sua Canonical Track, se houver atributos.

    As fontes são consultadas na ordem de MUSICAL_SOURCES. Em cada uma, a busca
    é pelo ID do Spotify da Canonical Track e, se ele não tiver atributos, pelo
    ISRC dela (outra cópia da mesma gravação).
    """
    ranks = len(MUSICAL_SOURCES) + 1
    by_track_id: list[dict[str, MusicalAttributes]] = [{} for _ in range(ranks)]
    by_isrc: list[dict[str, MusicalAttributes]] = [{} for _ in range(ranks)]
    # Ordem fixa: com várias cópias do mesmo ISRC, vence sempre a mesma.
    for item in sorted(attributes, key=lambda a: (a.spotify_track_id or "", a.isrc or "")):
        rank = _source_rank(MUSICAL_SOURCES, item.source)
        if item.spotify_track_id:
            by_track_id[rank].setdefault(item.spotify_track_id, item)
        key = isrc_key(item.isrc)
        if key:
            by_isrc[rank].setdefault(key, item)

    def attributes_for(song: Song) -> MusicalAttributes | None:
        canonical = song.canonical_track
        key = isrc_key(canonical.isrc)
        for rank in range(ranks):
            found = by_track_id[rank].get(canonical.id) or (by_isrc[rank].get(key) if key else None)
            if found is not None:
                return found
        return None

    def with_signal(song: Song) -> Song:
        found = attributes_for(song)
        if found is None:
            return song
        return replace(song, musical_signal=musical_signal(found), musical_source=found.source)

    return tuple(with_signal(song) for song in songs)


def stanzas(text: str) -> list[str]:
    """Os blocos separados por linha em branco, na ordem e com as repetições."""
    blocks = re.split(r"\n\s*\n", text.replace("\r\n", "\n"))
    return [block.strip() for block in blocks if block.strip()]


def _split_to_model_limit(stanza: str) -> list[str]:
    """Subdivide uma estrofe longa em pedaços de até MAX_STANZA_WORDS palavras.

    As linhas ficam inteiras sempre que cabem; só uma linha sozinha maior que o
    limite é cortada por palavras.
    """
    pieces: list[str] = []
    current: list[str] = []
    current_words = 0
    for line in stanza.splitlines():
        words = line.split()
        while len(words) > MAX_STANZA_WORDS:
            pieces.append(" ".join(words[:MAX_STANZA_WORDS]))
            words = words[MAX_STANZA_WORDS:]
        if current and current_words + len(words) > MAX_STANZA_WORDS:
            pieces.append("\n".join(current))
            current, current_words = [], 0
        if words:
            current.append(" ".join(words))
            current_words += len(words)
    if current:
        pieces.append("\n".join(current))
    return pieces


def lyrical_signal(text: str, classifier: Classifier) -> float | None:
    """Média da probabilidade de "sadness" por estrofe, ponderada pelo número de palavras.

    Cada repetição do refrão conta. Uma estrofe acima do limite do modelo é
    subdividida, e cada pedaço pesa pelo seu próprio tamanho.
    """
    weighted = [
        (classifier(piece), len(piece.split()))
        for stanza in stanzas(text)
        for piece in _split_to_model_limit(stanza)
    ]
    total = sum(size for _, size in weighted)
    if total == 0:
        return None
    return sum(probability * size for probability, size in weighted) / total


# O que a LRCLIB escreve no lugar da letra de uma faixa sem voz ("Session").
_INSTRUMENTAL_PLACEHOLDERS = {"instrumental"}


def has_usable_lyrics(lyrics: Lyrics) -> bool:
    """A fonte trouxe a letra, ou disse que não há letra (instrumental)."""
    return bool(lyrics.text and lyrics.text.strip()) or lyrics.instrumental


def is_instrumental(lyrics: Lyrics) -> bool:
    """A fonte marcou como instrumental ou pôs só um aviso no lugar da letra."""
    if lyrics.instrumental:
        return True
    text = (lyrics.text or "").strip().strip("[]()").strip().casefold()
    return text in _INSTRUMENTAL_PLACEHOLDERS


def with_lyrical_signals(
    songs: Iterable[Song],
    lyrics: Iterable[Lyrics],
    classifier: Classifier,
    kept_by_override: Callable[[Song], bool] = lambda song: False,
) -> tuple[tuple[Song, ...], tuple[Exclusion, ...]]:
    """Cada Song recebe o Lyrical Signal da letra da sua Canonical Track.

    Uma Song cuja letra a fonte diz não existir (instrumental) sai do Ranking,
    a menos que um Override `include` a mantenha (`kept_by_override`).
    Uma Song cuja letra não foi encontrada fica, só sem Lyrical Signal.
    """
    # Com letra em mais de uma fonte, vale a de LYRICS_SOURCES que vier primeiro.
    # Uma entrada sem texto (e não instrumental) não conta: dá lugar à reserva.
    by_track_id: dict[str, Lyrics] = {}
    for item in sorted(lyrics, key=lambda i: _source_rank(LYRICS_SOURCES, i.source)):
        if has_usable_lyrics(item):
            by_track_id.setdefault(item.spotify_track_id, item)
    kept: list[Song] = []
    excluded: list[Exclusion] = []
    for song in songs:
        found = by_track_id.get(song.canonical_track.id)
        if found is not None and is_instrumental(found) and not kept_by_override(song):
            excluded.append(Exclusion(song.canonical_track, ExclusionReason.INSTRUMENTAL))
            continue
        if found is not None and found.text:
            signal = lyrical_signal(found.text, classifier)
            if signal is not None:
                song = replace(song, lyrical_signal=signal, lyrical_source=found.source)
        kept.append(song)
    return tuple(kept), tuple(excluded)
