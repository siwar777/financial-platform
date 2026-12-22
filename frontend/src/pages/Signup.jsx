import { useState } from 'react';
import { Link, Navigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import AuthLayout from '../components/AuthLayout';
import Champ from '../components/Champ';

const VIDE = { entreprise: '', nom: '', email: '', motDePasse: '', confirmation: '' };

export default function Signup() {
  const { token, inscrire } = useAuth();
  const [f, setF] = useState(VIDE);
  const [erreur, setErreur] = useState('');

  if (token) return <Navigate to="/" replace />;

  const champ = (name) => ({
    name,
    value: f[name],
    onChange: (e) => setF({ ...f, [name]: e.target.value }),
  });

  const envoyer = async (e) => {
    e.preventDefault();
    setErreur('');
    if (f.motDePasse !== f.confirmation) {
      setErreur('Les deux mots de passe sont différents.');
      return;
    }
    try {
      await inscrire(f);
    } catch (err) {
      setErreur(err.message);
    }
  };

  return (
    <AuthLayout titre="Créer un compte" sousTitre="Inscrivez votre entreprise.">
      <form onSubmit={envoyer}>
        <Champ label="Nom de l’entreprise" {...champ('entreprise')} />
        <Champ label="Votre nom complet" autoComplete="name" {...champ('nom')} />
        <Champ label="E-mail" type="email" autoComplete="email" {...champ('email')} />
        <Champ label="Mot de passe (8 caractères min.)" type="password" minLength={8} autoComplete="new-password" {...champ('motDePasse')} />
        <Champ label="Confirmer le mot de passe" type="password" autoComplete="new-password" {...champ('confirmation')} />
        {erreur && <p className="auth-erreur" role="alert">{erreur}</p>}
        <button type="submit" className="auth-bouton">Créer le compte</button>
      </form>
      <p>Déjà inscrit ? <Link to="/login">Se connecter</Link></p>
    </AuthLayout>
  );
}
