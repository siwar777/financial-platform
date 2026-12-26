import { useState } from 'react';
import { api } from '../api/client';
import { useAuth } from '../auth/AuthContext';
import { ROLES } from '../auth/roles';
import { Field, Modal, Notice, PageHeader, Status } from '../components/ui';
import { useAsync } from '../components/useAsync';
import { dateTime } from '../utils/format';
import { passwordProblem } from '../utils/password';

const ASSIGNABLE = [ROLES.ADMIN, ROLES.FINANCE, ROLES.ACCOUNTANT];

export default function Users() {
  const { user, logout } = useAuth();
  const state = useAsync(() => api.users());
  const [editing, setEditing] = useState(null); // null, 'new' or a user row
  const [done, setDone] = useState('');

  function saved(result) {
    setEditing(null);
    // The token still carries the old role: sign in again after changing your own.
    if (result.user_id === user.user_id && (result.role !== user.role || result.statut !== 'Actif')) {
      logout('Votre rôle ou statut a changé. Reconnectez-vous.');
      return;
    }
    setDone(`${result.prenom} ${result.nom} : modifications enregistrées.`);
    state.reload();
  }

  return (
    <>
      <PageHeader title="Utilisateurs" actions={<button onClick={() => { setDone(''); setEditing('new'); }}>Ajouter un utilisateur</button>} />
      <Notice kind="success">{done}</Notice>
      <Status state={state} empty={state.data?.length === 0}>
        <div className="table-wrap">
          <table>
            <thead><tr><th>Nom</th><th>Rôle</th><th>Statut</th><th>Dernière connexion</th><th /></tr></thead>
            <tbody>
              {(state.data ?? []).map((u) => (
                <tr key={u.user_id}>
                  <td>{u.prenom} {u.nom}<small>{u.email}</small></td>
                  <td>{u.role}</td>
                  <td><span className={`tag ${u.statut === 'Actif' ? 'ok' : 'off'}`}>{u.statut}</span></td>
                  <td>{dateTime(u.derniere_connexion)}</td>
                  <td><button className="link" onClick={() => { setDone(''); setEditing(u); }}>Modifier</button></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Status>
      {editing && <UserForm target={editing === 'new' ? null : editing} onClose={() => setEditing(null)} onSaved={saved} />}
    </>
  );
}

function UserForm({ target, onClose, onSaved }) {
  const [form, setForm] = useState({
    prenom: target?.prenom ?? '', nom: target?.nom ?? '', email: target?.email ?? '',
    telephone: target?.telephone ?? '', role: target?.role ?? ROLES.ACCOUNTANT,
    statut: target?.statut ?? 'Actif', password: '',
  });
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const bind = (name) => ({ value: form[name], onChange: (e) => setForm({ ...form, [name]: e.target.value }) });

  async function submit(event) {
    event.preventDefault();
    if (form.password || !target) {
      const problem = passwordProblem(form.password);
      if (problem) return setError(problem);
    }
    setBusy(true);
    setError('');
    try {
      const { email, password, statut, ...common } = form;
      onSaved(target
        ? await api.updateUser(target.user_id, { ...common, statut, ...(password && { password }) })
        : await api.createUser({ ...common, email, password, telephone: form.telephone || null }));
    } catch (e) {
      setError(e.message);
      setBusy(false);
    }
  }

  return (
    <Modal title={target ? 'Modifier l’utilisateur' : 'Ajouter un utilisateur'} onClose={onClose}>
      <Notice kind="error">{error}</Notice>
      <form onSubmit={submit}>
        <div className="pair">
          <Field label="Prénom"><input required maxLength={100} {...bind('prenom')} /></Field>
          <Field label="Nom"><input required maxLength={100} {...bind('nom')} /></Field>
        </div>
        <Field label="E-mail"><input type="email" required disabled={Boolean(target)} {...bind('email')} /></Field>
        <Field label="Téléphone"><input maxLength={30} {...bind('telephone')} /></Field>
        <Field label="Rôle">
          <select {...bind('role')}>{ASSIGNABLE.map((r) => <option key={r}>{r}</option>)}</select>
        </Field>
        {target && (
          <Field label="Statut" hint="Un utilisateur inactif ne peut plus se connecter.">
            <select {...bind('statut')}><option>Actif</option><option>Inactif</option></select>
          </Field>
        )}
        <Field label={target ? 'Nouveau mot de passe (facultatif)' : 'Mot de passe'} hint="8 caractères minimum, avec au moins une lettre et un chiffre.">
          <input type="password" autoComplete="new-password" required={!target} {...bind('password')} />
        </Field>
        <button disabled={busy}>{target ? 'Enregistrer' : 'Ajouter l’utilisateur'}</button>
      </form>
    </Modal>
  );
}
