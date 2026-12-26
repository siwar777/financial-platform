/** Features the backend does not expose yet. No sample figures on purpose:
 *  a financial screen must never show invented numbers. */
import { Link } from 'react-router-dom';
import { PageHeader } from '../components/ui';

export function Forecast() {
  return (
    <>
      <PageHeader title="Prévisions de trésorerie">Solde prévu à 30, 60 et 90 jours.</PageHeader>
      <div className="empty">
        Les prévisions ne sont pas encore disponibles : le serveur ne les fournit pas pour le moment.
        En attendant, le <Link to="/tableau-de-bord">tableau de bord</Link> montre l’évolution mensuelle réelle.
      </div>
    </>
  );
}
