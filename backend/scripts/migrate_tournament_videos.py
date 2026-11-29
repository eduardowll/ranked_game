"""Migra os catálogos existentes de torneios para subcolecoes locais.

Fonte dos IDs: video_ids e estatisticas_videos de cada torneio.
A colecao global `videos` fornece somente url/nome.

Uso:
  python scripts/migrate_tournament_videos.py --dry-run
  python scripts/migrate_tournament_videos.py --dry-run  # banco real permitido
  FIRESTORE_EMULATOR_HOST=localhost:8080 python scripts/migrate_tournament_videos.py
  python scripts/migrate_tournament_videos.py --producao  # exige confirmar o project_id
"""

from __future__ import annotations

import argparse
import csv
import os
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def chunks(items: list, size: int = 300):
    for offset in range(0, len(items), size):
        yield items[offset:offset + size]


def collect_source_ids(data: dict) -> list[str]:
    ids: list[str] = []
    seen = set()
    for source in (data.get("video_ids") or [], (data.get("estatisticas_videos") or {}).keys()):
        for video_id in source:
            if video_id not in seen:
                seen.add(video_id)
                ids.append(video_id)
    return ids


def load_firestore_db(emulator_host: str | None):
    if emulator_host:
        os.environ.setdefault("GOOGLE_CLOUD_PROJECT", "demo-this-that")
        os.environ.setdefault("GCLOUD_PROJECT", "demo-this-that")
        from google.cloud import firestore

        return firestore.Client(project="demo-this-that"), "demo-this-that"

    from dotenv import load_dotenv

    load_dotenv(Path(__file__).resolve().parents[1] / ".env")

    try:
        from src.database import db
    except Exception as error:
        raise SystemExit(
            "Nao foi possivel inicializar src.database para identificar o projeto "
            f"Firestore: {error}"
        ) from error

    try:
        project_id = db.project
    except Exception as error:
        raise SystemExit(
            "Nao foi possivel obter db.project do cliente Firestore inicializado "
            f"em src.database: {error}"
        ) from error

    if not project_id:
        raise SystemExit(
            "src.database inicializou o Firestore, mas db.project esta vazio; "
            "nao e seguro continuar sem identificar o projeto."
        )
    return db, project_id


def require_safe_execution(
    *,
    dry_run: bool,
    production: bool,
    emulator_host: str | None,
    project_id: str,
    input_func=input,
) -> None:
    if emulator_host or dry_run:
        return
    if not production:
        raise SystemExit(
            "SEGURANCA: migracao real exige --producao."
        )

    confirmation = input_func(
        f'Digite o project_id "{project_id}" para confirmar a migracao real: '
    )
    if confirmation.strip() != project_id:
        raise SystemExit("Confirmacao cancelada: project_id incorreto.")


def migrate(db, dry_run: bool = False, report_path: Path | None = None) -> dict:
    tournaments = db.collection("tournaments").stream()
    source_by_tournament: dict[str, list[str]] = {}

    for tournament in tournaments:
        data = tournament.to_dict() or {}
        source_by_tournament[tournament.id] = collect_source_ids(data)

    all_ids = sorted({
        video_id
        for tournament_ids in source_by_tournament.values()
        for video_id in tournament_ids
    })
    global_collection = db.collection("videos")
    refs = [global_collection.document(video_id) for video_id in all_ids]
    global_videos = []
    for ref_chunk in chunks(refs):
        global_videos.extend(db.get_all(ref_chunk))
    metadata_by_id = {
        snapshot.id: snapshot.to_dict()
        for snapshot in global_videos
        if snapshot.exists
    }

    orphan_rows = []
    copied_by_tournament: dict[str, int] = defaultdict(int)
    for tournament_id in source_by_tournament:
        copied_by_tournament[tournament_id] = 0

    for tournament_id, video_ids in source_by_tournament.items():
        tournament_ref = db.collection("tournaments").document(tournament_id)
        videos_collection = tournament_ref.collection("videos")
        batch = db.batch() if not dry_run else None
        batch_count = 0
        destination_refs = [
            videos_collection.document(video_id)
            for video_id in video_ids
            if video_id in metadata_by_id
        ]
        existing_ids = set()
        for ref_chunk in chunks(destination_refs):
            existing_ids.update(
                snapshot.id
                for snapshot in db.get_all(ref_chunk)
                if snapshot.exists
            )

        for video_id in video_ids:
            metadata = metadata_by_id.get(video_id)
            if not metadata:
                orphan_rows.append({
                    "torneio_id": tournament_id,
                    "video_id": video_id,
                })
                continue

            document = {
                "video_id": video_id,
                "url": metadata.get("url", ""),
                "nome": metadata.get("nome", ""),
            }
            if dry_run:
                if video_id not in existing_ids:
                    copied_by_tournament[tournament_id] += 1
                continue

            if video_id in existing_ids:
                continue

            batch.set(videos_collection.document(video_id), document)
            batch_count += 1
            copied_by_tournament[tournament_id] += 1

            if batch_count >= 400:
                batch.commit()
                batch = db.batch()
                batch_count = 0

        if not dry_run and batch_count:
            batch.commit()

    if report_path:
        with report_path.open("w", encoding="utf-8-sig", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=["torneio_id", "video_id"])
            writer.writeheader()
            writer.writerows(orphan_rows)

    return {
        "tournaments": len(source_by_tournament),
        "source_ids": len(all_ids),
        "copied_by_tournament": dict(copied_by_tournament),
        "orphans": orphan_rows,
    }


def main() -> None:
    emulator_host = os.getenv("FIRESTORE_EMULATOR_HOST")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dry-run", action="store_true", help="Mostra a migracao sem escrever no Firestore")
    parser.add_argument(
        "--producao",
        action="store_true",
        help="Autoriza explicitamente uma migracao real contra o Firestore",
    )
    parser.add_argument(
        "--report",
        type=Path,
        default=Path("migration_orphans.csv"),
        help="CSV de IDs sem metadata na colecao global",
    )
    args = parser.parse_args()

    if emulator_host:
        db, project_id = load_firestore_db(emulator_host)
        print(f"AMBIENTE: FIRESTORE EMULATOR ({emulator_host})")
    else:
        db, project_id = load_firestore_db(emulator_host)
        print("!! ATENCAO: MIGRACAO NO FIRESTORE REAL !!")
        print(f"FIRESTORE PROJECT ID: {project_id}")

    require_safe_execution(
        dry_run=args.dry_run,
        production=args.producao,
        emulator_host=emulator_host,
        project_id=project_id,
    )

    result = migrate(db, dry_run=args.dry_run, report_path=args.report)
    mode = "DRY-RUN" if args.dry_run else "MIGRACAO"
    print(f"{mode}: {result['tournaments']} torneios, {result['source_ids']} IDs distintos")
    print("Copiados por torneio:")
    for tournament_id, count in sorted(result["copied_by_tournament"].items()):
        print(f"  {tournament_id}: {count}")
    print(f"IDs sem metadata global: {len(result['orphans'])}")
    print(f"Relatorio: {args.report}")

    for row in result["orphans"]:
        print(f"  {row['torneio_id']}: {row['video_id']}")


if __name__ == "__main__":
    main()
