import { useState } from 'react';
import { api, setStoredUser, setToken } from '../api.js';
import { Logo } from './Icons.jsx';

export default function AuthPage({ onAuth }) {
  const [mode, setMode] = useState('login');
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  const isLogin = mode === 'login';

  const switchMode = (next) => {
    setMode(next);
    setError('');
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (loading) return;
    setError('');
    const name = username.trim();
    if (!name || !password) {
      setError('请输入用户名和密码');
      return;
    }
    if (!isLogin && password.length < 6) {
      setError('密码至少 6 位');
      return;
    }
    setLoading(true);
    try {
      const data = isLogin
        ? await api.login(name, password)
        : await api.register(name, password);
      setToken(data.access_token);
      setStoredUser(data.user);
      onAuth(data.user);
    } catch (err) {
      setError(err.message || '操作失败，请重试');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="auth-page">
      <div className="auth-glow auth-glow-1" />
      <div className="auth-glow auth-glow-2" />
      <form className="auth-card" onSubmit={handleSubmit}>
        <div className="auth-brand">
          <Logo size={40} />
          <div>
            <div className="auth-brand-name">DeepSeek</div>
            <div className="auth-brand-sub">与 DeepSeek 一起思考</div>
          </div>
        </div>

        <div className="auth-tabs" role="tablist">
          <button
            type="button"
            role="tab"
            aria-selected={isLogin}
            className={`auth-tab ${isLogin ? 'active' : ''}`}
            onClick={() => switchMode('login')}
          >
            登录
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={!isLogin}
            className={`auth-tab ${!isLogin ? 'active' : ''}`}
            onClick={() => switchMode('register')}
          >
            注册
          </button>
        </div>

        <label className="field">
          <span className="field-label">用户名</span>
          <input
            className="field-input"
            name="username"
            autoComplete="username"
            placeholder="3–32 位字母、数字、下划线或中文"
            value={username}
            onChange={(e) => setUsername(e.target.value)}
            maxLength={32}
          />
        </label>

        <label className="field">
          <span className="field-label">密码</span>
          <input
            className="field-input"
            name="password"
            type="password"
            autoComplete={isLogin ? 'current-password' : 'new-password'}
            placeholder={isLogin ? '请输入密码' : '至少 6 位'}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            maxLength={72}
          />
        </label>

        {error && (
          <div className="auth-error" role="alert">
            {error}
          </div>
        )}

        <button className="auth-submit" type="submit" disabled={loading}>
          {loading ? '请稍候…' : isLogin ? '登录' : '注册并登录'}
        </button>

        <div className="auth-switch">
          {isLogin ? '还没有账号？' : '已有账号？'}
          <button type="button" onClick={() => switchMode(isLogin ? 'register' : 'login')}>
            {isLogin ? '立即注册' : '去登录'}
          </button>
        </div>
      </form>
    </div>
  );
}
