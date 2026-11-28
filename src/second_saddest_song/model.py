"""Os tipos do domínio, com os nomes do GLOSSARY.md."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class Era(StrEnum):
    """A fase da banda, definida por quem canta."""

    CHESTER = "Chester Bennington"
    EMILY = "Emily Armstrong"


def isrc_key(isrc: str | None) -> str | None:
    """O ISRC em forma comparável (fontes diferentes variam caixa e espaços)."""
    return isrc.strip().upper() if isrc and isrc.strip() else None


@dataclass(frozen=True)
class Track:
    """Uma gravação publicada no Spotify (um item de um álbum)."""

    id: str
    title: str
    isrc: str | None
    release_date: str
    album_id: str
    album_name: str
    album_type: str
    album_group: str
    artists: tuple[str, ...]
    duration_ms: int | None = None


@dataclass(frozen=True)
class MusicalAttributes:
    """Os atributos de áudio de uma gravação, como uma fonte externa os informou.

    Identificados pelo ID do Spotify da Track e/ou pelo ISRC da gravação.
    """

    spotify_track_id: str | None
    isrc: str | None
    valence: float
    energy: float
    source: str


@dataclass(frozen=True)
class Lyrics:
    """A letra de uma gravação, como uma fonte externa a informou.

    Fica só no SQLite local e em memória: nunca vai para o git nem para o relatório.
    """

    spotify_track_id: str
    text: str | None
    instrumental: bool
    source: str


@dataclass(frozen=True)
class Snapshot:
    """Tudo o que foi coletado, montado em memória a partir do Store."""

    tracks: tuple[Track, ...] = ()
    musical_attributes: tuple[MusicalAttributes, ...] = ()
    lyrics: tuple[Lyrics, ...] = ()


@dataclass(frozen=True)
class Song:
    """Uma composição, contada uma vez só, com todas as Tracks que a representam."""

    title: str
    canonical_track: Track
    tracks: tuple[Track, ...]
    era: Era
    musical_signal: float | None = None
    musical_source: str | None = None
    lyrical_signal: float | None = None
    lyrical_source: str | None = None
    sadness_score: float | None = None
    is_partial_score: bool = False  # o Sadness Score usa só um dos sinais


class ExclusionReason(StrEnum):
    """Por que uma Track ficou fora do Catalogue ou uma Song ficou fora do Ranking."""

    COLLISION_COURSE = "Collision Course"
    NOT_MAIN_ARTIST = "Linkin Park não é o artista principal"
    LIVE = "ao vivo"
    REMIX = "remix"
    DEMO = "demo"
    VOCALS_OR_INSTRUMENTAL_ONLY = "a cappella ou instrumental"
    INTRO_OR_INTERLUDE = "intro ou interlúdio"
    INSTRUMENTAL = "instrumental"
    NO_SIGNAL = "sem Musical Signal nem Lyrical Signal"
    OVERRIDE = "Override"

    @property
    def describes_recording(self) -> bool:
        """Se o motivo é da gravação (vale para toda cópia com o mesmo ISRC)
        ou só do lançamento em que ela apareceu.

        A cappella e instrumental não se propagam: toda versão assim já vem
        marcada no título ou no álbum, e uma instrumental com o ISRC da original
        por erro de cadastro tiraria a original do Catalogue.
        """
        return self in (ExclusionReason.LIVE, ExclusionReason.REMIX, ExclusionReason.DEMO)


class OverrideAction(StrEnum):
    INCLUDE = "include"
    EXCLUDE = "exclude"
    INSTRUMENTAL = "instrumental"


@dataclass(frozen=True)
class Override:
    """Uma correção manual, com motivo, que prevalece sobre as regras automáticas.

    Identifica a Song pelo título (comparado já normalizado) ou por um ID de Track.
    """

    action: OverrideAction
    reason: str
    title: str | None = None
    track_id: str | None = None

    def __post_init__(self) -> None:
        if (self.title is None) == (self.track_id is None):
            raise ValueError("Um Override identifica a Song por `title` ou por `track_id` (exatamente um dos dois).")
        if not self.reason.strip():
            raise ValueError("Um Override precisa de `reason`.")

    @property
    def target(self) -> str:
        return f'"{self.title}"' if self.title is not None else f"Track {self.track_id}"


@dataclass(frozen=True)
class Exclusion:
    """Uma Track que ficou fora do Catalogue (ou uma Song que ficou fora do
    Ranking, registrada pela sua Canonical Track), com o motivo."""

    track: Track
    reason: ExclusionReason
    override_reason: str | None = None  # o motivo escrito, quando a exclusão veio de um Override

    @property
    def description(self) -> str:
        return f"{self.reason}: {self.override_reason}" if self.override_reason else str(self.reason)
