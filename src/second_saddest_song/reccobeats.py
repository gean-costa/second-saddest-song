"""Coleta de `valence` e `energy` na ReccoBeats (ver ADR 0001).

A API é pública e sem autenticação. O endpoint `audio-features` aceita até 40
IDs por requisição, e cada ID pode ser um ID do Spotify ou um ISRC. IDs sem
dados são omitidos da resposta, sem erro.

Cada resposta é guardada inteira no SQLite, como chegou. Além dela, cada ID
consultado ganha um registro com os itens que a resposta trouxe para ele (ou
nenhum). Assim, uma nova execução sabe o que já foi perguntado, inclusive o que
não tinha dados, e não pergunta de novo.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Iterable, Iterator, Sequence
from typing import TYPE_CHECKING, Any

import httpx

from second_saddest_song.model import MusicalAttributes, Track, isrc_key
from second_saddest_song.retry import RetryingSender

if TYPE_CHECKING:
    from second_saddest_song.store import RawStore

SOURCE = "reccobeats"
SOURCE_NAME = "ReccoBeats"
API_BASE = "https://api.reccobeats.com/v1/"
BATCH_SIZE = 40
# A ReccoBeats não informa o limite de taxa: um intervalo curto entre as
# requisições evita sobrecarregar um serviço gratuito.
MIN_INTERVAL_SECONDS = 0.5


def batch_resource(ids: Sequence[str]) -> str:
    return "audio-features?ids=" + ",".join(ids)


def by_track_id_resource(spotify_track_id: str) -> str:
    return f"audio-features/spotify/{spotify_track_id}"


def by_isrc_resource(isrc: str) -> str:
    return f"audio-features/isrc/{isrc}"


def _spotify_id(item: dict[str, Any]) -> str | None:
    href = item.get("href") or ""
    return href.rsplit("/", 1)[-1] if "open.spotify.com/track/" in href else None


class ReccoBeatsClient:
    def __init__(
        self,
        http: httpx.Client | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._http = http or httpx.Client(timeout=30.0)
        self._sender = RetryingSender(sleep=sleep, min_interval_seconds=MIN_INTERVAL_SECONDS)

    @property
    def requests_made(self) -> int:
        return self._sender.requests_made

    def close(self) -> None:
        self._http.close()

    def audio_features(self, ids: Sequence[str]) -> dict[str, Any]:
        """A resposta bruta de `audio-features` para até 40 IDs."""
        response = self._sender.send(
            lambda: self._http.get(API_BASE + "audio-features", params={"ids": ",".join(ids)})
        )
        body: dict[str, Any] = response.json()
        return body


def _has_attributes(item: dict[str, Any]) -> bool:
    return item.get("valence") is not None and item.get("energy") is not None


def _answered_with_attributes(store: RawStore, resource: str | None) -> bool:
    """Se a pergunta guardada em `resource` trouxe valence e energy."""
    body = store.get(SOURCE, resource) if resource else None
    return any(_has_attributes(item) for item in (body or {}).get("content", []))


def _batches(values: Sequence[str]) -> Iterator[Sequence[str]]:
    for start in range(0, len(values), BATCH_SIZE):
        yield values[start : start + BATCH_SIZE]


def fetch_audio_features(
    store: RawStore,
    tracks: Iterable[Track],
    client_factory: Callable[[], ReccoBeatsClient],
    refresh: bool = False,
) -> tuple[int, int]:
    """Grava no SQLite os atributos de áudio de cada Track, pelo ID ou pelo ISRC.

    Primeiro pergunta pelos IDs do Spotify. Para as Tracks que vieram sem dados,
    pergunta pelo ISRC. Sem `refresh`, não pergunta de novo o que já foi
    perguntado. Devolve (Tracks com atributos, requisições feitas).
    """
    tracks = list(tracks)
    client: ReccoBeatsClient | None = None

    def ask_what_was_not_asked(
        resources: dict[str, str], answer_to: Callable[[dict[str, Any]], str | None]
    ) -> None:
        """Pergunta, em lotes, os IDs ainda sem resposta guardada.

        `resources` mapeia cada ID ao recurso onde fica a resposta para ele;
        `answer_to` diz a qual ID consultado um item da resposta corresponde.
        """
        nonlocal client
        pending = sorted(
            query for query, resource in resources.items()
            if refresh or store.get(SOURCE, resource) is None
        )
        for batch in _batches(pending):
            if client is None:
                client = client_factory()
            body = client.audio_features(batch)
            store.put(SOURCE, batch_resource(batch), body)
            found: dict[str, list[dict[str, Any]]] = {query: [] for query in batch}
            for item in body.get("content", []):
                key = answer_to(item)
                if key in found:
                    found[key].append(item)
            for query, items in found.items():
                store.put(SOURCE, resources[query], {"content": items})

    try:
        ask_what_was_not_asked(
            {t.id: by_track_id_resource(t.id) for t in tracks},
            _spotify_id,
        )
        without_data = [
            t for t in tracks if not _answered_with_attributes(store, by_track_id_resource(t.id))
        ]
        isrcs = {key for t in without_data if (key := isrc_key(t.isrc))}
        ask_what_was_not_asked(
            {isrc: by_isrc_resource(isrc) for isrc in isrcs},
            lambda item: isrc_key(item.get("isrc")),
        )
    finally:
        if client is not None:
            client.close()

    def isrc_resource(track: Track) -> str | None:
        key = isrc_key(track.isrc)
        return by_isrc_resource(key) if key else None

    covered = sum(
        1 for t in tracks
        if _answered_with_attributes(store, by_track_id_resource(t.id))
        or _answered_with_attributes(store, isrc_resource(t))
    )
    return covered, (client.requests_made if client is not None else 0)


def musical_attributes(bodies: Iterable[dict[str, Any]]) -> Iterator[MusicalAttributes]:
    """Os atributos guardados, prontos para o snapshot."""
    for body in bodies:
        for item in body.get("content", []):
            if not _has_attributes(item):
                continue
            yield MusicalAttributes(
                spotify_track_id=_spotify_id(item),
                isrc=item.get("isrc"),
                valence=float(item["valence"]),
                energy=float(item["energy"]),
                source=SOURCE_NAME,
            )
