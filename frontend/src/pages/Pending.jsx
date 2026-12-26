/** Features the backend does not expose yet. No sample figures on purpose:
 *  a financial screen must never show invented numbers. */
import { Link } from 'react-router-dom';
import { useAuth } from '../auth/AuthContext';
import { canManageAccounts } from '../auth/roles';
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

export function Anomalies() {
  const { user } = useAuth();
  const question = encodeURIComponent('Existe-t-il des transactions inhabituelles cette année ?');
  return (
    <>
      <PageHeader title="Anomalies">Doublons, montants aberrants, horaires et bénéficiaires inhabituels.</PageHeader>
      <div className="empty">
        La liste complète n’est pas encore disponible : le serveur ne la fournit pas pour le moment.
        {canManageAccounts(user.role)
          ? <> L’assistant peut déjà compter les opérations à vérifier et montrer les cinq plus récentes. <Link to={`/assistant?q=${question}`}>Poser la question à l’assistant</Link></>
          : ' Adressez-vous au responsable financier pour les opérations à vérifier.'}
      </div>
    </>
  );
}
