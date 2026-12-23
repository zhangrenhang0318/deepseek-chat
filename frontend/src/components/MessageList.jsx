import { useEffect, useRef } from 'react';
import MessageItem from './MessageItem.jsx';
import { Logo } from './Icons.jsx';

const SUGGESTIONS = [
  '帮我写一个 Python 快速排序，并解释时间复杂度',
  '用表格对比一下 HTTP 和 WebSocket 的区别',
  '规划一份昆明三天旅游行程',
];

export default function MessageList({
  messages,
  streaming,
  onRegenerate,
  onSuggestion,
  loading,
}) {
  const bottomRef = useRef(null);
  const scrollRef = useRef(null);
  const stickToBottomRef = useRef(true);

  const handleScroll = () => {
    const el = scrollRef.current;
    if (!el) return;
    const distance = el.scrollHeight - el.scrollTop - el.clientHeight;
    stickToBottomRef.current = distance < 80;
  };

  useEffect(() => {
    if (stickToBottomRef.current) {
      bottomRef.current?.scrollIntoView({ block: 'end' });
    }
  }, [messages]);

  useEffect(() => {
    stickToBottomRef.current = true;
  }, [messages.length === 0]);

  if (loading) {
    return (
      <div className="message-scroll">
        <div className="conv-loading">正在加载对话…</div>
      </div>
    );
  }

  if (messages.length === 0) {
    return (
      <div className="message-scroll welcome-wrap">
        <div className="welcome">
          <div className="welcome-logo">
            <Logo size={44} />
          </div>
          <h1>我是 DeepSeek，很高兴见到你！</h1>
          <p>我可以帮你写代码、读文件、写作各种创意内容，请把你的任务交给我吧~</p>
          <div className="welcome-suggestions">
            {SUGGESTIONS.map((text) => (
              <button
                key={text}
                type="button"
                className="suggestion-chip"
                onClick={() => onSuggestion(text)}
              >
                {text}
              </button>
            ))}
          </div>
        </div>
      </div>
    );
  }

  const lastAssistantId = [...messages].reverse().find((m) => m.role === 'assistant')?.id;

  return (
    <div className="message-scroll" ref={scrollRef} onScroll={handleScroll}>
      <div className="message-inner">
        {messages.map((msg) => (
          <MessageItem
            key={msg.id}
            message={msg}
            isLastAssistant={msg.id === lastAssistantId}
            onRegenerate={onRegenerate}
            streaming={streaming}
          />
        ))}
        <div ref={bottomRef} />
      </div>
    </div>
  );
}
