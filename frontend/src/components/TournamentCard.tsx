import type { TournamentItem } from '../services/api';

interface TournamentCardProps {
  torneio: TournamentItem;
  onClick: () => void;
  onDelete?: () => void;
}

export default function TournamentCard({ torneio, onClick, onDelete }: TournamentCardProps) {
  return (
    <article
      className={`tournament-card purple-panel${onDelete ? ' has-delete' : ''}`}
    >
      {onDelete && (
        <button
          type="button"
          className="tournament-card__delete"
          aria-label={`Excluir torneio ${torneio.titulo}`}
          onClick={(event) => {
            event.stopPropagation();
            onDelete();
          }}
        >
          ×
        </button>
      )}
      <button
        type="button"
        onClick={onClick}
        className="tournament-card__open"
      >
        <h2 className="tournament-card__title">{torneio.titulo}</h2>
        <p className="tournament-card__status">
          {torneio.estado === 'em_andamento' ? 'Em andamento' : 'Jogar'}
        </p>
      </button>
    </article>
  );
}