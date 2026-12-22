// Données fictives : à remplacer par les appels à l'API.
const transactions = [
  { id: 1, date: '2026-10-03', libelle: 'Facture client Delta', categorie: 'Ventes', montant: 11800 },
  { id: 2, date: '2026-10-28', libelle: 'Salaires octobre', categorie: 'Salaires', montant: -18000 },
  { id: 3, date: '2026-11-02', libelle: 'Facture client Alpha', categorie: 'Ventes', montant: 15000 },
  { id: 4, date: '2026-11-05', libelle: 'Loyer bureau', categorie: 'Loyer', montant: -2500 },
  { id: 5, date: '2026-11-10', libelle: 'Facture STEG', categorie: 'Énergie', montant: -780 },
  { id: 6, date: '2026-11-25', libelle: 'Salaires novembre', categorie: 'Salaires', montant: -18000 },
  { id: 7, date: '2026-12-08', libelle: 'Facture client Gamma', categorie: 'Ventes', montant: 7600 },
];

export const getTransactions = () => transactions;

// En mémoire seulement : les imports disparaissent si on recharge la page.
export function ajouterTransactions(nouvelles) {
  const dernier = Math.max(0, ...transactions.map((t) => t.id));
  nouvelles.forEach((t, i) => transactions.push({ ...t, id: dernier + i + 1 }));
}
