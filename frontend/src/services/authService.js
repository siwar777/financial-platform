import { ROLES } from '../utils/roles';
import { API } from './api';

export async function login(email, motDePasse) {
  const reponse = await fetch(`${API}/auth/login`, {
    method: 'POST',
    body: new URLSearchParams({ username: email, password: motDePasse }),
  });
  if (!reponse.ok) throw new Error('E-mail ou mot de passe incorrect.');
  const { access_token: token } = await reponse.json();

  const moi = await fetch(`${API}/auth/me`, { headers: { Authorization: `Bearer ${token}` } });
  const { role } = await moi.json();
  // L'API écrit une apostrophe droite, l'interface une apostrophe typographique.
  const connu = Object.values(ROLES).find((r) => r === role.replace("'", '’'));
  if (!connu) throw new Error('Ce rôle n’a pas d’espace entreprise.');
  return { token, role: connu };
}

export async function signup() {
  throw new Error('L’inscription n’est pas encore reliée à l’API.');
}
