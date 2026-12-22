import { useState } from 'react';
import Papa from 'papaparse';
import { controler } from '../utils/csv';
import { formatDT } from '../utils/format';
import { getTransactions, ajouterTransactions } from '../services/transactionService';

export default function Import() {
  const [resultat, setResultat] = useState(null);
  const [message, setMessage] = useState('');

  const lire = (e) => {
    const fichier = e.target.files[0];
    e.target.value = ''; // permet de rechoisir le même fichier
    if (!fichier) return;
    setResultat(null);
    setMessage('');

    Papa.parse(fichier, {
      header: true,
      skipEmptyLines: true,
      transformHeader: (h) => h.trim().toLowerCase(),
      complete: ({ data, meta }) => {
        if (!['date', 'libelle', 'montant'].every((c) => meta.fields.includes(c))) {
          setMessage('Le fichier doit avoir les colonnes date, libelle et montant.');
          return;
        }
        setResultat(controler(data, getTransactions()));
      },
    });
  };

  const importer = () => {
    ajouterTransactions(resultat.valides);
    setMessage(`${resultat.valides.length} transaction(s) importée(s).`);
    setResultat(null);
  };

  return (
    <>
      <h1>Importer des transactions</h1>
      <div className="bloc">
        <p>Fichier CSV (UTF-8) avec les colonnes date, libelle et montant. Une dépense est négative.</p>
        <input type="file" accept=".csv" onChange={lire} />
        {message && <p role="status">{message}</p>}
      </div>

      {resultat && (
        <div className="bloc table">
          <h2>{resultat.valides.length} valide(s), {resultat.rejets.length} rejetée(s)</h2>
          {resultat.rejets.map((r) => (
            <p key={r.ligne} className="erreur">Ligne {r.ligne} : {r.motif}</p>
          ))}
          <table>
            <thead>
              <tr><th>Date</th><th>Libellé</th><th className="droite">Montant</th></tr>
            </thead>
            <tbody>
              {resultat.valides.slice(0, 10).map((t, i) => (
                <tr key={i}>
                  <td>{t.date}</td>
                  <td>{t.libelle}</td>
                  <td className="droite">{formatDT(t.montant)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p>
            <button className="principal" disabled={!resultat.valides.length} onClick={importer}>
              Importer les lignes valides
            </button>
          </p>
        </div>
      )}
    </>
  );
}
