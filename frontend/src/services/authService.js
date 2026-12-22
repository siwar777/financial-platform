import { ROLES } from '../utils/roles';

// Simulation : à remplacer par l'appel à l'API (backend) quand elle sera prête.
const COMPTES = {
  'demo@entreprise.tn': { motDePasse: 'demo1234', role: ROLES.ADMIN },
  'finance@entreprise.tn': { motDePasse: 'demo1234', role: ROLES.FINANCE },
  'comptable@entreprise.tn': { motDePasse: 'demo1234', role: ROLES.COMPTA },
};

export async function login(email, motDePasse) {
  const compte = COMPTES[email];
  if (compte && compte.motDePasse === motDePasse) {
    return { token: 'faux-jeton', role: compte.role };
  }
  throw new Error('E-mail ou mot de passe incorrect.');
}

// Le compte n'est pas enregistré tant que l'API n'est pas branchée.
export async function signup() {
  return { token: 'faux-jeton', role: ROLES.ADMIN };
}
