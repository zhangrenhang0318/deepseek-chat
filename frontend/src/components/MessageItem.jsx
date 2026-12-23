import { useEffect, useRef, useState } from 'react';
import Markdown from './Markdown.jsx';
import {
  CheckIcon,
  ChevronDownIcon,
  CopyIcon,
  GlobeIcon,
  Logo,
  RefreshIcon,
  ThinkIcon,
} from './Icons.jsx';

function ThinkingBlock({ text, active, pending }) {
  const [open, setOpen] = useState(true);
  const bodyRef = useRef(null);

  useEffect(() => {
    if (open && active && bodyRef.current) {
      bodyRef.current.scrollTop = bodyRef.current.scrollHeight;
    }
  }, [text, open, active]);

  return (
    <div className={`thinking-block ${open ? 'open' : ''}`}>
      <button
        type="button"
        className="thinking-header"
        onClick={() => setOpen((v) => !v)}
        aria-expanded={open}
      >
        <ThinkIcon size={15} />
        <span>{pending && !text ? '深度思考中…' : active ? '深度思考中' : '已深度思考'}</span>
        <ChevronDownIcon size={15} />
      </button>
      {open && (
        <div className="thinking-body" ref={bodyRef}>
          {text}
          {active && <span className="stream-cursor" />}
        </div>
      )}
    </div>
  );
}

function AssistantAvatar() {
  return (
    <div className="msg-avatar" aria-hidden="true">
      <Logo size={28} />
    </div>
  );
}

export default function MessageItem({ message, isLastAssistant, onRegenerate, streaming }) {
  const [copied, setCopied] = useState(false);
  const copyTimer = useRef(null);

  useEffect(() => () => clearTimeout(copyTimer.current), []);

  if (message.role === 'user') {
    return (
      <div className="msg-row user">
        <div className="user-bubble">{message.content}</div>
      </div>
    );
  }

  const pending = Boolean(message.pending);
  const hasReasoning = Boolean(message.reasoning_content);
  const showThinking = hasReasoning || (pending && message.thinking);
  const searchQueries = message.search_queries || [];
  const showSearching = pending && (searchQueries.length > 0 || message.web_search) && !message.content;
  const annotations = message.annotations || [];

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(message.content || '');
      setCopied(true);
      clearTimeout(copyTimer.current);
      copyTimer.current = setTimeout(() => setCopied(false), 1500);
    } catch {
      /* 剪贴板不可用时忽略 */
    }
  };

  return (
    <div className="msg-row assistant">
      <AssistantAvatar />
      <div className="msg-main">
        {showThinking && (
          <ThinkingBlock
            text={message.reasoning_content || ''}
            active={pending && !message.content}
            pending={pending}
          />
        )}

        {showSearching && (
          <div className="search-status">
            <GlobeIcon size={14} />
            <span>
              {searchQueries.length > 0
                ? `正在联网搜索：${searchQueries.join('、')}`
                : '正在联网搜索…'}
            </span>
          </div>
        )}

        {message.content ? (
          <div className="msg-content">
            <Markdown content={message.content} />
            {pending && <span className="stream-cursor" />}
          </div>
        ) : (
          pending &&
          !showThinking &&
          !showSearching && (
            <div className="typing-dots" aria-label="正在生成">
              <span />
              <span />
              <span />
            </div>
          )
        )}

        {message.error && (
          <div className="msg-error" role="alert">
            {message.error}
          </div>
        )}

        {annotations.length > 0 && (
          <div className="msg-sources">
            <div className="msg-sources-title">参考来源</div>
            <ol>
              {annotations.map((item, idx) => {
                const cite = item.url_citation || item;
                return (
                  <li key={`${cite.url}-${idx}`}>
                    <a href={cite.url} target="_blank" rel="noreferrer noopener">
                      {cite.title || cite.url}
                    </a>
                  </li>
                );
              })}
            </ol>
          </div>
        )}

        {!pending && (message.content || message.error) && (
          <div className="msg-actions">
            {message.content && (
              <button type="button" className="msg-action" onClick={handleCopy}>
                {copied ? <CheckIcon size={14} /> : <CopyIcon size={14} />}
                <span>{copied ? '已复制' : '复制'}</span>
              </button>
            )}
            {isLastAssistant && message.content && onRegenerate && (
              <button
                type="button"
                className="msg-action"
                onClick={onRegenerate}
                disabled={streaming}
              >
                <RefreshIcon size={14} />
                <span>重新生成</span>
              </button>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
