"""CLI: `sss fetch` coleta (Spotify, ReccoBeats, LRCLIB e o modelo de emoção),
`sss report` gera o relatório sem rede, `sss run` faz os dois."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence

import httpx

from second_saddest_song import config, emotion, genius, kaggle, lrclib, reccobeats, spotify
from second_saddest_song.catalogue import build_catalogue
from second_saddest_song.checks import reference_check, sensitivity
from second_saddest_song.overrides_file import InvalidOverrides, load_overrides
from second_saddest_song.reference import InvalidReferenceList, load_reference_list
from second_saddest_song.ranking import build_ranking
from second_saddest_song.report import render_report
from second_saddest_song.store import MissingData, RawStore, load_snapshot


FETCH_SOURCES = ("spotify", "reccobeats", "kaggle", "lrclib", "genius")


def fetch(refresh: Sequence[str]) -> None:
    """Coleta todas as fontes; as fontes em `refresh` são buscadas de novo."""
    with RawStore.open(config.DB_PATH) as store:
        # As credenciais só são lidas se o Spotify precisar ir à rede.
        tracks, requests = spotify.fetch_catalogue(
            store,
            lambda: spotify.SpotifyClient(config.spotify_credentials()),
            config.ARTIST_ID,
            refresh="spotify" in refresh,
        )
        print(f"Spotify: {tracks} Tracks no SQLite ({requests} requisições de rede).")

        snapshot = load_snapshot(store, config.ARTIST_ID)
        covered, requests = reccobeats.fetch_audio_features(
            store,
            snapshot.tracks,
            reccobeats.ReccoBeatsClient,
            refresh="reccobeats" in refresh,
        )
        print(
            f"ReccoBeats: {covered} de {len(snapshot.tracks)} Tracks com atributos "
            f"({requests} requisições de rede)."
        )

        tracks_in_dataset = kaggle.import_rows(
            store, snapshot.tracks, config.KAGGLE_DIR, refresh="kaggle" in refresh
        )
        if tracks_in_dataset is not None:
            print(f"Kaggle: {tracks_in_dataset} de {len(snapshot.tracks)} Tracks no dataset.")
        elif kaggle.has_stored_rows(store):
            print(
                f"Kaggle: dataset não encontrado em {config.KAGGLE_DIR}; "
                "as linhas já guardadas no SQLite continuam em uso."
            )
        else:
            print(
                f"Kaggle: dataset não encontrado em {config.KAGGLE_DIR} "
                "(reserva pulada; ver docs/fontes-de-reserva.md)."
            )

        # A letra é buscada só para a Canonical Track de cada Song do Catalogue
        # (com os Overrides, para incluir as Tracks que eles trazem de volta).
        catalogue = build_catalogue(snapshot.tracks, load_overrides(config.OVERRIDES_PATH))
        canonical_tracks = [song.canonical_track for song in catalogue.songs]
        found, requests = lrclib.fetch_lyrics(
            store,
            canonical_tracks,
            lrclib.LrclibClient,
            refresh="lrclib" in refresh,
        )
        print(
            f"LRCLIB: {found} de {len(canonical_tracks)} Songs encontradas "
            f"({requests} requisições de rede)."
        )

        # O Genius só é consultado para as Songs sem letra na LRCLIB.
        with_lyrics = lrclib.track_ids_with_lyrics(store)
        missing = [t for t in canonical_tracks if t.id not in with_lyrics]
        token = config.genius_access_token()
        if not missing:
            print("Genius: nada a buscar (a LRCLIB tem a letra de todas as Songs).")
        elif token is None:
            print(
                f"Genius: {len(missing)} Songs sem letra, mas GENIUS_ACCESS_TOKEN não está "
                "no .env (reserva pulada; ver docs/fontes-de-reserva.md)."
            )
        else:
            found, requests = genius.fetch_lyrics(
                store, missing, lambda: genius.GeniusClient(token), refresh="genius" in refresh
            )
            print(
                f"Genius: {found} de {len(missing)} Songs encontradas "
                f"({requests} requisições de rede)."
            )

    emotion.download_model()
    print(f"Modelo de emoção no cache local: {emotion.MODEL}.")


def report() -> None:
    if not config.DB_PATH.exists():
        raise MissingData(f"{config.DB_PATH} não existe. Rode `uv run sss fetch` primeiro.")
    overrides = load_overrides(config.OVERRIDES_PATH)
    reference = load_reference_list(config.REFERENCE_LIST_PATH)
    with RawStore.open(config.DB_PATH) as store:
        snapshot = load_snapshot(store, config.ARTIST_ID)
    classifier = emotion.EmotionClassifier()  # um só, para classificar cada estrofe uma vez
    # O peso principal e os da sensibilidade, sem repetir (a ordem fica a de config).
    distinct_weights = dict.fromkeys((config.MUSICAL_WEIGHT, *config.SENSITIVITY_WEIGHTS))
    rankings = {
        w: build_ranking(snapshot, classifier=classifier, overrides=overrides, weights=w)
        for w in distinct_weights
    }
    ranking = rankings[config.MUSICAL_WEIGHT]
    config.REPORT_PATH.write_text(
        render_report(
            ranking,
            musical_weight=config.MUSICAL_WEIGHT,
            sensitivity=sensitivity(rankings),
            reference=reference_check(ranking, reference),
        ),
        encoding="utf-8",
    )
    second = ranking.second_saddest_song
    answer = f' Second Saddest Song: "{second.title}".' if second else ""
    print(f"{config.REPORT_PATH.name}: {len(ranking.songs)} Songs no Ranking.{answer}")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="sss", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)

    def add_refresh(command: argparse.ArgumentParser) -> None:
        command.add_argument(
            "--refresh",
            nargs="*",
            choices=FETCH_SOURCES,
            metavar="FONTE",
            default=None,
            help=(
                "busca de novo na rede, mesmo o que já está no SQLite; sem FONTE, "
                f"todas ({', '.join(FETCH_SOURCES)})"
            ),
        )

    add_refresh(
        commands.add_parser(
            "fetch", help="coleta Spotify, ReccoBeats, Kaggle, LRCLIB e Genius e baixa o modelo"
        )
    )
    commands.add_parser("report", help="gera o report.md só a partir do SQLite")
    add_refresh(commands.add_parser("run", help="coleta e depois gera o report.md"))

    args = parser.parse_args(argv)
    try:
        if args.command in ("fetch", "run"):
            refresh = args.refresh
            fetch(refresh=() if refresh is None else (refresh or FETCH_SOURCES))
        if args.command in ("report", "run"):
            report()
    except (
        config.MissingCredentials,
        MissingData,
        emotion.ModelNotDownloaded,
        InvalidOverrides,
        InvalidReferenceList,
        kaggle.InvalidDataset,
    ) as error:
        print(f"erro: {error}", file=sys.stderr)
        return 1
    except httpx.HTTPStatusError as error:
        response = error.response
        print(
            f"erro: {error.request.url.host} respondeu {response.status_code} "
            f"em {error.request.url}: "
            f"{response.text[:300]}",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
