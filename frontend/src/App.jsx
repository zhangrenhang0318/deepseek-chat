import { useCallback, useEffect, useState } from 'react';
import { api, clearAuth, getStoredUser, getToken, setStoredUser } from './api.js';
import AuthPage from './components/AuthPage.jsx';
import ChatPage from './components/ChatPage.jsx';

export default function App() {
  const [user, setUser] = useState(() => (getToken() ? getStoredUser() : null));
  const [booting, setBooting] = useState(() => Boolean(getToken()));

  const handleLogout = useCallback(() => {
    clearAuth();
    setUser(null);
  }, []);

  useEffect(() => {
    const onExpired = () => handleLogout();
    window.addEventListener('auth:expired', onExpired);
    return () => window.removeEventListener('auth:expired', onExpired);
  }, [handleLogout]);

  useEffect(() => {
    if (!getToken()) {
      setBooting(false);
      return;
    }
    api
      .me()
      .then((u) => {
        setStoredUser(u);
        setUser(u);
      })
      .catch(() => {
        clearAuth();
        setUser(null);
      })
      .finally(() => setBooting(false));
  }, []);

  if (booting) {
    return <div className="boot-screen">正在加载…</div>;
  }

  if (!user) {
    return <AuthPage onAuth={setUser} />;
  }

  return <ChatPage user={user} onLogout={handleLogout} />;
}
