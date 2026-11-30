import type { VideoItem } from '../services/api';

interface VideoCatalogCardProps {
  video: VideoItem;
  onRemove: () => void;
  onEdit: () => void;
  podeRemover: boolean;
}

export default function VideoCatalogCard({ video, onRemove, onEdit, podeRemover }: VideoCatalogCardProps) {
  return (
    <article className="catalog-card">
      <div>
        <strong>{video.nome}</strong>
        <div>{video.url}</div>
      </div>
      <div style={{ display: 'flex', gap: '0.5rem' }}>
        <a href={video.url} target="_blank" rel="noreferrer">YouTube</a>
        {podeRemover && <button type="button" onClick={onEdit}>Editar</button>}
        {podeRemover && <button type="button" onClick={onRemove}>Remover</button>}
      </div>
    </article>
  );
}
