import { useState } from 'react';
import { api } from '../api/client';
import { PageHeader, Pagination, Status } from '../components/ui';
import { useAsync } from '../components/useAsync';
import { amount, day } from '../utils/format';

const LEVELS = ['Élevée', 'Moyenne', 'Faible'];

export default function Anomalies() {
  const [level, setLevel] = useState('');
  const [page, setPage] = useState(1);
  const state = useAsync((signal) => api.anomalies({ gravite: level, page }, signal), [level, page]);
  const choose = (value) => { setLevel(value); setPage(1); };

  return (
    <>
      <PageHeader title="Anomalies">Doublons, montants aberrants, horaires et bénéficiaires inhabituels.</PageHeader>
      <div className="toolbar">
        <div className="segmented" role="group" aria-label="Gravité">
          <button aria-pressed={level === ''} onClick={() => choose('')}>Toutes</button>
          {LEVELS.map((l) => (
            <button key={l} aria-pressed={level === l} onClick={() => choose(l)}>
              {l}{state.data && ` (${state.data.counts[l]})`}
            </button>
          ))}
        </div>
      </div>
      <Status state={state} empty={state.data?.total === 0} emptyText="Aucune opération à vérifier.">
        {state.data && (
          <>
            <div className="table-wrap">
              <table>
                <thead>
                  <tr><th>Date</th><th>Libellé</th><th className="num">Montant (TND)</th><th>Raison</th><th>Gravité</th></tr>
                </thead>
                <tbody>
                  {state.data.items.map((a) => (
                    <tr key={a.transaction_id}>
                      <td>{day(a.date_operation)}</td>
                      <td>{a.libelle}</td>
                      <td className={`num ${a.montant_tnd < 0 ? 'out' : 'in'}`}>{amount(a.montant_tnd)}</td>
                      <td>{a.raison}</td>
                      <td><span className={`tag ${a.gravite === 'Élevée' ? 'off' : ''}`}>{a.gravite}</span></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Pagination page={state.data.page} pages={state.data.pages} total={state.data.total} onPage={setPage} />
          </>
        )}
      </Status>
    </>
  );
}
