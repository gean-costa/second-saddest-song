"""Regras do Catalogue: das Tracks brutas do Spotify às Songs elegíveis.

- Exclui as Tracks que não são composições de estúdio do Linkin Park.
- Agrupa as Tracks restantes em Songs (título normalizado e, de apoio, ISRC).
- Escolhe a Canonical Track: a de lançamento mais antigo dentro da Song.
- Atribui a Era de cada Song.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass

from second_saddest_song.config import ARTIST_NAME
from second_saddest_song.model import (
    Era,
    Exclusion,
    ExclusionReason,
    Override,
    OverrideAction,
    Song,
    Track,
    isrc_key,
)

# A primeira gravação com Emily Armstrong ("The Emptiness Machine") saiu nesta data.
# Toda inédita da época do Chester ("Lost", "Friendly Fire") foi lançada antes dela,
# então a data da Canonical Track separa quem canta. Uma inédita do Chester lançada
# depois dela seria marcada como Era da Emily: esse caso se resolve por Override.
EMILY_ERA_START = "2024-09-05"

# Qualificadores que só marcam a edição ou a participação, não a composição:
# "(Remastered 2020)", "- 2007 Remaster", "(Radio Edit)", "(feat. Kiiara)" etc.
_EDITION_QUALIFIER = re.compile(
    r"remaster|deluxe|bonus track|radio edit|single version|album version"
    r"|^\s*(?:feat\.?|ft\.?|featuring)\s",
    re.IGNORECASE,
)
# Um qualificador é o que vem entre parênteses/colchetes ou depois de " - ".
_QUALIFIER = re.compile(r"\s*(?:\(([^)]*)\)|\[([^\]]*)\]|\s-\s(.*)$)")


def _qualifier_text(match: re.Match[str]) -> str:
    return next(group for group in match.groups() if group is not None)


def _qualifiers(title: str) -> list[str]:
    return [_qualifier_text(match) for match in _QUALIFIER.finditer(title)]


def display_title(title: str) -> str:
    """O título da Song: o da Track sem os qualificadores de edição."""

    def strip(match: re.Match[str]) -> str:
        return "" if _EDITION_QUALIFIER.search(_qualifier_text(match)) else match.group(0)

    return _QUALIFIER.sub(strip, title).strip()


def base_title(title: str) -> str:
    """O título sem nenhum qualificador ("Faint (Live)" vira "faint"), para comparação."""
    return grouping_title(_QUALIFIER.sub("", title))


def grouping_title(title: str) -> str:
    """A chave de agrupamento: o título da Song sem diferenças de caixa e espaços."""
    text = display_title(title).casefold().replace("’", "'")
    return re.sub(r"\s+", " ", text).strip()


_UNKNOWN_DATE = ("9999", "99", "99")


def _date_parts(release_date: str) -> tuple[str, ...]:
    """As partes da data ("2003-03" vira ("2003", "03")); sem data, um "fim dos tempos"."""
    return tuple(release_date.split("-")) if release_date.strip() else _UNKNOWN_DATE


def _padded_date(release_date: str) -> str:
    """A data com as partes que faltam no fim do período ("2003" vira "2003-99-99")."""
    parts = _date_parts(release_date)
    return "-".join(parts + ("99",) * (3 - len(parts)))


def _by_release(tracks: Sequence[Track]) -> list[Track]:
    """Ordena as Tracks de uma Song do lançamento original para o mais recente.

    As datas são comparadas na menor precisão presente no grupo: se alguma tem
    só o ano ("2000"), "2000" e "2000-10-24" empatam, porque não dá para saber
    qual veio antes. No empate, o álbum vence o single; depois decidem a data
    completa (as vagas vão para o fim do período) e o ID. Uma Track sem data
    vai para o fim e não reduz a precisão do grupo.
    """
    precision = min(len(_date_parts(t.release_date)) for t in tracks)

    def key(track: Track) -> tuple[str, int, str, str]:
        coarse = "-".join(_date_parts(track.release_date)[:precision])
        album_first = 0 if track.album_type == "album" else 1
        return (coarse, album_first, _padded_date(track.release_date), track.id)

    return sorted(tracks, key=key)


def _has_word(texts: Iterable[str], pattern: str) -> bool:
    regex = re.compile(rf"\b(?:{pattern})\b", re.IGNORECASE)
    return any(regex.search(text) for text in texts)


def _title_or_album_marked(track: Track, title_marker: str, album_marker: str) -> bool:
    """Um qualificador do título ou o nome do álbum contém o marcador."""
    return _has_word(_qualifiers(track.title), title_marker) or _has_word(
        [track.album_name], album_marker
    )


_VOCALS_OR_INSTRUMENTAL_ONLY = r"a ?cc?app?ellas?|instrumentals?"


@dataclass(frozen=True)
class _Rule:
    reason: ExclusionReason
    applies: Callable[[Track], bool]


# A ordem importa: a primeira regra que se aplica dá o motivo.
_EXCLUSION_RULES: Sequence[_Rule] = (
    _Rule(
        ExclusionReason.COLLISION_COURSE,
        lambda t: _has_word([t.album_name], "collision course"),
    ),
    _Rule(
        ExclusionReason.NOT_MAIN_ARTIST,
        lambda t: t.album_group == "appears_on" or t.artists[:1] != (ARTIST_NAME,),
    ),
    _Rule(ExclusionReason.LIVE, lambda t: _title_or_album_marked(t, "live", "live")),
    _Rule(
        ExclusionReason.REMIX,
        lambda t: _title_or_album_marked(t, "remix|reanimation", "remix(?:es)?|reanimation"),
    ),
    _Rule(
        ExclusionReason.DEMO,
        lambda t: _title_or_album_marked(t, "demo|lpu", "demos?|lpu|lp underground"),
    ),
    # Intros e interlúdios ficam fora do Ranking (ver GLOSSARY.md); como o título
    # já os identifica, saem aqui mesmo. Só os marcados no título: os sem
    # marcador ("Foreword", "Wake") se resolvem por Override.
    _Rule(
        ExclusionReason.INTRO_OR_INTERLUDE,
        lambda t: _has_word([t.title], "intro|interlude"),
    ),
    # Versões só com a voz ou só com o instrumental de uma Song que já existe.
    # Uma instrumental original sem marcador ("Session") continua no Catalogue;
    # ela sai do Ranking por não ter letra (#5).
    _Rule(
        ExclusionReason.VOCALS_OR_INSTRUMENTAL_ONLY,
        lambda t: _title_or_album_marked(
            t, _VOCALS_OR_INSTRUMENTAL_ONLY, _VOCALS_OR_INSTRUMENTAL_ONLY
        ),
    ),
)
_RULE_ORDER = {rule.reason: position for position, rule in enumerate(_EXCLUSION_RULES)}


def _own_exclusion_reason(track: Track) -> ExclusionReason | None:
    for rule in _EXCLUSION_RULES:
        if rule.applies(track):
            return rule.reason
    return None


def override_matches_track(override: Override, track: Track) -> bool:
    if override.track_id is not None:
        return override.track_id == track.id
    assert override.title is not None
    return grouping_title(override.title) == grouping_title(track.title)


def override_matches_song(override: Override, song: Song) -> bool:
    return any(override_matches_track(override, track) for track in song.tracks)


def matching_overrides(
    overrides: Iterable[Override], actions: Iterable[OverrideAction], matches: Callable[[Override], bool]
) -> list[Override]:
    """Os Overrides com uma das ações que valem para o alvo, na ordem do arquivo."""
    wanted = set(actions)
    return [o for o in overrides if o.action in wanted and matches(o)]


# Os Overrides que tiram uma Song, e o motivo com que ela vai para as exclusões.
_SONG_REMOVING_ACTIONS = {
    OverrideAction.EXCLUDE: ExclusionReason.OVERRIDE,
    OverrideAction.INSTRUMENTAL: ExclusionReason.INSTRUMENTAL,
}


@dataclass(frozen=True)
class Catalogue:
    """As Songs elegíveis e as Tracks que ficaram de fora, com o motivo."""

    songs: tuple[Song, ...]
    exclusions: tuple[Exclusion, ...]
    applied_overrides: frozenset[Override] = frozenset()


def build_catalogue(tracks: Iterable[Track], overrides: Sequence[Override] = ()) -> Catalogue:
    """As regras do Catalogue, com os Overrides prevalecendo sobre elas.

    `include` traz de volta uma Track que as regras tinham excluído. `exclude`
    tira uma Song, e `instrumental` a classifica como instrumental (mesmo que ela
    tenha letra); nos dois casos, ela vai para as exclusões com o motivo escrito.
    """
    tracks = list(tracks)
    applied: set[Override] = set()

    def included_by_override(track: Track) -> bool:
        matching = matching_overrides(
            overrides, [OverrideAction.INCLUDE], lambda o: override_matches_track(o, track)
        )
        applied.update(matching)
        return bool(matching)

    own_reasons = {track.id: _own_exclusion_reason(track) for track in tracks}

    # Mesmo ISRC = mesma gravação. Um motivo que descreve a gravação (ao vivo,
    # remix, demo) vale para toda cópia dela, mesmo sem marcador. Um motivo que
    # descreve o lançamento (outro artista, Collision Course) não se propaga.
    inherited: dict[str, ExclusionReason] = {}
    for track in tracks:
        reason, isrc = own_reasons[track.id], isrc_key(track.isrc)
        if reason is None or isrc is None or not reason.describes_recording:
            continue
        current = inherited.get(isrc)
        if current is None or _RULE_ORDER[reason] < _RULE_ORDER[current]:
            inherited[isrc] = reason

    exclusions: list[Exclusion] = []
    included: list[Track] = []
    for track in tracks:
        isrc = isrc_key(track.isrc)
        reason = own_reasons[track.id] or (inherited.get(isrc) if isrc else None)
        if reason is not None and included_by_override(track):
            reason = None
        if reason is None:
            included.append(track)
        else:
            exclusions.append(Exclusion(track=track, reason=reason))

    songs: list[Song] = []
    for group in _group_into_songs(included):
        song = _song(group)
        removing = matching_overrides(
            overrides, _SONG_REMOVING_ACTIONS, lambda o: override_matches_song(o, song)
        )
        if removing:
            applied.update(removing)
            first = removing[0]
            exclusions.append(
                Exclusion(
                    song.canonical_track,
                    _SONG_REMOVING_ACTIONS[first.action],
                    override_reason=first.reason,
                )
            )
            continue
        songs.append(song)
    return Catalogue(
        songs=tuple(sorted(songs, key=lambda s: (grouping_title(s.title), s.title))),
        exclusions=tuple(sorted(exclusions, key=lambda e: (e.track.title, e.track.id))),
        applied_overrides=frozenset(applied),
    )


def _group_into_songs(tracks: Sequence[Track]) -> list[list[Track]]:
    """Tracks com o mesmo título de agrupamento ou o mesmo ISRC são a mesma Song.

    As duas chaves são transitivas (union-find): se A e B têm o mesmo título e
    B e C o mesmo ISRC, as três ficam juntas.
    """
    representative: dict[str, str] = {}

    def root(key: str) -> str:
        representative.setdefault(key, key)
        while representative[key] != key:
            representative[key] = representative[representative[key]]
            key = representative[key]
        return key

    def song_keys(track: Track) -> list[str]:
        isrc = isrc_key(track.isrc)
        return [f"title:{grouping_title(track.title)}"] + ([f"isrc:{isrc}"] if isrc else [])

    for track in tracks:
        first, *rest = song_keys(track)
        for key in rest:
            representative[root(key)] = root(first)

    groups: dict[str, list[Track]] = {}
    for track in tracks:
        groups.setdefault(root(song_keys(track)[0]), []).append(track)
    return list(groups.values())


def _song(tracks: list[Track]) -> Song:
    ordered = tuple(_by_release(tracks))
    canonical = ordered[0]
    return Song(
        title=display_title(canonical.title),
        canonical_track=canonical,
        tracks=ordered,
        era=Era.EMILY if _padded_date(canonical.release_date) >= EMILY_ERA_START else Era.CHESTER,
    )
