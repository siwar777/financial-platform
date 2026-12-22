import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { AuthProvider } from './context/AuthContext';
import Layout from './components/Layout';
import Login from './pages/Login';
import Signup from './pages/Signup';
import Import from './pages/Import';
import Forecast from './pages/Forecast';
import Anomalies from './pages/Anomalies';
import Assistant from './pages/Assistant';
import Users from './pages/Users';
import Dashboard from './pages/Dashboard';
import Transactions from './pages/Transactions';

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={<Login />} />
          <Route path="/signup" element={<Signup />} />
          {/* Layout protège toutes les pages qu'il contient */}
          <Route element={<Layout />}>
            <Route path="/" element={<Dashboard />} />
            <Route path="/transactions" element={<Transactions />} />
            <Route path="/import" element={<Import />} />
            <Route path="/utilisateurs" element={<Users />} />
            <Route path="/assistant" element={<Assistant />} />
            <Route path="/anomalies" element={<Anomalies />} />
            <Route path="/previsions" element={<Forecast />} />
          </Route>
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}
