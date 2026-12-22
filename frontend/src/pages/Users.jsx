import { useState } from 'react';
import { getUtilisateurs } from '../services/userService';
import { ROLES } from '../utils/roles';

const FORMULAIRE_VIDE = { nom: '', email: '', role: ROLES.COMPTA };

export default function Users() {
  const [utilisateurs, setUtilisateurs] = useState(getUtilisateurs);
  const [f, setF] = useState(FORMULAIRE_VIDE);
  const [erreur, setErreur] = useState('');

  const modifier = (id, changement) =>
    setUtilisateurs(utilisateurs.map((u) => (u.id === id ? { ...u, ...changement } : u)));

  const ajouter = (e) => {
    e.preventDefault();
    if (utilisateurs.some((u) => u.email === f.email)) {
      setErreur('Cet e-mail est déjà utilisé.');
      return;
    }
    setErreur('');
    setUtilisateurs([...utilisateurs, { ...f, id: Date.now(), actif: true }]);
    setF(FORMULAIRE_VIDE);
  };

  return (
    <>
      <h1>Utilisateurs</h1>
      <p>Données fictives : les changements disparaissent au rechargement.</p>

      <form className="bloc filtres" onSubmit={ajouter}>
        <input placeholder="Nom complet" value={f.nom} onChange={(e) => setF({ ...f, nom: e.target.value })} required />
        <input type="email" placeholder="E-mail" value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} required />
        <select value={f.role} onChange={(e) => setF({ ...f, role: e.target.value })} aria-label="Rôle">
          {Object.values(ROLES).map((r) => <option key={r}>{r}</option>)}
        </select>
        <button className="principal">Ajouter</button>
        {erreur && <span className="erreur" role="alert">{erreur}</span>}
      </form>

      <div className="bloc table">
        <table>
          <thead>
            <tr><th>Nom</th><th>E-mail</th><th>Rôle</th><th>Statut</th><th></th></tr>
          </thead>
          <tbody>
            {utilisateurs.map((u, i) => (
              <tr key={u.id}>
                <td>{u.nom}</td>
                <td>{u.email}</td>
                <td>
                  <select value={u.role} disabled={i === 0} aria-label={`Rôle de ${u.nom}`}
                    onChange={(e) => modifier(u.id, { role: e.target.value })}>
                    {Object.values(ROLES).map((r) => <option key={r}>{r}</option>)}
                  </select>
                </td>
                <td>{u.actif ? 'Actif' : 'Suspendu'}</td>
                <td>
                  {i === 0 ? 'Propriétaire' : (
                    <button onClick={() => modifier(u.id, { actif: !u.actif })}>
                      {u.actif ? 'Suspendre' : 'Réactiver'}
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
