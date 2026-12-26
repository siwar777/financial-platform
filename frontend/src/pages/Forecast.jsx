import { api } from '../api/client';
import { PageHeader, Status } from '../components/ui';
import { useAsync } from '../components/useAsync';
import { amount, day } from '../utils/format';
import { riskLevel, worstRisk } from '../utils/risk';

export default function Forecast() {
  const state = useAsync((signal) => api.forecast(signal));
  const data = state.data;

  return (
    <>
      <PageHeader title="Prévisions de trésorerie">Solde prévu à 30, 60 et 90 jours.</PageHeader>
      <Status state={state} empty={data?.horizons.length === 0}
        emptyText="Il faut au moins 8 semaines d’opérations pour calculer une prévision.">
        {data && (
          <>
            <p className="muted">Solde au {day(data.as_of)} : {amount(data.balance)} TND</p>
            {data.horizons.length > 0 && <RiskBanner horizons={data.horizons} />}
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Échéance</th><th className="num">Encaissements (TND)</th><th className="num">Décaissements (TND)</th>
                    <th className="num">Solde prévu (TND)</th><th className="num">Fourchette indicative (TND)</th><th>Risque</th>
                  </tr>
                </thead>
                <tbody>
                  {data.horizons.map((h) => (
                    <tr key={h.days}>
                      <td>{h.days} jours ({day(h.date)})</td>
                      <td className="num in">{amount(h.money_in)}</td>
                      <td className="num out">{amount(h.money_out)}</td>
                      <td className={`num ${h.balance < 0 ? 'out' : ''}`}><strong>{amount(h.balance)}</strong></td>
                      <td className="num">{amount(h.low)} à {amount(h.high)}</td>
                      <td><span className={`tag ${riskLevel(h).tone}`}>{riskLevel(h).label}</span></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <p className="muted">Estimation : moyenne des 8 dernières semaines prolongée. Elle ne tient pas compte de la saison ni des factures à venir.</p>
          </>
        )}
      </Status>
    </>
  );
}

const MESSAGES = {
  low: 'Le solde reste positif, même dans le bas de la fourchette.',
  medium: 'Le solde prévu reste positif, mais le bas de la fourchette passe sous zéro.',
  high: 'Le solde prévu passe sous zéro.',
};

function RiskBanner({ horizons }) {
  const risk = worstRisk(horizons);
  const kind = { low: 'success', medium: 'warning', high: 'error' }[risk.level];
  return (
    <div className={`notice ${kind}`} role={risk.level === 'low' ? 'status' : 'alert'}>
      <strong>Risque de tension de trésorerie : {risk.label}.</strong> {MESSAGES[risk.level]}
      {risk.level !== 'low' && ` Échéance concernée : ${risk.days} jours (${day(risk.date)}).`}
    </div>
  );
}