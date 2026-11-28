"""As duas checagens que dizem se dá para confiar na resposta.

- Sensibilidade aos pesos: a Second Saddest Song muda quando o peso muda?
- Lista de referência: as Songs esperadas como tristes ficam no topo, e as
  não tristes ficam fora dele?
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass

from second_saddest_song.catalogue import base_title, grouping_title
from second_saddest_song.model import ExclusionReason
from second_saddest_song.ranking import Exclusion, Ranking, Song
from second_saddest_song.reference import ReferenceList

TOP = 10

# Motivos que dizem respeito à Song inteira: valem mais que o de uma cópia
# (ex.: uma versão ao vivo) quando a mesma Song aparece em várias exclusões.
_SONG_LEVEL_REASONS = {
    ExclusionReason.OVERRIDE,
    ExclusionReason.INSTRUMENTAL,
    ExclusionReason.NO_SIGNAL,
    ExclusionReason.INTRO_OR_INTERLUDE,
}


@dataclass(frozen=True)
class Sensitivity:
    """A #2 em cada peso do Musical Signal, na ordem em que os pesos foram dados."""

    second_by_weight: tuple[tuple[float, Song | None], ...]

    @property
    def weights_without_second(self) -> tuple[float, ...]:
        """Pesos em que o Ranking não chega a ter uma #2."""
        return tuple(w for w, song in self.second_by_weight if song is None)

    @property
    def is_stable(self) -> bool:
        """A mesma Song (pelo título) é a #2 em todos os pesos."""
        titles = {song.title if song else None for _, song in self.second_by_weight}
        return len(titles) == 1 and None not in titles


def sensitivity(rankings: Mapping[float, Ranking]) -> Sensitivity:
    return Sensitivity(
        second_by_weight=tuple((w, r.second_saddest_song) for w, r in rankings.items())
    )


@dataclass(frozen=True)
class ReferenceEntry:
    title: str
    expected_sad: bool
    position: int | None  # None: fora do Ranking
    absence_reason: str | None = None  # por que está fora do Ranking

    @property
    def contradicts_expectation(self) -> bool:
        """No Ranking, uma triste fora do top 10 ou uma não triste dentro dele.

        Uma Song fora do Ranking não tem posição para contrariar: ela é
        indicada à parte, com o motivo.
        """
        if self.position is None:
            return False
        return (self.position <= TOP) != self.expected_sad


def reference_check(ranking: Ranking, reference: ReferenceList) -> tuple[ReferenceEntry, ...]:
    """A posição de cada Song da lista de referência no Ranking.

    A comparação é pelo título normalizado. Uma Song fora do Ranking vem com
    o motivo da exclusão ou, se não aparece em lugar nenhum, como não encontrada.
    """
    positions = {grouping_title(s.title): n for n, s in enumerate(ranking.songs, start=1)}
    by_title = _exclusions_by(ranking.exclusions, grouping_title)
    by_base_title = _exclusions_by(ranking.exclusions, base_title)

    def entry(title: str, expected_sad: bool) -> ReferenceEntry:
        position = positions.get(grouping_title(title))
        if position is not None:
            return ReferenceEntry(title, expected_sad, position)
        # Primeiro a exclusão com o mesmo título; senão, uma versão dele
        # ("Faint (Live)"), para dizer por que a Song não está no Ranking.
        exclusion = by_title.get(grouping_title(title)) or by_base_title.get(base_title(title))
        reason = exclusion.description if exclusion else "não encontrada no Catalogue"
        return ReferenceEntry(title, expected_sad, None, reason)

    return tuple(
        [entry(t, True) for t in reference.sad] + [entry(t, False) for t in reference.not_sad]
    )


def _exclusions_by(
    exclusions: tuple[Exclusion, ...], key: Callable[[str], str]
) -> dict[str, Exclusion]:
    """A exclusão mais relevante para cada título: a da Song inteira vence a de uma cópia."""
    chosen: dict[str, Exclusion] = {}
    for exclusion in exclusions:
        k = key(exclusion.track.title)
        current = chosen.get(k)
        if current is None or (
            exclusion.reason in _SONG_LEVEL_REASONS and current.reason not in _SONG_LEVEL_REASONS
        ):
            chosen[k] = exclusion
    return chosen
