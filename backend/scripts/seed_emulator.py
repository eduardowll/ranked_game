"""Popula o Firestore Emulator com dados no formato legado para testes de migracao."""

from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


EMULATOR_HOST = "localhost:8080"


def require_emulator() -> None:
    host = os.getenv("FIRESTORE_EMULATOR_HOST")
    if host != EMULATOR_HOST:
        raise SystemExit(
            "SEGURANCA: defina FIRESTORE_EMULATOR_HOST=localhost:8080 "
            "antes de executar este script."
        )


def main() -> None:
    require_emulator()

    from google.cloud import firestore

    db = firestore.Client(project="demo-this-that")

    global_videos = [
        {
            "video_id": "AAAAAAAAAAA",
            "url": "https://www.youtube.com/watch?v=AAAAAAAAAAA",
            "nome": "Video A",
        },
        {
            "video_id": "BBBBBBBBBBB",
            "url": "https://www.youtube.com/watch?v=BBBBBBBBBBB",
            "nome": "Video B",
        },
        {
            "video_id": "CCCCCCCCCCC",
            "url": "https://www.youtube.com/watch?v=CCCCCCCCCCC",
            "nome": "Video C",
        },
        {
            "video_id": "DDDDDDDDDDD",
            "url": "https://www.youtube.com/watch?v=DDDDDDDDDDD",
            "nome": "Video D",
        },
        {
            "video_id": "EEEEEEEEEEE",
            "url": "https://www.youtube.com/watch?v=EEEEEEEEEEE",
            "nome": "Video E",
        },
    ]

    tournaments = {
        "torneio-a": {
            "titulo": "Torneio A",
            "video_ids": ["AAAAAAAAAAA", "BBBBBBBBBBB", "CCCCCCCCCCC"],
            "estatisticas_videos": {
                "AAAAAAAAAAA": {"duelos_jogados": 4, "duelos_vencidos": 3, "torneios_vencidos": 1},
                "BBBBBBBBBBB": {"duelos_jogados": 3, "duelos_vencidos": 2, "torneios_vencidos": 0},
                "CCCCCCCCCCC": {"duelos_jogados": 2, "duelos_vencidos": 1, "torneios_vencidos": 0},
            },
            "estado": "aberto",
            "owner_uid": "owner-a",
        },
        "torneio-b": {
            "titulo": "Torneio B",
            "video_ids": ["DDDDDDDDDDD", "EEEEEEEEEEE", "ORPHANID001"],
            "estatisticas_videos": {
                "DDDDDDDDDDD": {"duelos_jogados": 5, "duelos_vencidos": 4, "torneios_vencidos": 1},
                "EEEEEEEEEEE": {"duelos_jogados": 4, "duelos_vencidos": 2, "torneios_vencidos": 0},
                "ORPHANID001": {"duelos_jogados": 2, "duelos_vencidos": 1, "torneios_vencidos": 0},
            },
            "estado": "aberto",
            "owner_uid": "owner-b",
        },
    }

    batch = db.batch()
    for video in global_videos:
        batch.set(db.collection("videos").document(video["video_id"]), video)
    for tournament_id, data in tournaments.items():
        batch.set(db.collection("tournaments").document(tournament_id), data)
    batch.commit()

    print("Emulator seed concluido:")
    print("  videos: 5")
    print("  tournaments: 2")
    print("  torneio-b orfao: ORPHANID001")


if __name__ == "__main__":
    main()
