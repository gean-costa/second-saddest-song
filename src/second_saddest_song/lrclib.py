"""Coleta das letras na LRCLIB (ver ADR 0001).

As letras têm direitos autorais: ficam **só** no SQLite local (fora do git) e
em memória. Nunca são escritas no relatório nem em nenhum arquivo versionado.

A API é pública e sem autenticação. O endpoint `get` procura uma gravação
pelo título, pelo artista e, opcionalmente, pelo álbum e pela duração (com
tolerância de cerca de 2 s); responde 404 quando não encontra. A busca é feita
para a Canonical Track de cada Song, em três tentativas, da mais exata para a
mais solta: com álbum e duração, só com duração e só com título e artista.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Iterable, Iterator
from typing import TYPE_CHECKING, Any

import httpx

from second_saddest_song.config import ARTIST_NAME
from second_saddest_song.model import Lyrics, Track
from second_saddest_song.retry import RetryingSender
from second_saddest_song.signals import has_usable_lyrics

if TYPE_CHECKING:
    from second_saddest_song.store import RawStore

SOURCE = "lrclib"
SOURCE_NAME = "LRCLIB"
API_BASE = "https://lrclib.net/api/"
# A LRCLIB pede um User-Agent que identifique o cliente.
USER_AGENT = "lyrics-sadness-analysis/0.1 (python-httpx)"
# A LRCLIB não informa o limite de taxa: um intervalo curto entre as
# requisições evita sobrecarregar um serviço comunitário.
MIN_INTERVAL_SECONDS = 0.3


def track_resource(spotify_track_id: str) -> str:
    return f"lyrics/spotify/{spotify_track_id}"


def queries(track: Track) -> list[dict[str, str]]:
    """As tentativas de busca, da mais exata para a mais solta."""
    base = {"artist_name": ARTIST_NAME, "track_name": track.title}
    attempts: list[dict[str, str]] = []
    if track.duration_ms:
        duration = str(round(track.duration_ms / 1000))
        attempts.append({**base, "album_name": track.album_name, "duration": duration})
        attempts.append({**base, "duration": duration})
    attempts.append(base)
    return attempts


class LrclibClient:
    def __init__(
        self,
        http: httpx.Client | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._http = http or httpx.Client(
            timeout=30.0, headers={"User-Agent": USER_AGENT}
        )
        self._sender = RetryingSender(sleep=sleep, min_interval_seconds=MIN_INTERVAL_SECONDS)

    @property
    def requests_made(self) -> int:
        return self._sender.requests_made

    def close(self) -> None:
        self._http.close()

    def get(self, params: dict[str, str]) -> dict[str, Any]:
        """A resposta bruta de `get`: o status e o corpo (o 404 também é guardado)."""
        response = self._sender.send(
            lambda: self._http.get(API_BASE + "get", params=params), accept=(404,)
        )
        return {"query": params, "status": response.status_code, "body": response.json()}


def fetch_lyrics(
    store: RawStore,
    canonical_tracks: Iterable[Track],
    client_factory: Callable[[], LrclibClient],
    refresh: bool = False,
) -> tuple[int, int]:
    """Grava no SQLite as respostas da LRCLIB para cada Canonical Track.

    Para cada Track, tenta as buscas em ordem até uma encontrar a gravação, e
    guarda todas as tentativas feitas. Sem `refresh`, não busca de novo o que
    já foi buscado (inclusive o que não foi encontrado). Devolve (Tracks com
    letra ou marcadas como instrumentais, requisições feitas).
    """
    client: LrclibClient | None = None
    found = 0
    try:
        for track in canonical_tracks:
            resource = track_resource(track.id)
            body = None if refresh else store.get(SOURCE, resource)
            if body is None:
                if client is None:
                    client = client_factory()
                attempts = []
                for params in queries(track):
                    attempt = client.get(params)
                    attempts.append(attempt)
                    if attempt["status"] == 200:
                        break
                body = {"attempts": attempts}
                store.put(SOURCE, resource, body)
            if _found_recording(body) is not None:
                found += 1
    finally:
        if client is not None:
            client.close()
    return found, (client.requests_made if client is not None else 0)


def _found_recording(body: dict[str, Any]) -> dict[str, Any] | None:
    for attempt in body.get("attempts", []):
        if attempt.get("status") == 200:
            result: dict[str, Any] = attempt.get("body") or {}
            return result
    return None


def track_ids_with_lyrics(store: RawStore) -> set[str]:
    """As Tracks para as quais a LRCLIB trouxe letra (ou disse que é instrumental)."""
    return {
        item.spotify_track_id
        for item in lyrics(store.records(SOURCE))
        if has_usable_lyrics(item)
    }


def lyrics(records: Iterable[tuple[str, dict[str, Any]]]) -> Iterator[Lyrics]:
    """As letras guardadas, prontas para o snapshot (só em memória)."""
    prefix = track_resource("")
    for resource, body in records:
        if not resource.startswith(prefix):
            continue
        result = _found_recording(body)
        if result is None:
            continue
        yield Lyrics(
            spotify_track_id=resource.removeprefix(prefix),
            text=result.get("plainLyrics"),
            instrumental=bool(result.get("instrumental")),
            source=SOURCE_NAME,
        )
