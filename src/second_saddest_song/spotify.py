"""Coleta do Catalogue na Spotify Web API (só catálogo: ver ADR 0001).

O mesmo percurso (`walk_catalogue`) serve à coleta, que busca na rede o que
falta no SQLite, e ao loader, que lê só do SQLite.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Iterator
from typing import TYPE_CHECKING, Any

import httpx

from second_saddest_song.config import SpotifyCredentials
from second_saddest_song.ranking import Track

if TYPE_CHECKING:
    from second_saddest_song.store import RawStore

API_BASE = "https://api.spotify.com/v1/"
TOKEN_URL = "https://accounts.spotify.com/api/token"
INCLUDE_GROUPS = "album,single,compilation,appears_on"
PAGE_LIMIT = 10

MAX_ATTEMPTS = 6
BACKOFF_BASE_SECONDS = 1.0
BACKOFF_MAX_SECONDS = 60.0

Get = Callable[[str], dict[str, Any]]
"""Recebe um recurso relativo à API (ex.: `tracks/<id>`) e devolve o JSON."""


def artist_albums_resource(artist_id: str) -> str:
    return (
        f"artists/{artist_id}/albums"
        f"?include_groups={INCLUDE_GROUPS}&limit={PAGE_LIMIT}&offset=0"
    )


def album_tracks_resource(album_id: str) -> str:
    return f"albums/{album_id}/tracks?limit={PAGE_LIMIT}&offset=0"


def track_resource(track_id: str) -> str:
    return f"tracks/{track_id}"


def _pages(get: Get, first: str) -> Iterator[dict[str, Any]]:
    resource: str | None = first
    while resource is not None:
        page = get(resource)
        yield page
        next_url = page.get("next")
        resource = _relative(next_url) if next_url else None


def _relative(url: str) -> str:
    return url.removeprefix(API_BASE)


def walk_catalogue(get: Get, artist_id: str) -> Iterator[Track]:
    """Percorre álbuns do artista → Tracks de cada álbum → detalhe de cada Track."""
    seen_albums: set[str] = set()
    for albums_page in _pages(get, artist_albums_resource(artist_id)):
        for album in albums_page.get("items", []):
            if album["id"] in seen_albums:
                continue
            seen_albums.add(album["id"])
            for tracks_page in _pages(get, album_tracks_resource(album["id"])):
                for item in tracks_page.get("items", []):
                    if not item.get("id"):
                        continue
                    detail = get(track_resource(item["id"]))
                    yield _track(album, detail)


def _track(album: dict[str, Any], detail: dict[str, Any]) -> Track:
    return Track(
        id=detail["id"],
        title=detail["name"],
        isrc=(detail.get("external_ids") or {}).get("isrc"),
        release_date=album.get("release_date", ""),
        album_id=album["id"],
        album_name=album.get("name", ""),
        album_type=album.get("album_type", ""),
        album_group=album.get("album_group", ""),
        artists=tuple(a["name"] for a in detail.get("artists", [])),
    )


class SpotifyClient:
    """Cliente com Client Credentials, retry com espera crescente e `Retry-After`."""

    def __init__(
        self,
        credentials: SpotifyCredentials,
        http: httpx.Client | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._credentials = credentials
        self._http = http or httpx.Client(timeout=30.0)
        self._sleep = sleep
        self._token: str | None = None
        self.requests_made = 0

    def close(self) -> None:
        self._http.close()

    def get(self, resource: str) -> dict[str, Any]:
        def send() -> httpx.Response:
            return self._http.get(
                API_BASE + resource,
                headers={"Authorization": f"Bearer {self._access_token()}"},
            )

        body: dict[str, Any] = self._send(send).json()
        return body

    def _access_token(self) -> str:
        if self._token is None:
            response = self._send(
                lambda: self._http.post(
                    TOKEN_URL,
                    data={"grant_type": "client_credentials"},
                    auth=(self._credentials.client_id, self._credentials.client_secret),
                ),
                authenticated=False,
            )
            self._token = response.json()["access_token"]
        return self._token

    def _send(
        self, send: Callable[[], httpx.Response], authenticated: bool = True
    ) -> httpx.Response:
        refreshed_token = False
        for attempt in range(MAX_ATTEMPTS):
            last_attempt = attempt == MAX_ATTEMPTS - 1
            try:
                self.requests_made += 1
                response = send()
            except httpx.TransportError:
                if last_attempt:
                    raise
                self._sleep(_backoff(attempt))
                continue

            if response.status_code == 401 and authenticated and not refreshed_token:
                self._token = None  # token expirado: pede outro e tenta de novo
                refreshed_token = True
                continue
            if response.status_code == 429 or response.status_code >= 500:
                if last_attempt:
                    response.raise_for_status()
                self._sleep(_retry_after(response) or _backoff(attempt))
                continue
            response.raise_for_status()
            return response
        raise RuntimeError("Spotify: tentativas esgotadas")


def _backoff(attempt: int) -> float:
    return min(BACKOFF_BASE_SECONDS * 2.0**attempt, BACKOFF_MAX_SECONDS)


def _retry_after(response: httpx.Response) -> float | None:
    value = response.headers.get("Retry-After")
    if value is None:
        return None
    try:
        return max(float(value), 0.0)
    except ValueError:
        return None


def fetch_catalogue(
    store: RawStore,
    client_factory: Callable[[], SpotifyClient],
    artist_id: str,
    refresh: bool = False,
) -> tuple[int, int]:
    """Grava no SQLite as respostas brutas do Catalogue do artista.

    Sem `refresh`, só vai à rede para o que ainda não está guardado (e nem
    autentica se tudo já estiver). Com `refresh`, busca tudo de novo.
    Devolve (Tracks percorridas, requisições feitas).
    """
    client: SpotifyClient | None = None

    def get(resource: str) -> dict[str, Any]:
        nonlocal client
        if not refresh:
            body = store.get("spotify", resource)
            if body is not None:
                return body
        if client is None:
            client = client_factory()
        body = client.get(resource)
        store.put("spotify", resource, body)
        return body

    try:
        tracks = sum(1 for _ in walk_catalogue(get, artist_id))
    finally:
        if client is not None:
            client.close()
    return tracks, (client.requests_made if client is not None else 0)
