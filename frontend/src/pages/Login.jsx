import { useState } from 'react';
import { Link, Navigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import AuthLayout from '../components/AuthLayout';
import Champ from '../components/Champ';

export default function Login() {
  const { token, connecter } = useAuth();
  const [email, setEmail] = useState('');
  const [motDePasse, setMotDePasse] = useState('');
  const [erreur, setErreur] = useState('');

  if (token) return <Navigate to="/" replace />;

  const envoyer = async (e) => {
    e.preventDefault();
    setErreur('');
    try {
      await connecter(email, motDePasse);
    } catch (err) {
      setErreur(err.message);
    }
  };

  return (
    <AuthLayout titre="Se connecter" sousTitre="Accédez à l’espace de votre entreprise.">
      <form onSubmit={envoyer}>
        <Champ label="E-mail" type="email" autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} />
        <Champ label="Mot de passe" type="password" autoComplete="current-password" value={motDePasse} onChange={(e) => setMotDePasse(e.target.value)} />
        {erreur && <p className="auth-erreur" role="alert">{erreur}</p>}
        <button type="submit" className="auth-bouton">Se connecter</button>
      </form>
      <p>Pas encore de compte ? <Link to="/signup">Créer un compte</Link></p>
    </AuthLayout>
  );
}
