import { lazy, Suspense } from 'react';
import { Navigate, Route, Routes } from 'react-router-dom';
import { useAuth } from './auth/AuthContext';
import { homeFor, PAGES } from './auth/roles';
import Layout from './components/Layout';
import { Login, Register } from './pages/Auth';
import Transactions from './pages/Transactions';
import Import from './pages/Import';
import Accounts from './pages/Accounts';
import Assistant from './pages/Assistant';
import { Forecast } from './pages/Pending';
import Anomalies from './pages/Anomalies';
import Users from './pages/Users';
import Audit from './pages/Audit';
import Companies from './pages/Companies';

const Dashboard = lazy(() => import('./pages/Dashboard')); // keeps the chart library out of the first load

const ELEMENTS = {
  '/tableau-de-bord': <Dashboard />,
  '/transactions': <Transactions />,
  '/import': <Import />,
  '/comptes': <Accounts />,
  '/previsions': <Forecast />,
  '/anomalies': <Anomalies />,
  '/assistant': <Assistant />,
  '/utilisateurs': <Users />,
  '/journal': <Audit />,
  '/plateforme/entreprises': <Companies />,
  '/plateforme/journal': <Audit platform />,
};

export default function App() {
  const { user, loading } = useAuth();
  if (loading) return <p className="boot" role="status">Chargement…</p>;

  if (!user) {
    return (
      <Routes>
        <Route path="/connexion" element={<Login />} />
        <Route path="/inscription" element={<Register />} />
        <Route path="*" element={<Navigate to="/connexion" replace />} />
      </Routes>
    );
  }

  return (
    <Suspense fallback={<p className="boot" role="status">Chargement…</p>}>
      {/* key: nothing from one user's session is reused for the next */}
      <Routes key={user.user_id}>
        <Route element={<Layout />}>
          {PAGES.filter((p) => p.roles.includes(user.role)).map((p) => (
            <Route key={p.path} path={p.path} element={ELEMENTS[p.path]} />
          ))}
          <Route path="*" element={<Navigate to={homeFor(user.role)} replace />} />
        </Route>
      </Routes>
    </Suspense>
  );
}
