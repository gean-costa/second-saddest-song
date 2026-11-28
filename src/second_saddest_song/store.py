"""Store: as respostas brutas de cada fonte no SQLite, e o loader do snapshot.

Há uma tabela de respostas brutas por fonte, indexada pelo identificador do
recurso na origem. Não há tabelas de resultado: o Ranking é sempre recalculado.
"""

from __future__ import annotations

import json
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from second_saddest_song import genius, kaggle, lrclib, reccobeats, spotify
from second_saddest_song.model import Snapshot

SOURCES = ("spotify", "reccobeats", "kaggle", "lrclib", "genius")


class MissingData(LookupError):
    pass


class RawStore:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self._db = connection
        for source in SOURCES:
            self._db.execute(
                f"""
                CREATE TABLE IF NOT EXISTS {source}_raw (
                    resource   TEXT PRIMARY KEY,
                    fetched_at TEXT NOT NULL,
                    body       TEXT NOT NULL
                )
                """
            )
        self._db.commit()

    @classmethod
    def open(cls, path: Path) -> RawStore:
        path.parent.mkdir(parents=True, exist_ok=True)
        return cls(sqlite3.connect(path))

    def close(self) -> None:
        self._db.close()

    def __enter__(self) -> RawStore:
        return self

    def __exit__(self, *_exc: object) -> None:
        self.close()

    def get(self, source: str, resource: str) -> dict[str, Any] | None:
        row = self._db.execute(
            f"SELECT body FROM {_table(source)} WHERE resource = ?", (resource,)
        ).fetchone()
        return None if row is None else json.loads(row[0])

    def bodies(self, source: str) -> list[dict[str, Any]]:
        """Todas as respostas guardadas de uma fonte, em ordem de recurso."""
        return [body for _, body in self.records(source)]

    def records(self, source: str) -> list[tuple[str, dict[str, Any]]]:
        """Pares (recurso, resposta) de uma fonte, em ordem de recurso."""
        rows = self._db.execute(
            f"SELECT resource, body FROM {_table(source)} ORDER BY resource"
        ).fetchall()
        return [(row[0], json.loads(row[1])) for row in rows]

    def clear(self, source: str) -> None:
        """Apaga tudo o que foi guardado de uma fonte (antes de reimportá-la)."""
        self._db.execute(f"DELETE FROM {_table(source)}")
        self._db.commit()

    def put(self, source: str, resource: str, body: dict[str, Any]) -> None:
        self._db.execute(
            f"INSERT OR REPLACE INTO {_table(source)} (resource, fetched_at, body) "
            "VALUES (?, ?, ?)",
            (resource, datetime.now(UTC).isoformat(), json.dumps(body)),
        )
        self._db.commit()


def _table(source: str) -> str:
    if source not in SOURCES:
        raise ValueError(f"Fonte desconhecida: {source}")
    return f"{source}_raw"


def load_snapshot(store: RawStore, artist_id: str) -> Snapshot:
    """Monta o snapshot só a partir do SQLite, sem nenhuma chamada de rede."""

    def cached(resource: str) -> dict[str, Any]:
        body = store.get("spotify", resource)
        if body is None:
            raise MissingData(
                f"Resposta do Spotify não encontrada no SQLite: {resource}. "
                "Rode `uv run sss fetch` primeiro."
            )
        return body

    return Snapshot(
        tracks=tuple(spotify.walk_catalogue(cached, artist_id)),
        musical_attributes=(
            *reccobeats.musical_attributes(store.bodies(reccobeats.SOURCE)),
            *kaggle.musical_attributes(store.records(kaggle.SOURCE)),
        ),
        lyrics=(
            *lrclib.lyrics(store.records(lrclib.SOURCE)),
            *genius.lyrics(store.records(genius.SOURCE)),
        ),
    )
