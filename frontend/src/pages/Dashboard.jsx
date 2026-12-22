import { ResponsiveContainer, BarChart, Bar, XAxis, YAxis, Tooltip, Legend } from 'recharts';
import StatCard from '../components/StatCard';
import { getTransactions } from '../services/transactionService';

const SOLDE_INITIAL = 20000;

// Regroupe les transactions par mois (AAAA-MM).
function parMois(transactions) {
  const mois = {};
  for (const t of transactions) {
    const cle = t.date.slice(0, 7);
    mois[cle] ??= { mois: cle, revenus: 0, depenses: 0 };
    if (t.montant > 0) mois[cle].revenus += t.montant;
    else mois[cle].depenses -= t.montant;
  }
  return Object.values(mois).sort((a, b) => a.mois.localeCompare(b.mois));
}

export default function Dashboard() {
  const data = parMois(getTransactions());
  const revenus = data.reduce((s, m) => s + m.revenus, 0);
  const depenses = data.reduce((s, m) => s + m.depenses, 0);

  return (
    <>
      <h1>Tableau de bord</h1>
      <div className="cartes">
        <StatCard titre="Solde" valeur={SOLDE_INITIAL + revenus - depenses} />
        <StatCard titre="Revenus" valeur={revenus} />
        <StatCard titre="Dépenses" valeur={depenses} />
        <StatCard titre="Flux net" valeur={revenus - depenses} />
      </div>
      <section className="bloc">
        <h2>Évolution mensuelle</h2>
        <ResponsiveContainer width="100%" height={320}>
          <BarChart data={data}>
            <XAxis dataKey="mois" />
            <YAxis />
            <Tooltip />
            <Legend />
            <Bar dataKey="revenus" name="Revenus (DT)" fill="#0466c8" />
            <Bar dataKey="depenses" name="Dépenses (DT)" fill="#7d8597" />
          </BarChart>
        </ResponsiveContainer>
      </section>
    </>
  );
}
