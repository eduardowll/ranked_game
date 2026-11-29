from src.database import db
from src.models.tournament import VideoItem

class VideoRepository:
    def __init__(self):
        self.collection = db.collection('videos')

    def save_video(self, video: VideoItem):
        """Salva ou atualiza um vídeo no banco usando o ID do YouTube como chave"""
        doc_ref = self.collection.document(video.video_id)
        doc_ref.set(video.model_dump())
        return video

    def get_video(self, video_id: str) -> VideoItem:
        """Busca um vídeo específico pelo ID"""
        doc = self.collection.document(video_id).get()
        if doc.exists:
            return VideoItem(**doc.to_dict())
        return None

    def get_all_videos(self):
        """Busca todos os vídeos cadastrados para o ranking global"""
        docs = self.collection.stream()
        return [VideoItem(**doc.to_dict()) for doc in docs]

    def delete_video(self, video_id: str):
        self.collection.document(video_id).delete()

    def replace_video(self, old_video_id: str, video: VideoItem):
        batch = db.batch()
        if old_video_id != video.video_id:
            batch.delete(self.collection.document(old_video_id))
        batch.set(self.collection.document(video.video_id), video.model_dump())
        batch.commit()


class TournamentVideoRepository:
    def __init__(self):
        self.tournaments = db.collection('tournaments')

    def _collection(self, tournament_id: str):
        return self.tournaments.document(tournament_id).collection('videos')

    def get_video(self, tournament_id: str, video_id: str) -> VideoItem:
        snapshot = self._collection(tournament_id).document(video_id).get()
        if snapshot.exists:
            return VideoItem(**snapshot.to_dict())
        return None

    def get_all_videos(self, tournament_id: str):
        refs = [reference for reference in self._collection(tournament_id).list_documents()]
        snapshots = db.get_all(refs) if refs else []
        return [
            VideoItem(**snapshot.to_dict())
            for snapshot in snapshots
            if snapshot.exists
        ]

    def get_all_video_ids(self, tournament_id: str):
        refs = [reference for reference in self._collection(tournament_id).list_documents()]
        snapshots = db.get_all(refs) if refs else []
        return [snapshot.id for snapshot in snapshots if snapshot.exists]
