import { formatDT } from '../utils/format';

export default function StatCard({ titre, valeur }) {
  return (
    <div className="carte">
      <span>{titre}</span>
      <strong>{formatDT(valeur)}</strong>
    </div>
  );
}
