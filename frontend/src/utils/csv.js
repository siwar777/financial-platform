// Vérifie chaque ligne du fichier et sépare les valides des rejetées.
const cle = (t) => `${t.date}|${t.libelle.toLowerCase()}|${t.montant}`;

function dateValide(texte) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(texte)) return false;
  const d = new Date(`${texte}T00:00:00Z`);
  return !Number.isNaN(d.getTime()) && d.toISOString().startsWith(texte);
}

export function controler(lignes, existantes) {
  const vues = new Set(existantes.map(cle));
  const valides = [];
  const rejets = [];

  lignes.forEach((ligne, i) => {
    const date = (ligne.date ?? '').trim();
    const libelle = (ligne.libelle ?? '').trim();
    const brut = (ligne.montant ?? '').replace(/\s/g, '').replace(',', '.');
    const t = { date, libelle, montant: Number(brut), categorie: 'Non classée' };

    let motif = '';
    if (!dateValide(date)) motif = 'Date invalide (format AAAA-MM-JJ)';
    else if (!libelle) motif = 'Libellé manquant';
    else if (!brut || !Number.isFinite(t.montant) || t.montant === 0) motif = 'Montant invalide';
    else if (vues.has(cle(t))) motif = 'Doublon';

    // +2 : la ligne 1 du fichier contient les titres.
    if (motif) rejets.push({ ligne: i + 2, motif });
    else {
      vues.add(cle(t));
      valides.push(t);
    }
  });

  return { valides, rejets };
}
