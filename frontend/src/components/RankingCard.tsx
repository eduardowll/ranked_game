import type { VideoRankingItem } from '../services/api';

interface RankingCardProps {
  video: VideoRankingItem;
  position: number;
}

export default function RankingCard({ video, position }: RankingCardProps) {
  return (
    <article className="ranking-card">
      <strong className="ranking-card-position">#{position}</strong>
      <div className="ranking-card-info">
        <strong className="ranking-card-name">{video.nome || video.video_id}</strong>
        <div className="ranking-card-wins">{video.torneios_vencidos} vitórias em torneios</div>
      </div>
      <strong className="ranking-card-percentage">{video.porcentagem_vitoria}%</strong>
    </article>
  );
}
