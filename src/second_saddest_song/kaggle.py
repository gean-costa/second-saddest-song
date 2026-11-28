"""Reserva do Musical Signal: dataset do Kaggle extraído do Spotify antes de nov/2024.

O dataset é o "Spotify 1.2M+ Songs" (`rodolfofigueroa/spotify-12m-songs`, de
dez/2020), baixado por um humano para `data/kaggle/` (ver
docs/fontes-de-reserva.md). O arquivo fica fora do git. A coleta lê o CSV e
guarda no SQLite só as linhas das Tracks do snapshot, cruzadas pelo ID do
Spotify ou pelo ISRC (se o arquivo tiver essa coluna).
"""

from __future__ import annotations

import csv
from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import TYPE_CHECKING, Any

from second_saddest_song.model import MusicalAttributes, Track, isrc_key

if TYPE_CHECKING:
    from second_saddest_song.store import RawStore

SOURCE = "kaggle"
SOURCE_NAME = "Kaggle"
DATASET = "rodolfofigueroa/spotify-12m-songs"
_ID_COLUMNS = ("id", "track_id")
_SCAN_RECORD = "scan"  # o que foi lido por último: arquivos e Tracks


class InvalidDataset(ValueError):
    pass


def csv_files(directory: Path) -> list[Path]:
    return sorted(directory.glob("*.csv")) if directory.is_dir() else []


def by_track_id_resource(spotify_track_id: str) -> str:
    return f"spotify/{spotify_track_id}"


def by_isrc_resource(isrc: str) -> str:
    return f"isrc/{isrc}"


def _fingerprint(files: list[Path]) -> list[dict[str, Any]]:
    return [
        {"name": f.name, "size": f.stat().st_size, "modified": f.stat().st_mtime_ns}
        for f in files
    ]


def _track_id(row: dict[str, Any]) -> str | None:
    return next((row[c] for c in _ID_COLUMNS if row.get(c)), None)


def has_stored_rows(store: RawStore) -> bool:
    return any(resource != _SCAN_RECORD for resource, _ in store.records(SOURCE))


def import_rows(
    store: RawStore, tracks: Iterable[Track], directory: Path, refresh: bool = False
) -> int | None:
    """Guarda no SQLite as linhas do dataset que correspondem às Tracks.

    Sem `refresh`, não relê os mesmos arquivos já lidos. Devolve quantas Tracks
    têm linha no dataset, ou None se o dataset não foi baixado.
    """
    files = csv_files(directory)
    if not files:
        return None
    tracks = list(tracks)
    wanted_ids = {t.id for t in tracks}
    wanted_isrcs = {key for t in tracks if (key := isrc_key(t.isrc))}

    # Já lido: os mesmos arquivos, para o mesmo conjunto de Tracks.
    scan = store.get(SOURCE, _SCAN_RECORD) or {}
    already_read = scan.get("files") == _fingerprint(files) and set(
        scan.get("track_ids", [])
    ) == wanted_ids
    if refresh or not already_read:
        store.clear(SOURCE)  # sem linhas de um dataset ou Catalogue anteriores
        for path in files:
            for row in _rows(path):
                track_id = _track_id(row)
                isrc = isrc_key(row.get("isrc"))
                if track_id in wanted_ids:
                    store.put(SOURCE, by_track_id_resource(track_id), row)
                if isrc in wanted_isrcs:
                    store.put(SOURCE, by_isrc_resource(isrc), row)
        store.put(
            SOURCE,
            _SCAN_RECORD,
            {"files": _fingerprint(files), "track_ids": sorted(wanted_ids)},
        )

    return sum(
        1 for t in tracks
        if store.get(SOURCE, by_track_id_resource(t.id)) is not None
        or ((key := isrc_key(t.isrc)) and store.get(SOURCE, by_isrc_resource(key)) is not None)
    )


def _rows(path: Path) -> Iterator[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        columns = set(reader.fieldnames or ())
        missing = sorted({"valence", "energy"} - columns)
        if not columns & set(_ID_COLUMNS):
            missing.insert(0, "id (ou track_id)")
        if missing:
            raise InvalidDataset(
                f"{path.name}: faltam as colunas {', '.join(missing)} "
                "(o dataset precisa de id, valence e energy)."
            )
        yield from reader


def musical_attributes(records: Iterable[tuple[str, dict[str, Any]]]) -> Iterator[MusicalAttributes]:
    """As linhas guardadas, prontas para o snapshot."""
    for resource, row in records:
        if resource == _SCAN_RECORD:
            continue
        try:
            valence, energy = float(row["valence"]), float(row["energy"])
        except (KeyError, TypeError, ValueError):
            continue
        track_id = _track_id(row)
        yield MusicalAttributes(
            spotify_track_id=track_id,
            isrc=row.get("isrc") or None,
            valence=valence,
            energy=energy,
            source=SOURCE_NAME,
        )
