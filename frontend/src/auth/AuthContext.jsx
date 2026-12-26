import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import { api, getToken, onSessionExpired, setToken } from '../api/client';

const AuthContext = createContext(null);
export const useAuth = () => useContext(AuthContext);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(Boolean(getToken()));
  const [notice, setNotice] = useState('');
  // Kept here so the conversation survives page changes and is wiped on sign-out.
  const [chat, setChat] = useState([]);

  const logout = useCallback((message = '') => {
    setToken(null);
    setUser(null);
    setChat([]);
    setNotice(message);
  }, []);

  useEffect(() => {
    onSessionExpired(() => logout('Votre session a expiré. Reconnectez-vous.'));
    if (getToken()) {
      api.me().then(setUser).catch((e) => logout(e.message)).finally(() => setLoading(false));
    }
  }, [logout]);

  const login = useCallback(async (email, password) => {
    const { access_token } = await api.login(email, password);
    setToken(access_token);
    try {
      setUser(await api.me());
      setNotice('');
    } catch (error) {
      setToken(null);
      throw error;
    }
  }, []);

  const value = useMemo(
    () => ({ user, loading, notice, login, logout, chat, setChat }),
    [user, loading, notice, login, logout, chat],
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
