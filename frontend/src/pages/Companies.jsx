import { useState } from 'react';
import { api } from '../api/client';
import { Modal, Notice, PageHeader, Status } from '../components/ui';
import { useAsync } from '../components/useAsync';
import { day } from '../utils/format';

export default function Companies() {
  const state = useAsync(() => api.companies());
  const [target, setTarget] = useState(null);
  const [error, setError] = useState('');
  const [done, setDone] = useState('');
  const next = target?.statut === 'Active' ? 'Suspended' : 'Active';

  async function confirm() {
    setError('');
    try {
      const result = await api.setCompanyStatus(target.tenant_id, next);
      setDone(`${result.raison_sociale} : ${result.statut === 'Active' ? 'réactivée' : 'suspendue'}.`);
      setTarget(null);
      state.reload();
    } catch (e) {
      setError(e.message);
    }
  }

  return (
    <>
      <PageHeader title="Entreprises">Comptes clients de la plateforme. Leurs données financières ne sont pas accessibles ici.</PageHeader>
      <Notice kind="success">{done}</Notice>
      <Status state={state} empty={state.data?.length === 0}>
        <div className="table-wrap">
          <table>
            <thead><tr><th>Entreprise</th><th>Secteur</th><th>Ville</th><th>Inscription</th><th className="num">Utilisateurs</th><th>Statut</th><th /></tr></thead>
            <tbody>
              {(state.data ?? []).map((c) => (
                <tr key={c.tenant_id}>
                  <td>{c.raison_sociale}</td>
                  <td>{c.secteur_activite ?? '—'}</td>
                  <td>{c.ville ?? '—'}</td>
                  <td>{day(c.date_inscription_plateforme)}</td>
                  <td className="num">{c.users}</td>
                  <td><span className={`tag ${c.statut === 'Active' ? 'ok' : 'off'}`}>{c.statut === 'Active' ? 'Active' : 'Suspendue'}</span></td>
                  <td><button className="link" onClick={() => { setDone(''); setError(''); setTarget(c); }}>{c.statut === 'Active' ? 'Suspendre' : 'Réactiver'}</button></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Status>
      {target && (
        <Modal title={`${next === 'Active' ? 'Réactiver' : 'Suspendre'} ${target.raison_sociale} ?`} onClose={() => setTarget(null)}>
          <Notice kind="error">{error}</Notice>
          <p>{next === 'Active' ? 'Ses utilisateurs pourront à nouveau se connecter.' : 'Ses utilisateurs ne pourront plus accéder à la plateforme.'}</p>
          <button onClick={confirm}>{next === 'Active' ? 'Réactiver l’entreprise' : 'Suspendre l’entreprise'}</button>
        </Modal>
      )}
    </>
  );
}
