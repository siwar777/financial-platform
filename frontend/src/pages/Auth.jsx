import { useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { api } from '../api/client';
import { useAuth } from '../auth/AuthContext';
import { Field, Notice } from '../components/ui';
import { passwordProblem } from '../utils/password';

function AuthShell({ title, children }) {
  return (
    <main className="auth">
      <section className="auth-side">
        <span className="brand">Trésorerie</span>
        <p>Vos relevés bancaires, lus et classés : soldes, flux et opérations à vérifier.</p>
      </section>
      <section className="auth-main">
        <div className="auth-box">
          <h1>{title}</h1>
          {children}
        </div>
      </section>
    </main>
  );
}

export function Login() {
  const { login, notice } = useAuth();
  const { state } = useLocation();
  const navigate = useNavigate();
  const [email, setEmail] = useState(state?.email ?? '');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  async function submit(event) {
    event.preventDefault();
    setBusy(true);
    setError('');
    try {
      await login(email, password);
      navigate('/', { replace: true });
    } catch (e) {
      setError(e.message);
      setBusy(false);
    }
  }

  return (
    <AuthShell title="Se connecter">
      <Notice kind="success">{state?.registered && 'Entreprise inscrite. Vous pouvez vous connecter.'}</Notice>
      <Notice kind="error">{error || notice}</Notice>
      <form onSubmit={submit}>
        <Field label="E-mail">
          <input type="email" required autoComplete="username" value={email} onChange={(e) => setEmail(e.target.value)} />
        </Field>
        <Field label="Mot de passe">
          <input type="password" required autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} />
        </Field>
        <button disabled={busy}>{busy ? 'Connexion…' : 'Se connecter'}</button>
      </form>
      <p><Link to="/inscription">Inscrire une nouvelle entreprise</Link></p>
    </AuthShell>
  );
}

const EMPTY = {
  raison_sociale: '', matricule_fiscal: '', secteur_activite: '', ville: '',
  admin_prenom: '', admin_nom: '', admin_email: '', admin_password: '',
};

export function Register() {
  const navigate = useNavigate();
  const [form, setForm] = useState(EMPTY);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const bind = (name) => ({ value: form[name], onChange: (e) => setForm({ ...form, [name]: e.target.value }) });

  async function submit(event) {
    event.preventDefault();
    const problem = passwordProblem(form.admin_password);
    if (problem) return setError(problem);
    setBusy(true);
    setError('');
    try {
      await api.registerCompany({
        ...form,
        secteur_activite: form.secteur_activite || null,
        ville: form.ville || null,
      });
      navigate('/connexion', { state: { registered: true, email: form.admin_email } });
    } catch (e) {
      setError(e.message);
      setBusy(false);
    }
  }

  return (
    <AuthShell title="Inscrire une entreprise">
      <Notice kind="error">{error}</Notice>
      <form onSubmit={submit}>
        <fieldset>
          <legend>Entreprise</legend>
          <Field label="Raison sociale"><input required minLength={2} maxLength={200} {...bind('raison_sociale')} /></Field>
          <Field label="Matricule fiscal"><input required minLength={5} maxLength={50} {...bind('matricule_fiscal')} /></Field>
          <div className="pair">
            <Field label="Secteur (facultatif)"><input maxLength={100} {...bind('secteur_activite')} /></Field>
            <Field label="Ville (facultatif)"><input maxLength={100} {...bind('ville')} /></Field>
          </div>
        </fieldset>
        <fieldset>
          <legend>Administrateur</legend>
          <div className="pair">
            <Field label="Prénom"><input required maxLength={100} autoComplete="given-name" {...bind('admin_prenom')} /></Field>
            <Field label="Nom"><input required maxLength={100} autoComplete="family-name" {...bind('admin_nom')} /></Field>
          </div>
          <Field label="E-mail"><input type="email" required autoComplete="email" {...bind('admin_email')} /></Field>
          <Field label="Mot de passe" hint="8 caractères minimum, avec au moins une lettre et un chiffre.">
            <input type="password" required autoComplete="new-password" {...bind('admin_password')} />
          </Field>
        </fieldset>
        <button disabled={busy}>{busy ? 'Inscription…' : 'Inscrire l’entreprise'}</button>
      </form>
      <p><Link to="/connexion">J’ai déjà un compte</Link></p>
    </AuthShell>
  );
}
