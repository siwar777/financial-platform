import { API } from './api';

export async function poserQuestion(question) {
  const session = JSON.parse(localStorage.getItem('session'));
  const reponse = await fetch(`${API}/assistant/ask`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${session?.token}` },
    body: JSON.stringify({ question }),
  });
  if (reponse.status === 401) return { texte: 'Session expirée. Déconnectez-vous puis reconnectez-vous.' };
  if (reponse.status === 403) return { texte: 'Votre rôle ne permet pas d’utiliser l’assistant.' };
  if (!reponse.ok) throw new Error(`Erreur ${reponse.status}`);
  const { answer, source } = await reponse.json();
  return { texte: answer, source };
}
