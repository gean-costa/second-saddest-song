"""Leitura do arquivo de Overrides (`overrides.toml`), versionado no repositório.

Cada entrada `[[override]]` tem a identificação da Song (`title`, comparado já
normalizado, ou `track_id`), a ação (`include`, `exclude` ou `instrumental`) e
um `reason` obrigatório. Um arquivo inválido falha ao carregar, com uma
mensagem que diz qual entrada está errada e por quê.
"""

from __future__ import annotations

import tomllib
from pathlib import Path
from typing import Any

from second_saddest_song.model import Override, OverrideAction

_ACTION_NAMES = [action.value for action in OverrideAction]
_ACTIONS = ", ".join(_ACTION_NAMES)
_KEYS = {"title", "track_id", "action", "reason"}


class InvalidOverrides(ValueError):
    pass


def load_overrides(path: Path) -> tuple[Override, ...]:
    """Os Overrides do arquivo, na ordem em que aparecem. Sem arquivo, nenhum."""
    if not path.exists():
        return ()
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as error:
        raise InvalidOverrides(f"{path.name}: o TOML não é válido ({error}).") from error

    # Uma chave desconhecida no topo (ex.: `[[overide]]`) desligaria todos os
    # Overrides sem aviso: é erro.
    unknown = sorted(set(data) - {"override"})
    if unknown:
        raise InvalidOverrides(
            f"{path.name}: seção desconhecida {', '.join(unknown)} (use `[[override]]`)."
        )
    entries = data.get("override", [])
    if not isinstance(entries, list) or not all(isinstance(e, dict) for e in entries):
        raise InvalidOverrides(f"{path.name}: use `[[override]]` para cada Override.")
    return tuple(
        _override(entry, f"{path.name}, Override #{number}")
        for number, entry in enumerate(entries, start=1)
    )


def _override(entry: dict[str, Any], where: str) -> Override:
    unknown = sorted(set(entry) - _KEYS)
    if unknown:
        raise InvalidOverrides(
            f"{where}: campo desconhecido {', '.join(unknown)} "
            f"(os campos são title ou track_id, action e reason)."
        )

    action = entry.get("action")
    if action is None:
        raise InvalidOverrides(f"{where}: falta `action` (use {_ACTIONS}).")
    if not isinstance(action, str) or action not in _ACTION_NAMES:
        raise InvalidOverrides(f"{where}: ação desconhecida {action!r} (use {_ACTIONS}).")

    reason = entry.get("reason")
    if not isinstance(reason, str) or not reason.strip():
        raise InvalidOverrides(f"{where}: falta `reason`; todo Override precisa de um motivo escrito.")

    title, track_id = entry.get("title"), entry.get("track_id")
    for name, value in (("title", title), ("track_id", track_id)):
        if value is not None and (not isinstance(value, str) or not value.strip()):
            raise InvalidOverrides(f"{where}: `{name}` deve ser um texto não vazio.")

    try:
        return Override(
            action=OverrideAction(action), reason=reason.strip(), title=title, track_id=track_id
        )
    except ValueError as error:  # as regras do próprio Override (ex.: title XOR track_id)
        raise InvalidOverrides(f"{where}: {error}") from error
