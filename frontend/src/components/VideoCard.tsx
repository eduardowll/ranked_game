import type { VideoItem } from '../services/api';

function getVideoId(video: VideoItem) {
  return video.video_id ||
    video.url.match(/(?:v=|be\/|embed\/|shorts\/)([A-Za-z0-9_-]{11})/)?.[1];
}

interface VideoCardProps {
  video: VideoItem;
  onClick: () => void;
  hidden?: boolean;
  revealed?: boolean;
  canChoose?: boolean;
  onReveal?: () => void;
  accent?: 'red' | 'blue';
  label?: string;
}

export default function VideoCard({ video, onClick, hidden = false, revealed = false, canChoose = true, onReveal, accent = 'red', label }: VideoCardProps) {
  const titulo = video.nome?.trim() || 'Sem título';
  const videoId = getVideoId(video);
  const coberto = hidden && !revealed;

  return (
    <article
      className={`video-card video-card-${accent}`}
      role="button"
      tabIndex={0}
      aria-label={coberto ? `Revelar ${label ?? 'vídeo'}` : canChoose ? `Escolher ${titulo}` : 'Revele os dois vídeos antes de votar'}
      onClick={() => {
        if (!coberto && canChoose) onClick();
      }}
      onKeyDown={(event) => {
        if (!coberto && canChoose && (event.key === 'Enter' || event.key === ' ')) onClick();
      }}
    >
      {label && <p className="video-card__label">{label}</p>}
      {coberto ? (
        <div
          className="video-card__cover"
          role="button"
          tabIndex={0}
          aria-label={`Clique para revelar ${label ?? 'vídeo'}`}
          onClick={(event) => {
            event.stopPropagation();
            onReveal?.();
          }}
          onKeyDown={(event) => {
            if (event.key === 'Enter' || event.key === ' ') {
              event.stopPropagation();
              onReveal?.();
            }
          }}
        >
          <span aria-hidden="true" className="video-card__cover-icon">?</span>
          <span>Clique para revelar</span>
        </div>
      ) : videoId ? (
        <iframe
          src={`https://www.youtube.com/embed/${videoId}?rel=0`}
          title={titulo}
          allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share"
          allowFullScreen
          style={{ width: '100%', aspectRatio: '16 / 9', border: 0, borderRadius: '12px', display: 'block' }}
        />
      ) : (
        <a href={video.url} target="_blank" rel="noreferrer" onClick={(event) => event.stopPropagation()}>
          Abrir vídeo no YouTube
        </a>
      )}
      <h3 className="video-card__title">
        {coberto ? 'Título oculto' : titulo}
      </h3>
      {!canChoose && !coberto && <p className="video-card__wait">Revele o outro vídeo para votar</p>}
      <button
        type="button"
        className="video-card__choose"
        disabled={coberto || !canChoose}
        onClick={(event) => {
          event.stopPropagation();
          if (!coberto && canChoose) onClick();
        }}
      >
        Escolher este vídeo
      </button>
    </article>
  );
}
