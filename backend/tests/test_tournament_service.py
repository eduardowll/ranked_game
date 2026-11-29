from src.models.tournament import TournamentTheme
from src.services.tournament_service import TournamentService
from src.models.tournament import VideoItem


class DummyTournamentRepo:
    def __init__(self):
        self.store = {}

    def create_tournament(self, theme):
        if theme.id is None:
            theme.id = "tournament-1"
        self.store[theme.id] = theme
        return theme

    def get_tournament(self, tournament_id):
        return self.store.get(tournament_id)

    def get_tournament_owner_uid(self, tournament_id):
        tournament = self.store.get(tournament_id)
        return tournament.owner_uid if tournament else None

    def get_tournament_status(self, tournament_id):
        tournament = self.store.get(tournament_id)
        return tournament.estado if tournament else None

    def register_match(self, tournament_id, winner_id, loser_id):
        return self.store[tournament_id]

    def complete_local_tournament(self, tournament_id, statistics):
        tournament = self.store[tournament_id]
        tournament.estatisticas_videos = statistics
        tournament.estado = 'aberto'
        return tournament

    def start_tournament(self, tournament_id):
        tournament = self.store[tournament_id]
        tournament.estado = 'em_andamento'
        return tournament


class DummyVideoRepo:
    def __init__(self):
        self.store = {}

    def get_video(self, video_id):
        return self.store.get(video_id)

    def save_video(self, video):
        self.store[video.video_id] = video
        return video


def test_create_new_tournament_starts_with_empty_catalog():
    service = TournamentService()
    service.tournament_repo = DummyTournamentRepo()
    service.video_repo = DummyVideoRepo()

    theme = service.create_new_tournament("Teste", "owner-1")

    assert theme.video_ids == []
    assert theme.owner_uid == "owner-1"


def test_get_shuffled_videos_for_tournament_builds_missing_video_data():
    service = TournamentService()
    service.tournament_repo = DummyTournamentRepo()
    service.video_repo = DummyVideoRepo()

    class DummyTournamentVideoRepo:
        def get_all_videos(self, tournament_id):
            return [
                VideoItem(video_id="dQw4w9WgXcQ", url="https://youtube.com/watch?v=dQw4w9WgXcQ", nome="Vídeo 1"),
                VideoItem(video_id="abc123xyz12", url="https://youtu.be/abc123xyz12", nome="Vídeo 2"),
            ]

    service.tournament_video_repo = DummyTournamentVideoRepo()

    theme = TournamentTheme(
        id="tournament-1",
        titulo="Teste",
        video_ids=["dQw4w9WgXcQ", "abc123xyz12"],
    )
    service.tournament_repo.store[theme.id] = theme

    videos = service.get_shuffled_videos_for_tournament(theme.id)

    assert len(videos) == 2
    assert {video.video_id for video in videos} == {"dQw4w9WgXcQ", "abc123xyz12"}


def test_catalog_write_requires_owner_and_open_status():
    service = TournamentService()
    service.tournament_repo = DummyTournamentRepo()
    theme = TournamentTheme(
        id="tournament-1",
        titulo="Teste",
        video_ids=[],
        owner_uid="owner-1",
        estado="aberto",
    )
    service.tournament_repo.store[theme.id] = theme

    try:
        service.assert_catalog_editable(theme.id, "another-owner")
        assert False, "Espera PermissionError"
    except PermissionError:
        pass

    theme.estado = "em_andamento"
    try:
        service.assert_catalog_editable(theme.id, "owner-1")
        assert False, "Espera ValueError"
    except ValueError as error:
        assert "aberto" in str(error)

    theme.owner_uid = None
    theme.estado = "aberto"
    try:
        service.assert_catalog_editable(theme.id, "owner-1")
        assert False, "Espera PermissionError"
    except PermissionError as error:
        assert "legado" in str(error)


def test_removed_video_cannot_be_used_in_match():
    service = TournamentService()
    service.tournament_repo = DummyTournamentRepo()
    theme = TournamentTheme(
        id="tournament-1",
        titulo="Teste",
        video_ids=["AAAAAAAAAAA"],
        owner_uid="owner-1",
        estado="em_andamento",
    )
    service.tournament_repo.store[theme.id] = theme

    try:
        service.register_match_winner(theme.id, "AAAAAAAAAAA", "BBBBBBBBBBB")
        assert False, "Espera ValueError"
    except ValueError as error:
        assert "removido do torneio" in str(error)


def test_catalog_is_isolated_between_tournaments():
    class DummyTournamentVideoRepo:
        def __init__(self):
            self.store = {
                "tournament-1": [VideoItem(video_id="AAAAAAAAAAA", url="https://a", nome="A")],
                "tournament-2": [VideoItem(video_id="BBBBBBBBBBB", url="https://b", nome="B")],
            }

        def get_all_videos(self, tournament_id):
            return self.store[tournament_id]

    service = TournamentService()
    service.tournament_repo = DummyTournamentRepo()
    service.tournament_video_repo = DummyTournamentVideoRepo()

    assert [video.video_id for video in service.tournament_video_repo.get_all_videos("tournament-1")] == ["AAAAAAAAAAA"]
    assert [video.video_id for video in service.tournament_video_repo.get_all_videos("tournament-2")] == ["BBBBBBBBBBB"]


def test_start_tournament_rejects_requested_bracket_larger_than_catalog():
    service = TournamentService()
    service.tournament_repo = DummyTournamentRepo()
    theme = TournamentTheme(
        id="tournament-1",
        titulo="Teste",
        video_ids=["AAAAAAAAAAA"],
        owner_uid="owner-1",
    )
    service.tournament_repo.store[theme.id] = theme

    try:
        service.start_tournament(theme.id, "16")
        assert False, "Espera ValueError"
    except ValueError as error:
        assert "possui 1 músicas" in str(error)
        assert "necessárias pelo menos 16" in str(error)


def test_save_result_rejects_statistics_for_removed_video():
    service = TournamentService()
    service.tournament_repo = DummyTournamentRepo()
    theme = TournamentTheme(
        id="tournament-1",
        titulo="Teste",
        video_ids=["AAAAAAAAAAA"],
        owner_uid="owner-1",
        estado="aberto",
    )
    service.tournament_repo.store[theme.id] = theme

    try:
        service.save_tournament_result(
            theme.id,
            "AAAAAAAAAAA",
            {"BBBBBBBBBBB": {"duelos_jogados": 1, "duelos_vencidos": 1}},
        )
        assert False, "Espera ValueError"
    except ValueError as error:
        assert "fora do torneio" in str(error)
