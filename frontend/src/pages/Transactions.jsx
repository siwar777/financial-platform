import { useState } from 'react';
import { getTransactions } from '../services/transactionService';
import { formatDT } from '../utils/format';

const PAR_PAGE = 5;
const FILTRES_VIDES = { texte: '', categorie: '', debut: '', fin: '', min: '' };

export default function Transactions() {
  const transactions = getTransactions();
  const categories = [...new Set(transactions.map((t) => t.categorie))];
  const [f, setF] = useState(FILTRES_VIDES);
  const [page, setPage] = useState(1);

  const changer = (e) => {
    setF({ ...f, [e.target.name]: e.target.value });
    setPage(1);
  };

  const resultats = transactions.filter((t) =>
    t.libelle.toLowerCase().includes(f.texte.toLowerCase()) &&
    (!f.categorie || t.categorie === f.categorie) &&
    (!f.debut || t.date >= f.debut) &&
    (!f.fin || t.date <= f.fin) &&
    (!f.min || Math.abs(t.montant) >= Number(f.min))
  );
  const nbPages = Math.max(1, Math.ceil(resultats.length / PAR_PAGE));
  const visibles = resultats.slice((page - 1) * PAR_PAGE, page * PAR_PAGE);

  return (
    <>
      <h1>Transactions</h1>
      <div className="filtres">
        <input name="texte" placeholder="Rechercher un libellé" value={f.texte} onChange={changer} />
        <select name="categorie" value={f.categorie} onChange={changer}>
          <option value="">Toutes les catégories</option>
          {categories.map((c) => <option key={c}>{c}</option>)}
        </select>
        <label>Du <input type="date" name="debut" value={f.debut} onChange={changer} /></label>
        <label>Au <input type="date" name="fin" value={f.fin} onChange={changer} /></label>
        <input type="number" name="min" placeholder="Montant min." value={f.min} onChange={changer} />
      </div>

      <div className="bloc table">
        <table>
          <thead>
            <tr><th>Date</th><th>Libellé</th><th>Catégorie</th><th className="droite">Montant</th></tr>
          </thead>
          <tbody>
            {visibles.map((t) => (
              <tr key={t.id}>
                <td>{t.date}</td>
                <td>{t.libelle}</td>
                <td>{t.categorie}</td>
                <td className={`droite ${t.montant < 0 ? 'negatif' : 'positif'}`}>{formatDT(t.montant)}</td>
              </tr>
            ))}
          </tbody>
        </table>
        {resultats.length === 0 && <p>Aucune transaction. Modifiez les filtres.</p>}
      </div>

      <p>
        <button disabled={page === 1} onClick={() => setPage(page - 1)}>Précédent</button>
        {' '}Page {page} / {nbPages}{' '}
        <button disabled={page === nbPages} onClick={() => setPage(page + 1)}>Suivant</button>
      </p>
    </>
  );
}
