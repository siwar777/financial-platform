import { createContext, useContext, useState } from 'react';
import { login, signup } from '../services/authService';

const AuthContext = createContext(null);

function lireSession() {
  try {
    return JSON.parse(localStorage.getItem('session'));
  } catch {
    return null;
  }
}

export function AuthProvider({ children }) {
  const [session, setSession] = useState(lireSession);

  const ouvrirSession = (nouvelle) => {
    localStorage.setItem('session', JSON.stringify(nouvelle));
    setSession(nouvelle);
  };

  const connecter = async (email, motDePasse) => ouvrirSession(await login(email, motDePasse));
  const inscrire = async (infos) => ouvrirSession(await signup(infos));

  const deconnecter = () => {
    localStorage.removeItem('session');
    setSession(null);
  };

  const valeur = { token: session?.token, role: session?.role, connecter, inscrire, deconnecter };
  return <AuthContext.Provider value={valeur}>{children}</AuthContext.Provider>;
}

export const useAuth = () => useContext(AuthContext);
