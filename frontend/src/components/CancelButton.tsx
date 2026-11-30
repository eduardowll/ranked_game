interface CancelButtonProps {
  onClick: () => void;
}

export default function CancelButton({ onClick }: CancelButtonProps) {
  return (
    <button 
      type="button" 
      onClick={onClick}
      className="arena-compact-button cancel-button"
    >
      Interromper Partida
    </button>
  );
}