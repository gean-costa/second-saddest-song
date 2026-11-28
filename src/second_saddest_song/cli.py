"""CLI: `sss fetch` coleta, `sss report` gera o relatório sem rede, `sss run` faz os dois."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence

import httpx

from second_saddest_song import config, spotify
from second_saddest_song.ranking import build_ranking
from second_saddest_song.report import render_report
from second_saddest_song.store import MissingData, RawStore, load_snapshot


def _classifier_not_wired(_stanza: str) -> float:
    raise NotImplementedError("O Lyrical Signal ainda não foi implementado.")


def fetch(refresh: bool) -> None:
    credentials = config.spotify_credentials()
    with RawStore.open(config.DB_PATH) as store:
        tracks, requests = spotify.fetch_catalogue(
            store,
            lambda: spotify.SpotifyClient(credentials),
            config.ARTIST_ID,
            refresh=refresh,
        )
    print(f"Spotify: {tracks} Tracks no SQLite ({requests} requisições de rede).")


def report() -> None:
    if not config.DB_PATH.exists():
        raise MissingData(f"{config.DB_PATH} não existe. Rode `uv run sss fetch` primeiro.")
    with RawStore.open(config.DB_PATH) as store:
        snapshot = load_snapshot(store, config.ARTIST_ID)
    ranking = build_ranking(
        snapshot, classifier=_classifier_not_wired, overrides=(), weights=0.5
    )
    config.REPORT_PATH.write_text(render_report(ranking), encoding="utf-8")
    print(f"{config.REPORT_PATH.name}: {len(ranking.songs)} Songs.")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="sss", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)

    refresh_help = "busca tudo de novo na rede, mesmo o que já está no SQLite"
    fetch_parser = commands.add_parser("fetch", help="coleta o Catalogue no Spotify")
    fetch_parser.add_argument("--refresh", action="store_true", help=refresh_help)
    commands.add_parser("report", help="gera o report.md só a partir do SQLite")
    run_parser = commands.add_parser("run", help="coleta e depois gera o report.md")
    run_parser.add_argument("--refresh", action="store_true", help=refresh_help)

    args = parser.parse_args(argv)
    try:
        if args.command in ("fetch", "run"):
            fetch(refresh=args.refresh)
        if args.command in ("report", "run"):
            report()
    except (config.MissingCredentials, MissingData) as error:
        print(f"erro: {error}", file=sys.stderr)
        return 1
    except httpx.HTTPStatusError as error:
        response = error.response
        print(
            f"erro: Spotify respondeu {response.status_code} em {error.request.url}: "
            f"{response.text[:300]}",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
