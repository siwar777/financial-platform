import { getTransactions } from './transactionService';

const SOLDE_INITIAL = 20000;

// Données fictives : à remplacer par la réponse du modèle de prévision (M1).
export function getPrevisions() {
  const actuel = getTransactions().reduce((s, t) => s + t.montant, SOLDE_INITIAL);
  return [
    { jours: 0, solde: actuel },
    { jours: 30, solde: actuel + 2500 },
    { jours: 60, solde: actuel - 6000 },
    { jours: 90, solde: actuel - 11000 },
  ];
}
