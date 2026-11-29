import json
import random
import re
from typing import List
from urllib import request, error

from src.repositories.tournament_repository import TournamentRepository
from src.repositories.video_repository import VideoRepository, TournamentVideoRepository
from src.models.tournament import VideoItem, TournamentTheme
from src.services.youtube_search_service import search_youtube_videos
from src.database import db

class TournamentService:
    def __init__(self):
        # Conecta com a camada de banco de dados
        self.tournament_repo = TournamentRepository()
        self.video_repo = VideoRepository()
        self.tournament_video_repo = TournamentVideoRepository()

    @staticmethod
    def normalize_video_id(value: str) -> str:
        """Aceita tanto URL do YouTube quanto ID direto e devolve o ID do vídeo."""
        if value is None:
            raise ValueError("ID ou URL de vídeo inválido.")

        texto = str(value).strip()
        if not texto:
            raise ValueError("ID ou URL de vídeo inválido.")

        padrao_id = r"(?:v=|be/|embed/|shorts/)([A-Za-z0-9_-]{11})"
        match = re.search(padrao_id, texto)
        if match:
            return match.group(1)

        if re.fullmatch(r"[A-Za-z0-9_-]{11}", texto):
            return texto

        raise ValueError(f"URL ou ID de vídeo inválido: {value}")

    def assert_catalog_editable(self, tournament_id: str, owner_uid: str):
        tournament = self.tournament_repo.get_tournament(tournament_id)
        if not tournament:
            raise ValueError("Torneio não encontrado.")

        tournament_owner = self.tournament_repo.get_tournament_owner_uid(tournament_id)
        if not tournament_owner:
            raise PermissionError("Este torneio legado não possui proprietário. Atribua um dono antes de editar o catálogo.")
        if tournament_owner != owner_uid:
            raise PermissionError("Somente o proprietário pode editar o catálogo deste torneio.")

        status = self.tournament_repo.get_tournament_status(tournament_id)
        if status != 'aberto':
            raise ValueError("O catálogo só pode ser alterado enquanto o torneio estiver aberto.")

    def resolve_video_metadata(self, raw_value: str) -> VideoItem:
        video_id = self.normalize_video_id(raw_value)
        cached = self.video_repo.get_video(video_id)
        if cached:
            return cached

        video_url = raw_value.strip()
        if "youtube.com" not in video_url and "youtu.be" not in video_url:
            video_url = f"https://www.youtube.com/watch?v={video_id}"
        title = self.get_youtube_title_from_url(video_url)
        return VideoItem(
            video_id=video_id,
            url=video_url,
            nome=title or f"Vídeo {video_id[:8]}",
        )

    @staticmethod
    def get_youtube_title_from_url(video_url: str) -> str:
        """Tenta obter o título real do vídeo via oEmbed do YouTube."""
        try:
            url = f"https://noembed.com/embed?format=json&url={video_url}"
            with request.urlopen(url, timeout=10) as resposta:
                payload = json.loads(resposta.read().decode('utf-8'))
                if payload.get('title'):
                    return payload['title']
        except (error.URLError, error.HTTPError, ValueError, TimeoutError):
            pass
        return ""

    def create_new_tournament(self, titulo: str, owner_uid: str) -> TournamentTheme:
        """Cria um torneio com um catálogo próprio vazio."""
        novo_tema = TournamentTheme(
            titulo=titulo,
            video_ids=[],
            owner_uid=owner_uid,
            estatisticas_videos={},
        )
        return self.tournament_repo.create_tournament(novo_tema)

    def get_tournament_videos(self, tournament_id: str):
        if not self.tournament_repo.get_tournament(tournament_id):
            raise ValueError("Torneio não encontrado.")
        return self.tournament_video_repo.get_all_videos(tournament_id)

    def add_video_to_tournament(self, tournament_id: str, owner_uid: str, raw_value: str) -> VideoItem:
        self.assert_catalog_editable(tournament_id, owner_uid)
        video = self.resolve_video_metadata(raw_value)
        tournament = self.tournament_repo.get_tournament(tournament_id)

        batch = db.batch()
        subcollection = self.tournament_video_repo._collection(tournament_id)
        batch.set(subcollection.document(video.video_id), video.model_dump())

        video_ids = list(tournament.video_ids)
        if video.video_id not in video_ids:
            video_ids.append(video.video_id)

        statistics = dict(tournament.estatisticas_videos or {})
        statistics.setdefault(video.video_id, {
            'duelos_jogados': 0,
            'duelos_vencidos': 0,
            'torneios_vencidos': 0,
        })
        tournament_ref = self.tournament_repo.collection.document(tournament_id)
        batch.update(tournament_ref, {
            'video_ids': video_ids,
            'estatisticas_videos': statistics,
        })
        batch.commit()
        return video

    def update_tournament_video(self, tournament_id: str, owner_uid: str, old_video_id: str, raw_value: str) -> VideoItem:
        self.assert_catalog_editable(tournament_id, owner_uid)
        tournament = self.tournament_repo.get_tournament(tournament_id)
        if old_video_id not in tournament.video_ids:
            raise ValueError("Música não encontrada neste torneio.")

        video = self.resolve_video_metadata(raw_value)
        if video.video_id != old_video_id:
            existing = self.tournament_video_repo.get_video(tournament_id, video.video_id)
            if existing:
                raise ValueError("Essa música já está cadastrada neste torneio.")

        batch = db.batch()
        subcollection = self.tournament_video_repo._collection(tournament_id)
        if video.video_id != old_video_id:
            batch.delete(subcollection.document(old_video_id))

        batch.set(subcollection.document(video.video_id), video.model_dump())
        video_ids = list(dict.fromkeys(
            video.video_id if video_id == old_video_id else video_id
            for video_id in tournament.video_ids
        ))
        statistics = dict(tournament.estatisticas_videos or {})
        if video.video_id != old_video_id:
            if old_video_id in statistics:
                statistics[video.video_id] = statistics.pop(old_video_id)
            else:
                statistics.setdefault(video.video_id, {
                    'duelos_jogados': 0,
                    'duelos_vencidos': 0,
                    'torneios_vencidos': 0,
                })
        batch.update(self.tournament_repo.collection.document(tournament_id), {
            'video_ids': video_ids,
            'estatisticas_videos': statistics,
        })
        batch.commit()
        return video

    def delete_tournament_video(self, tournament_id: str, owner_uid: str, video_id: str):
        self.assert_catalog_editable(tournament_id, owner_uid)
        tournament = self.tournament_repo.get_tournament(tournament_id)
        if video_id not in tournament.video_ids:
            raise ValueError("Música não encontrada neste torneio.")

        batch = db.batch()
        subcollection = self.tournament_video_repo._collection(tournament_id)
        batch.delete(subcollection.document(video_id))
        statistics = dict(tournament.estatisticas_videos or {})
        statistics.pop(video_id, None)
        batch.update(self.tournament_repo.collection.document(tournament_id), {
            'video_ids': [item for item in tournament.video_ids if item != video_id],
            'estatisticas_videos': statistics,
        })
        batch.commit()

    def search_music_candidates(self, musica: str, artista: str, tournament_id: str) -> List[dict]:
        """Busca candidatos no YouTube e marca os que já estão no catálogo deste torneio."""
        if not self.tournament_repo.get_tournament(tournament_id):
            raise ValueError("Torneio não encontrado.")
        candidates = search_youtube_videos(musica, artista)
        registered_ids = set(self.tournament_video_repo.get_all_video_ids(tournament_id))
        for candidate in candidates:
            candidate['ja_cadastrado'] = candidate['video_id'] in registered_ids
        return candidates

    def delete_tournament(self, tournament_id: str, owner_uid: str):
        tournament = self.tournament_repo.get_tournament(tournament_id)
        if not tournament:
            raise ValueError('Torneio não encontrado.')
        if tournament.owner_uid != owner_uid:
            raise PermissionError('Somente o proprietário pode excluir este torneio.')
        self.tournament_repo.delete_tournament(tournament_id)

    def get_shuffled_videos_for_tournament(self, tournament_id: str) -> List[VideoItem]:
        """
        Busca todos os vídeos do torneio e devolve uma lista 100% embaralhada.
        A lógica de byes (pular rodada) para números ímpares ou listas 
        gigantes será gerenciada pela Fila (Queue) no Frontend React.
        """
        tema = self.tournament_repo.get_tournament(tournament_id)
        if not tema:
            raise ValueError("Torneio não encontrado.")

        ids_disponiveis = [self.normalize_video_id(valor) for valor in tema.video_ids]

        random.shuffle(ids_disponiveis)

        catalog_videos = self.tournament_video_repo.get_all_videos(tournament_id)
        videos_by_id = {video.video_id: video for video in catalog_videos}
        videos_para_duelar = []
        for v_id in ids_disponiveis:
            video_data = videos_by_id.get(v_id)
            if not video_data:
                continue
            videos_para_duelar.append(video_data)

        return videos_para_duelar

    def start_tournament(self, tournament_id: str, tamanho: str = 'max'):
        tema = self.tournament_repo.get_tournament(tournament_id)
        if not tema:
            raise ValueError('Torneio não encontrado.')

        if tamanho != 'max':
            try:
                tamanho_minimo = int(tamanho)
            except (TypeError, ValueError):
                raise ValueError("O tamanho da chave deve ser um número ou 'max'.")
            if tamanho_minimo < 2:
                raise ValueError("O tamanho da chave deve ser pelo menos 2 músicas.")
            if len(tema.video_ids) < tamanho_minimo:
                raise ValueError(
                    f"Este torneio possui {len(tema.video_ids)} músicas; "
                    f"são necessárias pelo menos {tamanho_minimo} para iniciar."
                )

        return self._build_match_response(
            self.tournament_repo.start_tournament(tournament_id)
        )

    def _build_match_response(self, tema: TournamentTheme):
        partida = tema.partida or {}
        catalog_videos = self.tournament_video_repo.get_all_videos(tema.id)
        videos_by_id = {video.video_id: video for video in catalog_videos}
        videos = []
        for video_id in partida.get('fila_ids', []):
            video = videos_by_id.get(video_id)
            if video:
                videos.append(video)
        return {
            'torneio_id': tema.id,
            'videos': videos,
            'partida': partida,
            'estado': tema.estado,
        }

    def get_all_tournaments(self) -> List[TournamentTheme]:
        return self.tournament_repo.get_all_tournaments()

    def get_tournament_ranking(self, tournament_id: str, page: int = 1, page_size: int = 20):
        tema = self.tournament_repo.get_tournament(tournament_id)
        if not tema:
            raise ValueError("Torneio não encontrado.")

        statistics = tema.estatisticas_videos or {}
        catalog_videos = self.tournament_video_repo.get_all_videos(tournament_id)
        videos_by_id = {video.video_id: video for video in catalog_videos}
        ordered_ids = sorted(
            tema.video_ids,
            key=lambda video_id: (
                statistics.get(video_id, {}).get('torneios_vencidos', 0),
                statistics.get(video_id, {}).get('duelos_vencidos', 0),
            ),
            reverse=True,
        )
        total = len(ordered_ids)
        start = (page - 1) * page_size
        ranking = []
        for video_id in ordered_ids[start:start + page_size]:
            video = videos_by_id.get(self.normalize_video_id(video_id))
            if not video:
                continue

            stats = statistics.get(video.video_id, {})
            duelos = stats.get('duelos_jogados', 0)
            duelos_vencidos = stats.get('duelos_vencidos', 0)
            porcentagem_vitoria = (duelos_vencidos / duelos * 100) if duelos else 0
            ranking.append({
                "video_id": video.video_id,
                "nome": video.nome,
                "url": video.url,
                "torneios_vencidos": stats.get('torneios_vencidos', 0),
                "duelos_jogados": duelos,
                "duelos_vencidos": duelos_vencidos,
                "porcentagem_vitoria": round(porcentagem_vitoria, 1),
            })

        return {
            'items': ranking,
            'total': total,
            'page': page,
            'page_size': page_size,
        }

    def register_match_winner(self, tournament_id: str, vencedor_id: str, perdedor_id: str):
        tema = self.tournament_repo.get_tournament(tournament_id)
        if not tema:
            raise ValueError('Torneio não encontrado.')
        tournament_video_ids = set(tema.video_ids)
        removed_ids = [
            video_id
            for video_id in (vencedor_id, perdedor_id)
            if video_id not in tournament_video_ids
        ]
        if removed_ids:
            raise ValueError(
                f"Vídeo removido do torneio não pode participar do duelo: {removed_ids[0]}."
            )
        tema = self.tournament_repo.register_match(tournament_id, vencedor_id, perdedor_id)
        return self._build_match_response(tema)

    def save_tournament_result(self, tournament_id: str, champion_id: str, statistics: dict):
        tema = self.tournament_repo.get_tournament(tournament_id)
        if not tema:
            raise ValueError('Torneio não encontrado.')
        if champion_id not in tema.video_ids:
            raise ValueError('Campeão não pertence a este torneio.')

        current_statistics = dict(tema.estatisticas_videos or {})
        for video_id, result in statistics.items():
            if video_id not in tema.video_ids:
                raise ValueError('Estatística contém vídeo fora do torneio.')
            previous = current_statistics.setdefault(video_id, {
                'duelos_jogados': 0,
                'duelos_vencidos': 0,
                'torneios_vencidos': 0,
            })
            previous['duelos_jogados'] += int(result.get('duelos_jogados', 0))
            previous['duelos_vencidos'] += int(result.get('duelos_vencidos', 0))

        champion_statistics = current_statistics.setdefault(champion_id, {
            'duelos_jogados': 0,
            'duelos_vencidos': 0,
            'torneios_vencidos': 0,
        })
        champion_statistics['torneios_vencidos'] += 1
        self.tournament_repo.complete_local_tournament(tournament_id, current_statistics)

    def finish_tournament(self, tournament_id: str, campeao_id: str):
        raise ValueError('A finalização é feita automaticamente ao registrar o último duelo.')