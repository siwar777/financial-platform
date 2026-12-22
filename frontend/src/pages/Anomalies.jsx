import { useState } from 'react';
import { getAnomalies } from '../services/anomalyService';
import { formatDT } from '../utils/format';

const CLASSES = { Élevée: 'haute', Moyenne: 'moyenne', Faible: 'faible' };

export default function Anomalies() {
  const [anomalies, setAnomalies] = useState(getAnomalies);
  const [gravite, setGravite] = useState('');

  const traiter = (id, statut) =>
    setAnomalies(anomalies.map((a) => (a.id === id ? { ...a, statut } : a)));

  const visibles = anomalies.filter((a) => !gravite || a.gravite === gravite);
  const restantes = anomalies.filter((a) => a.statut === 'À vérifier').length;

  return (
    <>
      <h1>Anomalies</h1>
      <p>{restantes} à vérifier. Données fictives.</p>

      <div className="filtres">
        <select value={gravite} onChange={(e) => setGravite(e.target.value)} aria-label="Gravité">
          <option value="">Toutes les gravités</option>
          {Object.keys(CLASSES).map((g) => <option key={g}>{g}</option>)}
        </select>
      </div>

      <div className="bloc table">
        <table>
          <thead>
            <tr><th>Date</th><th>Opération</th><th>Gravité</th><th className="droite">Montant</th><th>Décision</th></tr>
          </thead>
          <tbody>
            {visibles.map((a) => (
              <tr key={a.id}>
                <td>{a.date}</td>
                <td>{a.libelle}<br /><small>{a.raison}</small></td>
                <td><span className={`badge ${CLASSES[a.gravite]}`}>{a.gravite}</span></td>
                <td className="droite">{formatDT(a.montant)}</td>
                <td>
                  {a.statut === 'À vérifier' ? (
                    <>
                      <button onClick={() => traiter(a.id, 'Confirmée')}>Confirmer</button>{' '}
                      <button onClick={() => traiter(a.id, 'Ignorée')}>Ignorer</button>
                    </>
                  ) : a.statut}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {visibles.length === 0 && <p>Aucune anomalie pour cette gravité.</p>}
      </div>
    </>
  );
}
