import { getTransactions } from './transactionService';
import { getAnomalies } from './anomalyService';
import { getPrevisions } from './forecastService';
import { formatDT } from '../utils/format';

// Assistant à règles (pas une IA) : à remplacer par l'API de l'assistant.
const somme = (liste) => liste.reduce((s, t) => s + Math.abs(t.montant), 0);

function parCategorie(liste) {
  const total = {};
  liste.forEach((t) => { total[t.categorie] = (total[t.categorie] ?? 0) - t.montant; });
  return Object.entries(total).map(([nom, valeur]) => ({ nom, valeur })).sort((a, b) => b.valeur - a.valeur);
}

function repondre(q) {
  const source = 'Données fictives de l’entreprise';
  let liste = getTransactions();
  let periode = 'sur toute la période';

  if (/ce mois|this month/.test(q)) {
    const mois = liste.map((t) => t.date.slice(0, 7)).sort().at(-1);
    liste = liste.filter((t) => t.date.startsWith(mois));
    periode = `pour ${mois}`;
  }
  const depenses = liste.filter((t) => t.montant < 0);
  const revenus = liste.filter((t) => t.montant > 0);

  if (/anomal|inhabituel|suspect|unusual/.test(q)) {
    const a = getAnomalies();
    return { texte: `${a.length} opérations inhabituelles : ${a.map((x) => `${x.libelle} (${x.raison})`).join(', ')}.`, source };
  }
  if (/prévi|futur|prochain|évolu|forecast|next/.test(q)) {
    const p = getPrevisions();
    return {
      texte: `Le solde prévu à 90 jours est de ${formatDT(p.at(-1).solde)}.`,
      graphique: p.map((x) => ({ nom: `${x.jours} j`, valeur: x.solde })),
      source,
    };
  }
  if (/catégorie|category|poste|plus (grosse|grande)|biggest/.test(q) && depenses.length) {
    const c = parCategorie(depenses);
    return { texte: `Votre plus gros poste ${periode} : ${c[0].nom}, ${formatDT(c[0].valeur)}.`, graphique: c, source };
  }
  if (/dépense|depense|expense|spen/.test(q)) return { texte: `Dépenses ${periode} : ${formatDT(somme(depenses))}.`, source };
  if (/revenu|vente|encaiss|income|revenue/.test(q)) return { texte: `Revenus ${periode} : ${formatDT(somme(revenus))}.`, source };
  if (/solde|trésorerie|balance|cash/.test(q)) return { texte: `Votre solde actuel est de ${formatDT(getPrevisions()[0].solde)}.`, source };
  return { texte: 'Je n’ai pas compris. Demandez-moi le solde, les revenus, les dépenses, les anomalies ou les prévisions.' };
}

export async function poserQuestion(question) {
  await new Promise((ok) => setTimeout(ok, 500));
  return repondre(question.toLowerCase());
}
