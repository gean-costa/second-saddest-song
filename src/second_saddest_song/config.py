"""Configuração: o artista, os caminhos locais e as credenciais do `.env`."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

ARTIST_ID = "6XyY86QOPPrYVGvF9ch6wz"  # Linkin Park no Spotify
ARTIST_NAME = "Linkin Park"
# Peso do Musical Signal no Sadness Score; o Lyrical Signal fica com o complemento.
MUSICAL_WEIGHT = 0.5
# Pesos da análise de sensibilidade (o principal primeiro).
SENSITIVITY_WEIGHTS = (0.5, 0.3, 0.7)

ROOT = Path(__file__).resolve().parents[2]  # raiz do repositório (layout src/)
DATA_DIR = ROOT / "data"
KAGGLE_DIR = DATA_DIR / "kaggle"
DB_PATH = DATA_DIR / "second_saddest_song.sqlite3"
REPORT_PATH = ROOT / "report.md"
OVERRIDES_PATH = ROOT / "overrides.toml"
REFERENCE_LIST_PATH = ROOT / "reference_list.toml"
ENV_PATH = ROOT / ".env"


class MissingCredentials(RuntimeError):
    pass


@dataclass(frozen=True)
class SpotifyCredentials:
    client_id: str
    client_secret: str


def read_env_file(path: Path) -> dict[str, str]:
    """Lê um `.env` simples (`CHAVE=valor`, com `#` para comentários)."""
    values: dict[str, str] = {}
    if not path.exists():
        return values
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def genius_access_token(env_path: Path = ENV_PATH) -> str | None:
    """O token da API do Genius (opcional: sem ele, a reserva de letras é pulada)."""
    return os.environ.get("GENIUS_ACCESS_TOKEN") or read_env_file(env_path).get(
        "GENIUS_ACCESS_TOKEN"
    ) or None


def spotify_credentials(env_path: Path = ENV_PATH) -> SpotifyCredentials:
    """Credenciais do Spotify: variáveis de ambiente têm prioridade sobre o `.env`."""
    file_values = read_env_file(env_path)

    def get(key: str) -> str:
        return os.environ.get(key) or file_values.get(key, "")

    client_id = get("SPOTIFY_CLIENT_ID")
    client_secret = get("SPOTIFY_CLIENT_SECRET")
    if not client_id or not client_secret:
        raise MissingCredentials(
            "SPOTIFY_CLIENT_ID e SPOTIFY_CLIENT_SECRET não encontrados. "
            "Siga docs/spotify-setup.md para criar o app e preencher o .env."
        )
    return SpotifyCredentials(client_id=client_id, client_secret=client_secret)
