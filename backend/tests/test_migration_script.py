import sys
from types import SimpleNamespace

from scripts.migrate_tournament_videos import (
    collect_source_ids,
    load_firestore_db,
    migrate,
    require_safe_execution,
)


def test_collect_source_ids_unites_catalog_and_statistics_without_duplicates():
    data = {
        "video_ids": ["AAAAAAAAAAA", "BBBBBBBBBBB"],
        "estatisticas_videos": {
            "BBBBBBBBBBB": {"duelos_jogados": 3},
            "CCCCCCCCCCC": {"duelos_jogados": 1},
        },
    }

    assert collect_source_ids(data) == [
        "AAAAAAAAAAA",
        "BBBBBBBBBBB",
        "CCCCCCCCCCC",
    ]


class FakeSnapshot:
    def __init__(self, doc_id, data):
        self.id = doc_id
        self._data = data
        self.exists = data is not None

    def to_dict(self):
        return self._data


class FakeDocumentReference:
    def __init__(self, db, collection_path, doc_id):
        self.db = db
        self.collection_path = collection_path
        self.id = doc_id

    def get(self):
        return FakeSnapshot(
            self.id,
            self.db.documents.get(self.collection_path, {}).get(self.id),
        )

    def collection(self, name):
        return FakeCollection(self.db, f"{self.collection_path}/{self.id}/{name}")


class FakeCollection:
    def __init__(self, db, path):
        self.db = db
        self.path = path

    def stream(self):
        return [
            FakeSnapshot(doc_id, data)
            for doc_id, data in self.db.documents.get(self.path, {}).items()
        ]

    def document(self, doc_id):
        return FakeDocumentReference(self.db, self.path, doc_id)


class FakeBatch:
    def __init__(self, db):
        self.db = db
        self.writes = []

    def set(self, reference, data):
        self.writes.append((reference, data))

    def commit(self):
        for reference, data in self.writes:
            self.db.documents.setdefault(reference.collection_path, {})[reference.id] = data
        self.db.write_count += len(self.writes)
        self.writes.clear()


class FakeFirestore:
    def __init__(self):
        self.documents = {
            "tournaments": {
                "tournament-a": {
                    "video_ids": ["AAAAAAAAAAA"],
                    "estatisticas_videos": {},
                },
            },
            "videos": {
                "AAAAAAAAAAA": {
                    "video_id": "AAAAAAAAAAA",
                    "url": "https://youtube.com/watch?v=AAAAAAAAAAA",
                    "nome": "Original",
                },
            },
        }
        self.write_count = 0
        self.get_all_calls = []

    def collection(self, name):
        return FakeCollection(self, name)

    def batch(self):
        return FakeBatch(self)

    def get_all(self, references):
        self.get_all_calls.append(len(references))
        return [reference.get() for reference in references]


def test_migration_is_idempotent_and_dry_run_does_not_write():
    db = FakeFirestore()

    dry_run_result = migrate(db, dry_run=True)
    assert dry_run_result["copied_by_tournament"] == {"tournament-a": 1}
    assert db.write_count == 0
    assert "tournaments" in db.documents
    assert "tournament-a/videos" not in db.documents

    first_result = migrate(db)
    assert first_result["copied_by_tournament"] == {"tournament-a": 1}
    assert db.write_count == 1

    # Existing documents may have been edited after their initial migration.
    db.documents["tournaments/tournament-a/videos"]["AAAAAAAAAAA"]["nome"] = "Editado"
    db.write_count = 0

    second_result = migrate(db)
    assert second_result["copied_by_tournament"] == {"tournament-a": 0}
    assert db.write_count == 0
    assert db.documents["tournaments/tournament-a/videos"]["AAAAAAAAAAA"]["nome"] == "Editado"
    assert max(db.get_all_calls) <= 300


def test_real_migration_requires_production_and_project_confirmation():
    try:
        require_safe_execution(
            dry_run=False,
            production=False,
            emulator_host=None,
            project_id="real-project",
            input_func=lambda _prompt: "real-project",
        )
        assert False, "Esperava SystemExit"
    except SystemExit as error:
        assert "--producao" in str(error)

    try:
        require_safe_execution(
            dry_run=False,
            production=True,
            emulator_host=None,
            project_id="real-project",
            input_func=lambda _prompt: "wrong-project",
        )
        assert False, "Esperava SystemExit"
    except SystemExit as error:
        assert "project_id incorreto" in str(error)


def test_dry_run_real_and_emulator_do_not_require_confirmation():
    require_safe_execution(
        dry_run=True,
        production=False,
        emulator_host=None,
        project_id="real-project",
        input_func=lambda _prompt: (_ for _ in ()).throw(AssertionError("não deveria perguntar")),
    )
    require_safe_execution(
        dry_run=False,
        production=False,
        emulator_host="localhost:8080",
        project_id="demo-this-that",
        input_func=lambda _prompt: (_ for _ in ()).throw(AssertionError("não deveria perguntar")),
    )


def test_real_project_id_comes_from_src_database_after_loading_backend_dotenv(monkeypatch, tmp_path):
    events = []
    backend_env = tmp_path / ".env"

    fake_db = SimpleNamespace(project="firebase-admin-configured-project")
    monkeypatch.setitem(sys.modules, "src.database", SimpleNamespace(db=fake_db))
    monkeypatch.setattr(
        "dotenv.load_dotenv",
        lambda path: events.append(("dotenv", path)),
    )
    monkeypatch.setattr(
        "pathlib.Path.resolve",
        lambda self: tmp_path / "scripts" / "migrate_tournament_videos.py",
    )

    db, project_id = load_firestore_db(None)

    assert db is fake_db
    assert project_id == "firebase-admin-configured-project"
    assert events == [("dotenv", backend_env)]


def test_real_project_id_failure_has_clear_reason(monkeypatch):
    monkeypatch.setitem(sys.modules, "src.database", SimpleNamespace(db=SimpleNamespace(project=None)))
    monkeypatch.setattr("dotenv.load_dotenv", lambda _path: None)

    try:
        load_firestore_db(None)
        assert False, "Esperava SystemExit"
    except SystemExit as error:
        assert "db.project esta vazio" in str(error)
