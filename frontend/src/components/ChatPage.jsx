import { useCallback, useEffect, useRef, useState } from 'react';
import {
  api,
  regenerateStream,
  sendMessageStream,
} from '../api.js';
import Composer from './Composer.jsx';
import { MenuIcon } from './Icons.jsx';
import MessageList from './MessageList.jsx';
import Sidebar from './Sidebar.jsx';

function findLastIndex(list, predicate) {
  for (let i = list.length - 1; i >= 0; i -= 1) {
    if (predicate(list[i])) return i;
  }
  return -1;
}

export default function ChatPage({ user, onLogout }) {
  const [conversations, setConversations] = useState([]);
  const [activeId, setActiveId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [loadingConv, setLoadingConv] = useState(false);
  const [input, setInput] = useState('');
  const [thinking, setThinking] = useState(false);
  const [webSearch, setWebSearch] = useState(false);
  const [model, setModel] = useState('deepseek-flash');
  const [streaming, setStreaming] = useState(false);
  const [balance, setBalance] = useState(null);
  const [error, setError] = useState('');
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [pendingDelete, setPendingDelete] = useState(null);

  const abortRef = useRef(null);
  const streamingRef = useRef(false);
  const activeIdRef = useRef(null);
  const tempSeq = useRef(0);

  const setActive = (id) => {
    activeIdRef.current = id;
    setActiveId(id);
  };

  const refreshBalance = useCallback(() => {
    api
      .getBalance()
      .then(setBalance)
      .catch(() => setBalance(null));
  }, []);

  const refreshConversations = useCallback(() => {
    api
      .listConversations()
      .then(setConversations)
      .catch(() => {});
  }, []);

  useEffect(() => {
    refreshConversations();
    refreshBalance();
    return () => {
      abortRef.current?.abort();
    };
  }, [refreshConversations, refreshBalance]);

  const stopStreaming = () => {
    if (streamingRef.current) {
      abortRef.current?.abort();
    }
  };

  const selectConversation = async (id) => {
    setSidebarOpen(false);
    if (id === activeIdRef.current && !streamingRef.current) return;
    stopStreaming();
    setActive(id);
    setError('');
    setMessages([]);
    setLoadingConv(true);
    try {
      const data = await api.getConversation(id);
      if (activeIdRef.current === id) {
        setMessages(data.messages || []);
      }
    } catch (err) {
      setError(err.message || '加载对话失败');
    } finally {
      setLoadingConv(false);
    }
  };

  const newConversation = async () => {
    stopStreaming();
    setSidebarOpen(false);
    setError('');
    try {
      const conv = await api.createConversation();
      setConversations((prev) => [conv, ...prev]);
      setActive(conv.id);
      setMessages([]);
    } catch (err) {
      setError(err.message || '新建对话失败');
    }
  };

  const renameConversation = async (id, title) => {
    const previous = conversations;
    setConversations((prev) => prev.map((c) => (c.id === id ? { ...c, title } : c)));
    try {
      await api.renameConversation(id, title);
    } catch (err) {
      setConversations(previous);
      setError(err.message || '重命名失败');
    }
  };

  const confirmDelete = async () => {
    const conv = pendingDelete;
    setPendingDelete(null);
    if (!conv) return;
    try {
      await api.deleteConversation(conv.id);
      setConversations((prev) => prev.filter((c) => c.id !== conv.id));
      if (activeIdRef.current === conv.id) {
        stopStreaming();
        setActive(null);
        setMessages([]);
      }
    } catch (err) {
      setError(err.message || '删除失败');
    }
  };

  const runStream = async (convId, kind, payload, tempId) => {
    const controller = new AbortController();
    abortRef.current = controller;
    streamingRef.current = true;
    setStreaming(true);

    const updateAssistant = (updater) =>
      setMessages((prev) => prev.map((m) => (m.id === tempId ? updater(m) : m)));

    try {
      const fn = kind === 'send' ? sendMessageStream : regenerateStream;
      await fn(convId, payload, {
        signal: controller.signal,
        onEvent: (ev) => {
          if (ev.type === 'title') {
            setConversations((prev) =>
              prev.map((c) => (c.id === convId ? { ...c, title: ev.title } : c))
            );
          } else if (ev.type === 'reasoning') {
            updateAssistant((m) => ({
              ...m,
              reasoning_content: (m.reasoning_content || '') + ev.delta,
            }));
          } else if (ev.type === 'content') {
            updateAssistant((m) => ({ ...m, content: (m.content || '') + ev.delta }));
          } else if (ev.type === 'search') {
            updateAssistant((m) => ({
              ...m,
              search_queries: [...(m.search_queries || []), ev.query],
            }));
          } else if (ev.type === 'error') {
            updateAssistant((m) => ({ ...m, error: ev.message, pending: false }));
          } else if (ev.type === 'done') {
            updateAssistant(() => ({ ...ev.message, pending: false }));
          }
        },
      });
    } catch (err) {
      if (err?.name === 'AbortError') {
        updateAssistant((m) => ({ ...m, pending: false, stopped: true }));
      } else {
        updateAssistant((m) => ({
          ...m,
          pending: false,
          error: err.message || '请求失败，请稍后重试',
        }));
      }
    } finally {
      abortRef.current = null;
      streamingRef.current = false;
      setStreaming(false);
      refreshConversations();
      refreshBalance();
    }
  };

  const sendMessage = async (overrideText) => {
    const content = (overrideText ?? input).trim();
    if (!content || streamingRef.current) return;
    setError('');

    let convId = activeIdRef.current;
    if (!convId) {
      try {
        const conv = await api.createConversation();
        setConversations((prev) => [conv, ...prev]);
        setActive(conv.id);
        setMessages([]);
        convId = conv.id;
      } catch (err) {
        setError(err.message || '新建对话失败');
        return;
      }
    }

    setInput('');
    tempSeq.current += 1;
    const tempId = `temp-${Date.now()}-${tempSeq.current}`;
    const userMsg = { id: `user-${Date.now()}-${tempSeq.current}`, role: 'user', content };
    const assistantMsg = {
      id: tempId,
      role: 'assistant',
      content: '',
      reasoning_content: '',
      model,
      thinking,
      web_search: webSearch,
      pending: true,
    };
    setMessages((prev) => [...prev, userMsg, assistantMsg]);

    await runStream(
      convId,
      'send',
      { content, model, thinking, web_search: webSearch },
      tempId
    );
  };

  const regenerate = async () => {
    const convId = activeIdRef.current;
    if (!convId || streamingRef.current) return;
    const lastUserIndex = findLastIndex(messages, (m) => m.role === 'user');
    if (lastUserIndex === -1) return;
    tempSeq.current += 1;
    const tempId = `temp-${Date.now()}-${tempSeq.current}`;
    const assistantMsg = {
      id: tempId,
      role: 'assistant',
      content: '',
      reasoning_content: '',
      model,
      thinking,
      web_search: webSearch,
      pending: true,
    };
    setMessages((prev) => [...prev.slice(0, lastUserIndex + 1), assistantMsg]);
    await runStream(convId, 'regenerate', { model, thinking, web_search: webSearch }, tempId);
  };

  const activeConversation = conversations.find((c) => c.id === activeId);

  return (
    <div className="chat-layout">
      <Sidebar
        conversations={conversations}
        activeId={activeId}
        onSelect={selectConversation}
        onNew={newConversation}
        onRename={renameConversation}
        onDelete={(conv) => setPendingDelete(conv)}
        balance={balance}
        user={user}
        onLogout={onLogout}
        open={sidebarOpen}
        onClose={() => setSidebarOpen(false)}
      />

      <main className="chat-main">
        <header className="chat-header">
          <button
            type="button"
            className="menu-btn"
            onClick={() => setSidebarOpen(true)}
            aria-label="打开侧边栏"
          >
            <MenuIcon size={20} />
          </button>
          <div className="chat-title">{activeConversation?.title || 'DeepSeek'}</div>
        </header>

        {error && (
          <div className="global-error" role="alert">
            <span>{error}</span>
            <button type="button" onClick={() => setError('')} aria-label="关闭错误提示">
              ×
            </button>
          </div>
        )}

        <MessageList
          messages={messages}
          streaming={streaming}
          onRegenerate={regenerate}
          onSuggestion={(text) => setInput(text)}
          loading={loadingConv}
        />

        <Composer
          input={input}
          setInput={setInput}
          onSend={() => sendMessage()}
          onStop={stopStreaming}
          streaming={streaming}
          thinking={thinking}
          setThinking={setThinking}
          webSearch={webSearch}
          setWebSearch={setWebSearch}
          model={model}
          setModel={setModel}
          disabled={loadingConv}
        />
      </main>

      {pendingDelete && (
        <div className="modal-mask" role="dialog" aria-modal="true" aria-label="删除对话确认">
          <div className="modal-card">
            <h3>删除对话</h3>
            <p>
              确定要删除「{pendingDelete.title}」吗？删除后该对话中的所有消息将无法恢复。
            </p>
            <div className="modal-actions">
              <button
                type="button"
                className="btn-secondary"
                onClick={() => setPendingDelete(null)}
              >
                取消
              </button>
              <button type="button" className="btn-danger" onClick={confirmDelete}>
                删除
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
