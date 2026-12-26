import { useState } from 'react';
import { api } from '../api/client';
import { useAuth } from '../auth/AuthContext';
import { canManageAccounts } from '../auth/roles';
import { Field, Modal, Notice, PageHeader, Status } from '../components/ui';
import { useAsync } from '../components/useAsync';
import { amount, day } from '../utils/format';

export default function Accounts() {
  const { user } = useAuth();
  const state = useAsync(() => api.accounts());
  const [adding, setAdding] = useState(false);
  const [done, setDone] = useState('');

  return (
    <>
      <PageHeader title="Comptes bancaires"
        actions={canManageAccounts(user.role) && <button onClick={() => { setDone(''); setAdding(true); }}>Ajouter un compte</button>} />
      <Notice kind="success">{done}</Notice>
      <Status state={state} empty={state.data?.length === 0} emptyText="Aucun compte bancaire enregistré.">
        <div className="table-wrap">
          <table>
            <thead><tr><th>Intitulé</th><th>Banque</th><th>RIB / IBAN</th><th>Ouverture</th><th className="num">Solde initial (TND)</th><th className="num">Découvert autorisé</th><th>Statut</th></tr></thead>
            <tbody>
              {(state.data ?? []).map((a) => (
                <tr key={a.compte_id}>
                  <td>{a.intitule}<small>{a.type_compte}</small></td>
                  <td>{a.banque}{a.agence && <small>{a.agence}</small>}</td>
                  <td>{a.rib || a.iban || '—'}</td>
                  <td>{day(a.date_ouverture)}</td>
                  <td className="num">{amount(a.solde_initial)}</td>
                  <td className="num">{amount(a.decouvert_autorise)}</td>
                  <td>{a.statut}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Status>
      {adding && <AccountForm onClose={() => setAdding(false)} onSaved={(a) => { setAdding(false); setDone(`Compte « ${a.intitule} » ajouté.`); state.reload(); }} />}
    </>
  );
}

function AccountForm({ onClose, onSaved }) {
  const [form, setForm] = useState({ intitule: '', banque: '', agence: '', rib: '', iban: '', date_ouverture: '', solde_initial: '0', decouvert_autorise: '0' });
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const bind = (name) => ({ value: form[name], onChange: (e) => setForm({ ...form, [name]: e.target.value }) });

  async function submit(event) {
    event.preventDefault();
    setBusy(true);
    setError('');
    try {
      onSaved(await api.createAccount(Object.fromEntries(Object.entries(form).map(([k, v]) => [k, v === '' ? null : v]))));
    } catch (e) {
      setError(e.message);
      setBusy(false);
    }
  }

  return (
    <Modal title="Ajouter un compte" onClose={onClose}>
      <Notice kind="error">{error}</Notice>
      <form onSubmit={submit}>
        <Field label="Intitulé"><input required minLength={2} maxLength={150} {...bind('intitule')} /></Field>
        <div className="pair">
          <Field label="Banque"><input required minLength={2} maxLength={100} {...bind('banque')} /></Field>
          <Field label="Agence"><input maxLength={100} {...bind('agence')} /></Field>
          <Field label="RIB"><input maxLength={40} {...bind('rib')} /></Field>
          <Field label="IBAN"><input maxLength={40} {...bind('iban')} /></Field>
          <Field label="Date d’ouverture"><input type="date" {...bind('date_ouverture')} /></Field>
          <Field label="Solde initial (TND)"><input type="number" step="0.001" required {...bind('solde_initial')} /></Field>
          <Field label="Découvert autorisé (TND)"><input type="number" step="0.001" min="0" required {...bind('decouvert_autorise')} /></Field>
        </div>
        <button disabled={busy}>Ajouter le compte</button>
      </form>
    </Modal>
  );
}
