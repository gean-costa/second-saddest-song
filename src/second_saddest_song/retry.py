"""Envio de requisições com retry, comum a todos os coletores.

- Em 429 ou 5xx, espera o `Retry-After` (se vier) ou uma espera crescente.
- Em falha de conexão, espera crescente.
- Opcionalmente, mantém um intervalo mínimo entre requisições, para fontes
  gratuitas que não informam o limite de taxa.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Collection

import httpx

MAX_ATTEMPTS = 6
BACKOFF_BASE_SECONDS = 1.0
BACKOFF_MAX_SECONDS = 60.0


class RetryingSender:
    def __init__(
        self,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
        min_interval_seconds: float = 0.0,
    ) -> None:
        self._sleep = sleep
        self._clock = clock
        self._min_interval = min_interval_seconds
        self._last_request_at: float | None = None
        self.requests_made = 0

    def send(
        self,
        request: Callable[[], httpx.Response],
        retry_once_if: Callable[[httpx.Response], bool] | None = None,
        accept: Collection[int] = (),
    ) -> httpx.Response:
        """Envia `request` até dar certo ou esgotar as tentativas.

        `retry_once_if` permite uma nova tentativa imediata para uma resposta
        específica (ex.: 401 com token expirado, depois de renová-lo).
        `accept` lista status de erro que são respostas válidas para a fonte
        (ex.: 404 da LRCLIB, que quer dizer "letra não encontrada").
        """
        retried_once = False
        for attempt in range(MAX_ATTEMPTS):
            last_attempt = attempt == MAX_ATTEMPTS - 1
            try:
                response = self._paced(request)
            except httpx.TransportError:
                if last_attempt:
                    raise
                self._sleep(_backoff(attempt))
                continue

            if response.status_code in accept:
                return response
            if retry_once_if is not None and not retried_once and retry_once_if(response):
                retried_once = True
                continue
            if response.status_code == 429 or response.status_code >= 500:
                if last_attempt:
                    response.raise_for_status()
                self._sleep(_retry_after(response) or _backoff(attempt))
                continue
            response.raise_for_status()
            return response
        raise RuntimeError("tentativas esgotadas")

    def _paced(self, request: Callable[[], httpx.Response]) -> httpx.Response:
        if self._min_interval and self._last_request_at is not None:
            wait = self._last_request_at + self._min_interval - self._clock()
            if wait > 0:
                self._sleep(wait)
        self.requests_made += 1
        try:
            return request()
        finally:
            self._last_request_at = self._clock()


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
