const TOKEN_KEY = 'ds_token';
const USER_KEY = 'ds_user';

export class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.status = status;
  }
}

export function getToken() {
  return localStorage.getItem(TOKEN_KEY);
}

export function setToken(token) {
  localStorage.setItem(TOKEN_KEY, token);
}

export function clearAuth() {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(USER_KEY);
}

export function getStoredUser() {
  try {
    const raw = localStorage.getItem(USER_KEY);
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

export function setStoredUser(user) {
  localStorage.setItem(USER_KEY, JSON.stringify(user));
}

function formatDetail(detail, status) {
  if (!detail) return `请求失败（${status}）`;
  if (typeof detail === 'string') return detail;
  if (Array.isArray(detail)) {
    const first = detail[0];
    if (first?.msg) {
      const field = Array.isArray(first.loc) ? first.loc[first.loc.length - 1] : '';
      return `${field ? `${field}: ` : ''}${first.msg}`;
    }
  }
  return JSON.stringify(detail);
}

async function request(path, { method = 'GET', body, auth = true } = {}) {
  const headers = { 'Content-Type': 'application/json' };
  const token = getToken();
  if (auth && token) headers.Authorization = `Bearer ${token}`;

  let resp;
  try {
    resp = await fetch(path, {
      method,
      headers,
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new ApiError('无法连接服务器，请检查后端是否已启动', 0);
  }

  if (!resp.ok) {
    let detail = null;
    try {
      detail = (await resp.json()).detail;
    } catch {
      /* ignore */
    }
    if (resp.status === 401 && auth) {
      window.dispatchEvent(new Event('auth:expired'));
    }
    throw new ApiError(formatDetail(detail, resp.status), resp.status);
  }
  if (resp.status === 204) return null;
  return resp.json();
}

export const api = {
  register: (username, password) =>
    request('/api/auth/register', { method: 'POST', body: { username, password }, auth: false }),
  login: (username, password) =>
    request('/api/auth/login', { method: 'POST', body: { username, password }, auth: false }),
  me: () => request('/api/auth/me'),
  listConversations: () => request('/api/conversations'),
  createConversation: (title) =>
    request('/api/conversations', { method: 'POST', body: title ? { title } : {} }),
  getConversation: (id) => request(`/api/conversations/${id}`),
  renameConversation: (id, title) =>
    request(`/api/conversations/${id}`, { method: 'PATCH', body: { title } }),
  deleteConversation: (id) => request(`/api/conversations/${id}`, { method: 'DELETE' }),
  getBalance: () => request('/api/balance'),
};

/**
 * 调用后端 SSE 流式接口，解析 `data: {...}` 事件并逐条回调。
 */
export async function streamChat(url, payload, { onEvent, signal }) {
  let resp;
  try {
    resp = await fetch(url, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${getToken()}`,
      },
      body: JSON.stringify(payload),
      signal,
    });
  } catch (err) {
    if (err?.name === 'AbortError') throw err;
    throw new ApiError('无法连接服务器，请检查后端是否已启动', 0);
  }

  if (!resp.ok) {
    let detail = null;
    try {
      detail = (await resp.json()).detail;
    } catch {
      /* ignore */
    }
    if (resp.status === 401) window.dispatchEvent(new Event('auth:expired'));
    throw new ApiError(formatDetail(detail, resp.status), resp.status);
  }
  if (!resp.body) throw new ApiError('浏览器不支持流式响应', 0);

  const reader = resp.body.getReader();
  const decoder = new TextDecoder('utf-8');
  let buffer = '';

  const handleLine = (line) => {
    const trimmed = line.trim();
    if (!trimmed.startsWith('data:')) return;
    const data = trimmed.slice(5).trim();
    if (!data || data === '[DONE]') return;
    try {
      onEvent(JSON.parse(data));
    } catch {
      /* 忽略无法解析的片段 */
    }
  };

  try {
    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const parts = buffer.split('\n');
      buffer = parts.pop() ?? '';
      for (const line of parts) handleLine(line);
    }
    buffer += decoder.decode();
    if (buffer) handleLine(buffer);
  } finally {
    reader.releaseLock();
  }
}

export function sendMessageStream(conversationId, payload, options) {
  return streamChat(`/api/conversations/${conversationId}/messages`, payload, options);
}

export function regenerateStream(conversationId, payload, options) {
  return streamChat(`/api/conversations/${conversationId}/regenerate`, payload, options);
}
