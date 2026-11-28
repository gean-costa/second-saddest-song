"""Reserva do Lyrical Signal: letras do Genius, para as Songs que a LRCLIB não tem.

A busca usa a API do Genius, que exige um token criado por um humano (ver
docs/fontes-de-reserva.md). A API não entrega a letra, só a página da Song;
a letra é extraída da página. Como as da LRCLIB, as letras do Genius ficam
**só** no SQLite local e em memória: nunca no relatório nem no git.
"""

from __future__ import annotations

import re
import time
from collections.abc import Callable, Iterable, Iterator
from html.parser import HTMLParser
from typing import TYPE_CHECKING, Any

import httpx

from second_saddest_song.catalogue import grouping_title
from second_saddest_song.config import ARTIST_NAME
from second_saddest_song.model import Lyrics, Track
from second_saddest_song.retry import RetryingSender

if TYPE_CHECKING:
    from second_saddest_song.store import RawStore

SOURCE = "genius"
SOURCE_NAME = "Genius"
API_BASE = "https://api.genius.com/"
USER_AGENT = "lyrics-sadness-analysis/0.1 (python-httpx)"
# O Genius não publica um limite de taxa: uma requisição por segundo.
MIN_INTERVAL_SECONDS = 1.0


def track_resource(spotify_track_id: str) -> str:
    return f"lyrics/spotify/{spotify_track_id}"


class GeniusClient:
    def __init__(
        self,
        access_token: str,
        http: httpx.Client | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._token = access_token
        self._http = http or httpx.Client(
            timeout=30.0, headers={"User-Agent": USER_AGENT}, follow_redirects=True
        )
        self._sender = RetryingSender(sleep=sleep, min_interval_seconds=MIN_INTERVAL_SECONDS)

    @property
    def requests_made(self) -> int:
        return self._sender.requests_made

    def close(self) -> None:
        self._http.close()

    def search(self, query: str) -> dict[str, Any]:
        response = self._sender.send(
            lambda: self._http.get(
                API_BASE + "search",
                params={"q": query},
                headers={"Authorization": f"Bearer {self._token}"},
            )
        )
        body: dict[str, Any] = response.json()
        return body

    def page(self, url: str) -> dict[str, Any]:
        response = self._sender.send(lambda: self._http.get(url), accept=(404,))
        return {"url": url, "status": response.status_code, "html": response.text}


def _best_hit(search: dict[str, Any], track: Track) -> dict[str, Any] | None:
    """O resultado do Linkin Park com o mesmo título (normalizado) da Track."""
    wanted = grouping_title(track.title)
    for hit in search.get("response", {}).get("hits", []):
        result = hit.get("result") or {}
        artist = (result.get("primary_artist") or {}).get("name", "")
        if artist.casefold() != ARTIST_NAME.casefold():
            continue
        if grouping_title(result.get("title", "")) == wanted:
            return result
    return None


def fetch_lyrics(
    store: RawStore,
    tracks: Iterable[Track],
    client_factory: Callable[[], GeniusClient],
    refresh: bool = False,
) -> tuple[int, int]:
    """Busca no Genius as letras das Tracks dadas (as que a LRCLIB não encontrou).

    Guarda a resposta da busca e a página da Song; sem `refresh`, não busca de
    novo o que já foi buscado. Devolve (Tracks com letra, requisições feitas).
    """
    client: GeniusClient | None = None
    found = 0
    try:
        for track in tracks:
            resource = track_resource(track.id)
            body = None if refresh else store.get(SOURCE, resource)
            if body is None:
                if client is None:
                    client = client_factory()
                search = client.search(f"{track.title} {ARTIST_NAME}")
                hit = _best_hit(search, track)
                page = client.page(hit["url"]) if hit and hit.get("url") else None
                body = {"search": search, "page": page}
                store.put(SOURCE, resource, body)
            if _lyrics_text(body):
                found += 1
    finally:
        if client is not None:
            client.close()
    return found, (client.requests_made if client is not None else 0)


class _LyricsExtractor(HTMLParser):
    """Junta o texto dos blocos `data-lyrics-container` da página do Genius."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._depth = 0  # profundidade dentro de um bloco de letra
        self._skip_depth = 0  # dentro de um trecho que não é letra (cabeçalho, anotação)
        self.parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        if self._depth == 0:
            if tag == "div" and attributes.get("data-lyrics-container") == "true":
                self._depth = 1
                if self.parts:
                    self.parts.append("\n")
            return
        if tag in _VOID_TAGS:
            if tag == "br" and not self._skip_depth:
                self.parts.append("\n")
            return
        self._depth += 1
        if self._skip_depth or "data-exclude-from-selection" in attributes:
            self._skip_depth += 1

    def handle_endtag(self, tag: str) -> None:
        if self._depth == 0 or tag in _VOID_TAGS:
            return
        self._depth -= 1
        if self._skip_depth:
            self._skip_depth -= 1

    def handle_data(self, data: str) -> None:
        if self._depth and not self._skip_depth:
            self.parts.append(data)


_VOID_TAGS = {"br", "img", "hr", "input", "meta", "link", "wbr"}
_SECTION_HEADER = re.compile(r"^\s*\[[^\]]*\]\s*$")


def _lyrics_text(body: dict[str, Any]) -> str | None:
    page = body.get("page") or {}
    if page.get("status") != 200 or not page.get("html"):
        return None
    extractor = _LyricsExtractor()
    extractor.feed(page["html"])
    lines = [
        "" if _SECTION_HEADER.match(line) else line.strip()
        for line in "".join(extractor.parts).splitlines()
    ]
    # Cabeçalhos de seção ("[Chorus]") viram separadores de estrofe.
    text = re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()
    return text or None


def lyrics(records: Iterable[tuple[str, dict[str, Any]]]) -> Iterator[Lyrics]:
    """As letras guardadas, prontas para o snapshot (só em memória)."""
    prefix = track_resource("")
    for resource, body in records:
        if not resource.startswith(prefix):
            continue
        text = _lyrics_text(body)
        if text is None:
            continue
        yield Lyrics(
            spotify_track_id=resource.removeprefix(prefix),
            text=text,
            instrumental=False,
            source=SOURCE_NAME,
        )
