import { useEffect, useRef } from 'react';
import { GlobeIcon, SendIcon, StopIcon, ThinkIcon } from './Icons.jsx';

export const MODELS = [
  { id: 'deepseek-flash', label: 'DeepSeek-V4.1-Flash' },
  { id: 'deepseek-v4-pro', label: 'DeepSeek-V4-Pro' },
];

export default function Composer({
  input,
  setInput,
  onSend,
  onStop,
  streaming,
  thinking,
  setThinking,
  webSearch,
  setWebSearch,
  model,
  setModel,
  disabled,
}) {
  const textareaRef = useRef(null);
  const composingRef = useRef(false);

  useEffect(() => {
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = 'auto';
    el.style.height = `${Math.min(el.scrollHeight, 200)}px`;
  }, [input]);

  const canSend = input.trim().length > 0 && !streaming && !disabled;

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      if (composingRef.current || e.nativeEvent.isComposing) return;
      e.preventDefault();
      if (canSend) onSend();
    }
  };

  return (
    <div className="composer-wrap">
      <div className="composer">
        <textarea
          ref={textareaRef}
          className="composer-input"
          rows={1}
          placeholder="给 DeepSeek 发送消息"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={handleKeyDown}
          onCompositionStart={() => {
            composingRef.current = true;
          }}
          onCompositionEnd={() => {
            composingRef.current = false;
          }}
          aria-label="消息输入框"
        />
        <div className="composer-toolbar">
          <div className="composer-toggles">
            <button
              type="button"
              className={`toggle-chip ${thinking ? 'active' : ''}`}
              aria-pressed={thinking}
              onClick={() => setThinking((v) => !v)}
              title="开启后模型会先进行深度思考再回答"
            >
              <ThinkIcon size={15} />
              <span>深度思考</span>
            </button>
            <button
              type="button"
              className={`toggle-chip ${webSearch ? 'active' : ''}`}
              aria-pressed={webSearch}
              onClick={() => setWebSearch((v) => !v)}
              title="开启后模型会联网搜索最新信息"
            >
              <GlobeIcon size={15} />
              <span>联网搜索</span>
            </button>
          </div>

          <div className="composer-right">
            <div className="model-select-wrap">
              <select
                className="model-select"
                value={model}
                onChange={(e) => setModel(e.target.value)}
                aria-label="选择模型"
              >
                {MODELS.map((m) => (
                  <option key={m.id} value={m.id}>
                    {m.label}
                  </option>
                ))}
              </select>
            </div>

            {streaming ? (
              <button
                type="button"
                className="send-btn stop"
                onClick={onStop}
                aria-label="停止生成"
                title="停止生成"
              >
                <StopIcon size={13} />
              </button>
            ) : (
              <button
                type="button"
                className="send-btn"
                onClick={onSend}
                disabled={!canSend}
                aria-label="发送"
                title="发送（Enter）"
              >
                <SendIcon size={18} />
              </button>
            )}
          </div>
        </div>
      </div>
      <div className="composer-hint">内容由 AI 生成，请仔细甄别</div>
    </div>
  );
}
