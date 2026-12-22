import { useState } from 'react';
import { ResponsiveContainer, LineChart, Line, XAxis, YAxis, Tooltip, CartesianGrid, ReferenceLine } from 'recharts';
import StatCard from '../components/StatCard';
import { getPrevisions } from '../services/forecastService';
import { formatDT } from '../utils/format';

const SEUIL = 5000; // seuil de trésorerie faible

export default function Forecast() {
  const [horizon, setHorizon] = useState(90);
  const data = getPrevisions()
    .filter((p) => p.jours <= horizon)
    .map((p) => ({ ...p, nom: p.jours ? `${p.jours} j` : 'Aujourd’hui' }));
  const fin = data[data.length - 1];
  const bas = Math.min(...data.map((p) => p.solde));

  return (
    <>
      <h1>Prévisions de trésorerie</h1>
      <p>Données fictives, en attendant le modèle de prévision.</p>

      <div className="filtres">
        {[30, 60, 90].map((h) => (
          <button key={h} className={h === horizon ? 'principal' : ''} aria-pressed={h === horizon} onClick={() => setHorizon(h)}>
            {h} jours
          </button>
        ))}
      </div>

      <div className="cartes">
        <StatCard titre={`Solde prévu à ${horizon} jours`} valeur={fin.solde} />
        <StatCard titre="Solde actuel" valeur={data[0].solde} />
        <StatCard titre="Solde le plus bas" valeur={bas} />
      </div>

      {bas < SEUIL && (
        <p className="bloc erreur" role="alert">Attention : le solde prévu passe sous {formatDT(SEUIL)}.</p>
      )}

      <section className="bloc">
        <ResponsiveContainer width="100%" height={340}>
          <LineChart data={data} margin={{ left: 16, right: 16 }}>
            <CartesianGrid stroke="#dfe2e9" vertical={false} />
            <XAxis dataKey="nom" />
            <YAxis />
            <Tooltip formatter={(v) => formatDT(v)} />
            <ReferenceLine y={SEUIL} stroke="#b3261e" strokeDasharray="3 3" />
            <Line dataKey="solde" name="Solde prévu" stroke="#0466c8" strokeWidth={3} strokeDasharray="8 6" />
          </LineChart>
        </ResponsiveContainer>
      </section>
    </>
  );
}
