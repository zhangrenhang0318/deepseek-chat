import { useEffect, useState } from 'react';
import { api, clearAuth, getStoredUser, getToken, setStoredUser } from './api.js';
import AuthPage from './components/AuthPage.jsx';

export default function App() {
  const [user, setUser] = useState(() => (getToken() ? getStoredUser() : null));
  const [booting, setBooting] = useState(() => Boolean(getToken()));

  useEffect(() => {
    const onExpired = () => {
      clearAuth();
      setUser(null);
    };
    window.addEventListener('auth:expired', onExpired);
    return () => window.removeEventListener('auth:expired', onExpired);
  }, []);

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

  return (
    <div className="chat-placeholder">
      <div>已登录：{user.username}</div>
      <button
        className="auth-submit"
        onClick={() => {
          clearAuth();
          setUser(null);
        }}
      >
        退出登录
      </button>
    </div>
  );
}
