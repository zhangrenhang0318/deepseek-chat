import { useEffect, useRef, useState } from 'react';
import { CloseIcon, EditIcon, LogoutIcon, PlusIcon, TrashIcon, UserIcon } from './Icons.jsx';

export default function Sidebar({
  conversations,
  activeId,
  onSelect,
  onNew,
  onRename,
  onDelete,
  balance,
  user,
  onLogout,
  open,
  onClose,
}) {
  const [editingId, setEditingId] = useState(null);
  const [draft, setDraft] = useState('');
  const inputRef = useRef(null);

  useEffect(() => {
    if (editingId !== null) {
      inputRef.current?.focus();
      inputRef.current?.select();
    }
  }, [editingId]);

  const startEdit = (e, conv) => {
    e.stopPropagation();
    setEditingId(conv.id);
    setDraft(conv.title);
  };

  const commitEdit = () => {
    if (editingId === null) return;
    const title = draft.trim();
    const original = conversations.find((c) => c.id === editingId);
    setEditingId(null);
    if (title && original && title !== original.title) {
      onRename(editingId, title);
    }
  };

  const cancelEdit = () => setEditingId(null);

  const handleKeyDown = (e) => {
    if (e.key === 'Enter') {
      if (e.nativeEvent.isComposing) return;
      e.preventDefault();
      commitEdit();
    } else if (e.key === 'Escape') {
      cancelEdit();
    }
  };

  return (
    <>
      {open && <div className="sidebar-overlay" onClick={onClose} />}
      <aside className={`sidebar ${open ? 'open' : ''}`}>
        <div className="sidebar-top">
          <button type="button" className="new-chat-btn" onClick={onNew}>
            <PlusIcon size={18} />
            <span>新建对话</span>
          </button>
          <button type="button" className="sidebar-close" onClick={onClose} aria-label="关闭侧边栏">
            <CloseIcon size={18} />
          </button>
        </div>

        <nav className="conv-list" aria-label="会话列表">
          {conversations.length === 0 && (
            <div className="conv-empty">还没有对话，点击「新建对话」开始吧</div>
          )}
          {conversations.map((conv) => (
            <div
              key={conv.id}
              className={`conv-item ${conv.id === activeId ? 'active' : ''}`}
              onClick={() => onSelect(conv.id)}
              role="button"
              tabIndex={0}
              onKeyDown={(e) => {
                if (e.key === 'Enter' || e.key === ' ') {
                  e.preventDefault();
                  onSelect(conv.id);
                }
              }}
            >
              {editingId === conv.id ? (
                <input
                  ref={inputRef}
                  className="conv-rename-input"
                  value={draft}
                  maxLength={60}
                  onChange={(e) => setDraft(e.target.value)}
                  onBlur={commitEdit}
                  onKeyDown={handleKeyDown}
                  onClick={(e) => e.stopPropagation()}
                  aria-label="重命名对话"
                />
              ) : (
                <>
                  <span className="conv-title" title={conv.title}>
                    {conv.title}
                  </span>
                  <span className="conv-actions">
                    <button
                      type="button"
                      className="conv-action"
                      onClick={(e) => startEdit(e, conv)}
                      aria-label={`重命名 ${conv.title}`}
                      title="重命名"
                    >
                      <EditIcon size={15} />
                    </button>
                    <button
                      type="button"
                      className="conv-action danger"
                      onClick={(e) => {
                        e.stopPropagation();
                        onDelete(conv);
                      }}
                      aria-label={`删除 ${conv.title}`}
                      title="删除"
                    >
                      <TrashIcon size={15} />
                    </button>
                  </span>
                </>
              )}
            </div>
          ))}
        </nav>

        <div className="sidebar-footer">
          <div className="balance-row">
            <span className="balance-label">余额</span>
            <span className="balance-value">
              {balance ? `${balance.currency} ${balance.total_balance}` : '—'}
            </span>
          </div>
          <div className="user-row">
            <span className="user-avatar">
              <UserIcon size={14} />
            </span>
            <span className="user-name" title={user?.username}>
              {user?.username}
            </span>
            <button
              type="button"
              className="logout-btn"
              onClick={onLogout}
              title="退出登录"
              aria-label="退出登录"
            >
              <LogoutIcon size={15} />
            </button>
          </div>
        </div>
      </aside>
    </>
  );
}
