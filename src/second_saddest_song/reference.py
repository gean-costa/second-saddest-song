"""Leitura da lista de referência (`reference_list.toml`), fixada antes de qualquer resultado."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path


class InvalidReferenceList(ValueError):
    pass


@dataclass(frozen=True)
class ReferenceList:
    """Songs que se espera ver no topo (tristes) e fora do topo (não tristes)."""

    sad: tuple[str, ...]
    not_sad: tuple[str, ...]


def load_reference_list(path: Path) -> ReferenceList:
    """A lista do arquivo. Ela é obrigatória: sem ela, o relatório perde a checagem."""
    if not path.exists():
        raise InvalidReferenceList(
            f"{path.name} não existe: a lista de referência é obrigatória (ver README)."
        )
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as error:
        raise InvalidReferenceList(f"{path.name}: o TOML não é válido ({error}).") from error

    def titles(key: str) -> tuple[str, ...]:
        value = data.get(key)
        if not isinstance(value, list) or not all(isinstance(t, str) and t.strip() for t in value):
            raise InvalidReferenceList(f"{path.name}: `{key}` deve ser uma lista de títulos.")
        return tuple(t.strip() for t in value)

    unknown = sorted(set(data) - {"sad", "not_sad"})
    if unknown:
        raise InvalidReferenceList(f"{path.name}: chave desconhecida {', '.join(unknown)}.")
    return ReferenceList(sad=titles("sad"), not_sad=titles("not_sad"))
